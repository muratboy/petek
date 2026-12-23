"""
Petek Programlama Dili - İnce C Arka Ucu (c_arka_uc.py)

PGÖ 0002 ve PGÖ 0003 Aşama B2 kararları doğrultusunda:
- Yalnızca '# kip: sistem' dosyalarını kabul eder.
- denetle_kaynak(..., ast_dondur=True) çıktısındaki statik tür ve örtük dönüşüm
  notlarını kullanarak doğrudan tek bir standart C11 (.c) kaynak metni üretir.
- Ara dil (PAD) bu aşamada yoktur.
- Başvuru semantiği SistemYorumlayici'dır; tanımsız davranış (UB) yoktur,
  bütün sınır aşımları ve taşmalar başvurudaki gibi tuzaktır.
"""

import sys
import os
import shutil
import subprocess
import io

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
    KumeDugumu,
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
    DiziTurDugumu,
    KesitTurDugumu,
    SabitDiziTurDugumu,
    BelkiTurDugumu,
    JenerikTurDugumu,
)
from petek.hata import PetekHatasi, DenetimHatasi, istisna_turkce, dosya_hatasi_satiri, en_yakin_aday_sirasi, renkli_mi, boya
from petek.calisma import (
    islev_degil_ipucu,
    SABIT_GENISLIK_ARALIKLARI,
    SISTEM_TAMSAYI_TURLERI,
    SISTEM_GERCEK_TURLERI,
    arguman_adini_coz,
    sonuc_turlerini_ayir,
    sozluk_turlerini_ayir,
    ortaklik_koku,
    nitelik_bulunamadi_ipucu,
)
from petek.denetle import (
    denetle_kaynak, tur_adi_norm, kanonik_tur_adi,
    kalip_degistiren_metotlari_analiz_et,
    tum_kaliplar_degistiren_metotlari_analiz_et,
    KalipSembolu, IslevSembolu
)
import re
import unicodedata
from decimal import Decimal



# -----------------------------------------------------------------------------
# C Ad Dönüştürme (Name Mangling)
# -----------------------------------------------------------------------------
def c_ad_parcasi(ad):
    """
    Kullanıcı adını C uyumlu ve injektif tanıtıcı parçasına dönüştürür:
    - ASCII alfanümerik karakterler (a-z, A-Z, 0-9) korunur.
    - Alt çizgi ('_') dahil diğer tüm karakterler '_uXXXX' olarak kaçırılır ('_' -> '_u005f').
    """
    parcalar = []
    for ch in ad:
        if ('a' <= ch <= 'z') or ('A' <= ch <= 'Z') or ('0' <= ch <= '9'):
            parcalar.append(ch)
        else:
            parcalar.append(f"_u{ord(ch):04x}")
    return "".join(parcalar)


def c_ad_donustur(ad):
    """
    Belirlenimci ve çakışmasız (injektif) C tanıtıcısı üretir:
    - Kullanıcı tanımlayıcılarına 'pu_' öneki eklenir (C anahtar kelimeleri ve p_* runtime sembolleriyle çakışmaz).
    - Alt çizgi ve Türkçe/Unicode karakterler '_uXXXX' olarak kaçırılır.
    Örnek: 'ş' -> 'pu__u015f', '_u015f' -> 'pu__u005fu015f' (asla çakışmazlar).
    """
    return "pu_" + c_ad_parcasi(ad)


# -----------------------------------------------------------------------------
# Tür Sınıflandırma ve Eşleme (Petek -> C11)
# -----------------------------------------------------------------------------
TEMEL_TURLER = {
    "tam8", "tam16", "tam32", "tam64", "tam",
    "doğal8", "doğal16", "doğal32", "doğal64", "doğal", "bayt", "dogal8", "dogal16", "dogal32", "dogal64", "dogal", "boyut",
    "gerçek32", "gerçek64", "gerçek", "gercek32", "gercek64", "gercek",
    "mantık", "mantik", "karakter", "harf", "metin", "boş", "bos", "yok", "void",
    "bölge", "bolge", "Bölge", "Bolge",
}


def kanonik_tur(t):
    """Tür nesnesini veya metnini kanonik tür metnine dönüştürür."""
    if not t:
        return ""
    if hasattr(t, "metin"):
        t = t.metin()
    return kanonik_tur_adi(str(t).strip())


def kalip_mi_tur(tur_str, kalip_adlari=None):
    """Türün bir kalıp türü olup olmadığını denetler."""
    if not tur_str:
        return False
    k = kanonik_tur(tur_str)
    if k == "Bölge":
        return False
    if sonuc_turlerini_ayir(k) is not None:
        return False
    if kalip_adlari:
        return k in kalip_adlari or turkce_kucuk(k) in [turkce_kucuk(x) for x in kalip_adlari]
    if k.endswith(" dizisi") or k.startswith("kesit ") or k.startswith("belki ") or k.startswith("sözlük["):
        return False
    if re.match(r"^\d+\s+", k):
        return False
    return tur_adi_norm(k) not in TEMEL_TURLER


def dbt_mi_tur(tur_str, kalip_adlari=None):
    """Türün Değiştirilebilir Bileşik Tür (DBT: dizi, kesit, sabit dizi, sözlük, kalıp) olup olmadığını döner."""
    if not tur_str:
        return False
    k = kanonik_tur(tur_str)
    if k.endswith(" dizisi") or k.startswith("kesit ") or sozluk_turlerini_ayir(k) is not None:
        return True
    if re.match(r"^\d+\s+", k):
        return True
    return kalip_mi_tur(k, kalip_adlari)


def tur_etiketi(tur_adi):
    """C yardımcı işlev adlarında kullanılan ASCII tür etiketini döner (örn. 'gercek64', 'belki_tam32', 'dizi_tam32')."""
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
    if k.endswith(" dizisi"):
        return f"dizi_{tur_etiketi(k[:-7].strip())}"
    if m := re.match(r"^(\d+)\s+(.+)$", k):
        return f"arr_{m.group(1)}_{tur_etiketi(m.group(2).strip())}"
    if kalip_mi_tur(k):
        return f"kalip_{c_ad_parcasi(k)}"
    esleme = {
        "tam8": "tam8", "tam16": "tam16", "tam32": "tam32", "tam64": "tam64",
        "doğal8": "dogal8", "doğal16": "dogal16", "doğal32": "dogal32", "doğal64": "dogal64",
        "bayt": "dogal8", "boyut": "boyut",
        "gerçek32": "gercek32", "gerçek64": "gercek64", "gerçek": "gercek64",
        "mantık": "mantik", "karakter": "karakter", "metin": "metin", "boş": "bos"
    }
    return esleme.get(k, ascii_katla(k))


def tur_c_karsiligi(tur_adi, dugum=None):
    """Petek statik tür adını C11 tür adına dönüştürür."""
    if not tur_adi:
        return "void"
    k = kanonik_tur(tur_adi)
    satir = getattr(dugum, "satir", 0) if dugum else 0
    sutun = getattr(dugum, "sutun", 0) if dugum else 0

    if k == "Bölge":
        return "p_bolge"
    if sonuc_turlerini_ayir(k) is not None:
        return f"p_{tur_etiketi(k)}"
    if sozluk_turlerini_ayir(k) is not None:
        return f"p_{tur_etiketi(k)}"
    if k.startswith("belki "):
        alt = k[6:].strip()
        alt_tag = tur_etiketi(alt)
        return f"p_belki_{alt_tag}"
    if k.startswith("kesit "):
        alt = k[6:].strip()
        return f"p_kesit_{tur_etiketi(alt)}"
    if k.endswith(" dizisi"):
        alt = k[:-7].strip()
        return f"p_dizi_{tur_etiketi(alt)}"
    if m := re.match(r"^(\d+)\s+(.+)$", k):
        return f"p_arr_{m.group(1)}_{tur_etiketi(m.group(2).strip())}"
    if kalip_mi_tur(k):
        return f"p_kalip_{c_ad_parcasi(k)}"
    if k in ("tam8",):
        return "int8_t"
    if k in ("tam16",):
        return "int16_t"
    if k in ("tam32",):
        return "int32_t"
    if k in ("tam64", "tam"):
        return "int64_t"
    if k in ("doğal8", "bayt", "dogal8"):
        return "uint8_t"
    if k in ("doğal16", "dogal16"):
        return "uint16_t"
    if k in ("doğal32", "dogal32"):
        return "uint32_t"
    if k in ("doğal64", "doğal", "dogal64", "dogal", "boyut"):
        return "uint64_t"
    if k in ("gerçek32", "gercek32"):
        return "float"
    if k in ("gerçek64", "gerçek", "gercek64", "gercek"):
        return "double"
    if k in ("mantık", "mantik"):
        return "bool"
    if k in ("karakter", "harf"):
        return "uint32_t"
    if k in ("metin",):
        return "const char*"
    if k in ("boş", "bos", "yok", "void"):
        return "void"

    raise PetekHatasi(f"C arka ucunda henüz desteklenmiyor: {tur_adi}", satir=satir, sutun=sutun)


# Petek iletilerinin rengi (hata.renkli_mi ile aynı kural); iki çalışma zamanı da tuzak bloğundan önce ekler
C_RENK_KARARI = r"""#if defined(_WIN32)
#include <io.h>
#define P_ISATTY(fd) _isatty(fd)
#else
#include <unistd.h>
#define P_ISATTY(fd) isatty(fd)
#endif

/* Petek iletilerinin rengi (yorumlayıcıdaki hata.renkli_mi ile aynı kural): NO_COLOR boş değilse renksiz, FORCE_COLOR
   boş değilse renkli; ikisi de yoksa standart hata terminalse ve TERM "dumb" değilse renkli. Programın kendi çıktısına
   dokunulmaz. */
static int p_renkli(void) {
    const char *d = getenv("NO_COLOR");
    if (d && d[0]) return 0;
    d = getenv("FORCE_COLOR");
    if (d && d[0]) return 1;
    d = getenv("TERM");
    if (d && strcmp(d, "dumb") == 0) return 0;
    return P_ISATTY(2) ? 1 : 0;
}

"""


C_CALISMA_ZAMANI_BASLIGI = r"""/* Petek C Arka Ucu Çalışma Zamanı Yardımcıları */
#include <stdio.h>
#include <stdint.h>
#include <inttypes.h>
#include <stdbool.h>
#include <math.h>
#include <string.h>
#include <stdlib.h>

#if defined(__GNUC__) || defined(__clang__)
#define P_NORETURN __attribute__((noreturn))
#else
#define P_NORETURN
#endif

/* Arena Bellek Ayırıcı (Aşama E açık ayırıcı K14'e kadar geçici) */
typedef struct p_arena_chunk {
    struct p_arena_chunk *next;
    size_t capacity;
    size_t used;
    char data[];
} p_arena_chunk;

static p_arena_chunk *p_arena_head = NULL;
static int64_t p_arena_total_used = 0;

static void* p_arena_alloc(size_t size) {
    size = (size + 7) & ~7;
    if (p_arena_head == NULL || p_arena_head->used + size > p_arena_head->capacity) {
        size_t cap = 65536;
        if (size > cap) cap = size;
        p_arena_chunk *chunk = (p_arena_chunk*)malloc(sizeof(p_arena_chunk) + cap);
        if (!chunk) {
            fprintf(stderr, "Bellek yetersiz!\n");
            exit(1);
        }
        chunk->capacity = cap;
        chunk->used = 0;
        chunk->next = p_arena_head;
        p_arena_head = chunk;
    }
    void *ptr = p_arena_head->data + p_arena_head->used;
    p_arena_head->used += size;
    p_arena_total_used += (int64_t)size;
    return ptr;
}

static void p_arena_free_all(void) {
    p_arena_chunk *c = p_arena_head;
    while (c) {
        p_arena_chunk *next = c->next;
        free(c);
        c = next;
    }
    p_arena_head = NULL;
    p_arena_total_used = 0;
}

/* Bölge Bellek Ayırıcısı (K14: O(1) İşaretle / Geri Sar) */
typedef struct {
    p_arena_chunk *saved_chunk;
    size_t saved_used;
    int64_t start_total_used;
    bool aktif;
} p_bolge;

static inline p_bolge p_bolge_ac(void) {
    p_bolge b;
    b.saved_chunk = p_arena_head;
    b.saved_used = p_arena_head ? p_arena_head->used : 0;
    b.start_total_used = p_arena_total_used;
    b.aktif = true;
    return b;
}

static inline void p_bolge_sifirla(p_bolge *b) {
    if (!b->aktif) return;
    while (p_arena_head != b->saved_chunk && p_arena_head != NULL) {
        p_arena_chunk *eski = p_arena_head;
        p_arena_head = eski->next;
        free(eski);
    }
    if (p_arena_head != NULL) {
        p_arena_head->used = b->saved_used;
    }
    p_arena_total_used = b->start_total_used;
}

static inline void p_bolge_kapat(p_bolge *b) {
    if (b->aktif) {
        p_bolge_sifirla(b);
        b->aktif = false;
    }
}

static inline int64_t p_bolge_kullanilan(const p_bolge *b) {
    if (!b->aktif) return 0;
    int64_t fark = p_arena_total_used - b->start_total_used;
    return fark >= 0 ? fark : 0;
}

static inline bool p_bolge_aktif_mi(const p_bolge *b) {
    return b->aktif;
}

/* Kaynak Kod ve Hata Raporlama Meta Verileri */
extern const char *p_dosya_adi;
extern const char *p_kaynak_satirlari[];
extern const int p_kaynak_satir_sayisi;

/* 128-bit Tamsayı Formatlama */
static void p_i128_to_str(__int128 v, char *out) {
    if (v == 0) { strcpy(out, "0"); return; }
    char buf[64];
    int idx = 0;
    bool neg = false;
    unsigned __int128 u;
    if (v < 0) {
        neg = true;
        u = -(unsigned __int128)v;
    } else {
        u = (unsigned __int128)v;
    }
    while (u > 0) {
        buf[idx++] = (char)('0' + (u % 10));
        u /= 10;
    }
    int o = 0;
    if (neg) out[o++] = '-';
    for (int i = idx - 1; i >= 0; i--) {
        out[o++] = buf[i];
    }
    out[o] = '\0';
}

static void p_u128_to_str(unsigned __int128 u, char *out) {
    if (u == 0) { strcpy(out, "0"); return; }
    char buf[64];
    int idx = 0;
    while (u > 0) {
        buf[idx++] = (char)('0' + (u % 10));
        u /= 10;
    }
    int o = 0;
    for (int i = idx - 1; i >= 0; i--) {
        out[o++] = buf[i];
    }
    out[o] = '\0';
}

/* Birebir Tuzak ve Hata Bloğu Çıktısı (standart hataya; önce standart çıktı boşaltılır; renk p_renkli ile) */
static P_NORETURN void p_tuzak_blok(const char *tur_adi, const char *mesaj, int satir, int sutun, const char *ipucu) {
    fflush(stdout);
    int r = p_renkli();
    const char *sari = r ? "\033[1;33m" : "", *kalin = r ? "\033[1m" : "", *mavi = r ? "\033[36m" : "";
    const char *yesil = r ? "\033[1;32m" : "", *sifir = r ? "\033[0m" : "";
    fprintf(stderr, "%s\xf0\x9f\x90\x9d [Petek %s] %s", sari, tur_adi, p_dosya_adi);
    if (satir > 0) {
        fprintf(stderr, " - Satır %d", satir);
        if (sutun > 0) {
            fprintf(stderr, ", Sütun %d", sutun);
        }
    }
    fprintf(stderr, "%s\n  %s%s%s\n", sifir, kalin, mesaj, sifir);

    if (satir > 0 && satir <= p_kaynak_satir_sayisi) {
        const char *kod_satiri = p_kaynak_satirlari[satir - 1];
        char satir_no[32];
        snprintf(satir_no, sizeof(satir_no), "%d | ", satir);
        fprintf(stderr, "  %s%s%s%s\n", mavi, satir_no, sifir, kod_satiri);
        if (sutun > 0) {
            int no_len = (int)strlen(satir_no);
            int bosluk_adet = no_len + sutun - 1;
            fprintf(stderr, "  ");
            for (int i = 0; i < bosluk_adet; i++) fputc(' ', stderr);
            fprintf(stderr, "%s^%s\n", sari, sifir);
        }
    }

    if (ipucu && ipucu[0]) {
        fprintf(stderr, "  %s\xf0\x9f\x8d\xaf Petek İpucu:%s %s\n", yesil, sifir, ipucu);
    }
    fflush(stderr);
    exit(1);
}

static P_NORETURN void p_tuzak_islem_tasma_i128(const char *op, __int128 a, __int128 b, __int128 res, const char *tur_adi, const char *alt_str, const char *ust_str, int satir, int sutun) {
    char s_a[64], s_b[64], s_res[64], msg[512];
    p_i128_to_str(a, s_a);
    p_i128_to_str(b, s_b);
    p_i128_to_str(res, s_res);
    snprintf(msg, sizeof(msg), "Taşma: %s %s %s = %s, '%s' aralığının (%s .. %s) dışında.", s_a, op, s_b, s_res, tur_adi, alt_str, ust_str);
    p_tuzak_blok("Taşma Hatası", msg, satir, sutun, "Daha geniş bir tür kullan (tam64) ya da taşma davranışını açıkça seç: sarmal_topla / doygun_topla.");
}

static P_NORETURN void p_tuzak_islem_tasma_u128(const char *op, unsigned __int128 a, unsigned __int128 b, unsigned __int128 res, const char *tur_adi, const char *alt_str, const char *ust_str, int satir, int sutun) {
    char s_a[64], s_b[64], s_res[64], msg[512];
    p_u128_to_str(a, s_a);
    p_u128_to_str(b, s_b);
    p_u128_to_str(res, s_res);
    snprintf(msg, sizeof(msg), "Taşma: %s %s %s = %s, '%s' aralığının (%s .. %s) dışında.", s_a, op, s_b, s_res, tur_adi, alt_str, ust_str);
    p_tuzak_blok("Taşma Hatası", msg, satir, sutun, "Daha geniş bir tür kullan (tam64) ya da taşma davranışını açıkça seç: sarmal_topla / doygun_topla.");
}

static P_NORETURN void p_tuzak_eksi_tasma_i128(__int128 a, __int128 res, const char *tur_adi, const char *alt_str, const char *ust_str, int satir, int sutun) {
    char s_a[64], s_res[64], msg[512];
    p_i128_to_str(a, s_a);
    p_i128_to_str(res, s_res);
    snprintf(msg, sizeof(msg), "Taşma: -(%s) = %s, '%s' aralığının (%s .. %s) dışında.", s_a, s_res, tur_adi, alt_str, ust_str);
    p_tuzak_blok("Taşma Hatası", msg, satir, sutun, "Daha geniş bir tür kullan (tam64) ya da taşma davranışını açıkça seç.");
}

static P_NORETURN void p_tuzak_sifira_bolme(int satir, int sutun) {
    p_tuzak_blok("Çalışma Zamanı Hatası", "Sıfıra bölme hatası: Bölen 0 olamaz.", satir, sutun, "Bölenin 0 olmadığını denetle.");
}

static P_NORETURN void p_tuzak_negatif_us(int satir, int sutun) {
    p_tuzak_blok("Çalışma Zamanı Hatası", "Negatif üs hatası: Sistem kipinde tam sayı üssü negatif olamaz.", satir, sutun, "Pozitif bir üs kullan veya gerçek sayıya dönüştür.");
}

static P_NORETURN void p_tuzak_kaydirma(int64_t n, const char *tur_adi, int w, int satir, int sutun) {
    char msg[256];
    snprintf(msg, sizeof(msg), "Geçersiz kaydırma miktarı: %lld. '%s' (%d bit) için kaydırma miktarı 0 .. %d aralığında olmalıdır.", (long long)n, tur_adi, w, w - 1);
    p_tuzak_blok("Taşma Hatası", msg, satir, sutun, "Kaydırma miktarını türün bit genişliği içinde tut.");
}

static P_NORETURN void p_tuzak_mutlak_tasma_i128(__int128 a, __int128 res, const char *tur_adi, const char *alt_str, const char *ust_str, int satir, int sutun) {
    char s_a[64], s_res[64], msg[512];
    p_i128_to_str(a, s_a);
    p_i128_to_str(res, s_res);
    snprintf(msg, sizeof(msg), "Taşma: mutlak(%s) = %s, '%s' aralığının (%s .. %s) dışında.", s_a, s_res, tur_adi, alt_str, ust_str);
    p_tuzak_blok("Taşma Hatası", msg, satir, sutun, "Daha geniş bir tür kullan.");
}

static P_NORETURN void p_tuzak_karekok_negatif(int satir, int sutun) {
    p_tuzak_blok("Çalışma Zamanı Hatası", "Geçersiz işlem: Negatif sayının karekökü alınamaz.", satir, sutun, "Pozitif bir sayı ver.");
}

static inline void p_dogrula(bool kosul, const char *mesaj, int satir, int sutun) {
    if (!kosul) {
        const char *m = (mesaj && mesaj[0]) ? mesaj : "Doğrulama başarısız.";
        p_tuzak_blok("Doğrulama Hatası", m, satir, sutun, NULL);
    }
}

static inline P_NORETURN void p_tuzak_deger_al_bos(int satir, int sutun) {
    p_tuzak_blok("Çalışma Zamanı Hatası", "'boş' olan bir 'belki' değerinden 'değer_al' ile değer alınamaz.", satir, sutun, "Önce 'boş_mu(x)' ile denetle ya da 'x boşsa varsayılan' kullan.");
}

static inline P_NORETURN void p_tuzak_deger_al_hatali(int satir, int sutun) {
    p_tuzak_blok("Çalışma Zamanı Hatası", "Hatalı bir 'Sonuç' değerinden 'değer_al' ile değer alınamaz.", satir, sutun, "Önce 'hatalı_mı(s)' ile denetle ya da 'olmazsa' kullan.");
}

static inline P_NORETURN void p_tuzak_hata_al_basarili(int satir, int sutun) {
    p_tuzak_blok("Çalışma Zamanı Hatası", "Başarılı bir 'Sonuç' değerinden 'hata_al' ile hata alınamaz.", satir, sutun, "Önce 'hatalı_mı(s)' ile denetle ya da 'olmazsa' kullan.");
}

static P_NORETURN void p_tuzak_donusum_tasma_i128(__int128 val, const char *hedef_tur, const char *alt_str, const char *ust_str, int satir, int sutun) {
    char s_val[64], msg[256];
    p_i128_to_str(val, s_val);
    snprintf(msg, sizeof(msg), "%s, '%s' aralığına (%s .. %s) sığmaz.", s_val, hedef_tur, alt_str, ust_str);
    p_tuzak_blok("Taşma Hatası", msg, satir, sutun, "Değeri önce denetle ya da daha geniş bir tür seç.");
}

static P_NORETURN void p_tuzak_donusum_tasma_u128(unsigned __int128 val, const char *hedef_tur, const char *alt_str, const char *ust_str, int satir, int sutun) {
    char s_val[64], msg[256];
    p_u128_to_str(val, s_val);
    snprintf(msg, sizeof(msg), "%s, '%s' aralığına (%s .. %s) sığmaz.", s_val, hedef_tur, alt_str, ust_str);
    p_tuzak_blok("Taşma Hatası", msg, satir, sutun, "Değeri önce denetle ya da daha geniş bir tür seç.");
}

static P_NORETURN void p_tuzak_donusum_tasma_double(double val, const char *hedef_tur, const char *alt_str, const char *ust_str, int satir, int sutun) {
    char s_val[128], msg[320];
    if (fabs(val) < 1e30) {
        snprintf(s_val, sizeof(s_val), "%.0f", val);
    } else {
        snprintf(s_val, sizeof(s_val), "%g", val);
    }
    snprintf(msg, sizeof(msg), "%s, '%s' aralığına (%s .. %s) sığmaz.", s_val, hedef_tur, alt_str, ust_str);
    p_tuzak_blok("Taşma Hatası", msg, satir, sutun, "Değeri önce denetle ya da daha geniş bir tür seç.");
}

static P_NORETURN void p_tuzak_metin_donusum_gecersiz(const char *s, const char *hedef_tur, int satir, int sutun) {
    char msg[256];
    snprintf(msg, sizeof(msg), "'%s', '%s' türüne dönüştürülemez.", s, hedef_tur);
    p_tuzak_blok("Taşma Hatası", msg, satir, sutun, "Geçerli bir sayı metni ver.");
}

static P_NORETURN void p_tuzak_gecersiz_karakter(uint64_t cp, int satir, int sutun) {
    char msg[128];
    snprintf(msg, sizeof(msg), "%" PRIu64 " geçerli bir Unicode karakter kodu değildir.", cp);
    p_tuzak_blok("Çalışma Zamanı Hatası", msg, satir, sutun, "0 ile 0x10FFFF arasında ve vekil aralığı (0xD800-0xDFFF) dışında bir kod noktası ver.");
}

static P_NORETURN void p_tuzak_tek_karakter_degil(const char *s, int satir, int sutun) {
    char msg[256];
    snprintf(msg, sizeof(msg), "'%s' tek bir karakter değil; karakter() yalnızca tek karakterlik metinleri kabul eder.", s);
    p_tuzak_blok("Çalışma Zamanı Hatası", msg, satir, sutun, NULL);
}

/* İşaretli ve İşaretsiz Taşma Denetimli Aritmetik */
static inline int8_t p_topla_tam8(int8_t a, int8_t b, int satir, int sutun) {
    int32_t r = (int32_t)a + (int32_t)b;
    if (r < -128 || r > 127) p_tuzak_islem_tasma_i128("+", a, b, r, "tam8", "-128", "127", satir, sutun);
    return (int8_t)r;
}
static inline int8_t p_cikar_tam8(int8_t a, int8_t b, int satir, int sutun) {
    int32_t r = (int32_t)a - (int32_t)b;
    if (r < -128 || r > 127) p_tuzak_islem_tasma_i128("-", a, b, r, "tam8", "-128", "127", satir, sutun);
    return (int8_t)r;
}
static inline int8_t p_carp_tam8(int8_t a, int8_t b, int satir, int sutun) {
    int32_t r = (int32_t)a * (int32_t)b;
    if (r < -128 || r > 127) p_tuzak_islem_tasma_i128("*", a, b, r, "tam8", "-128", "127", satir, sutun);
    return (int8_t)r;
}
static inline int8_t p_eksi_tam8(int8_t a, int satir, int sutun) {
    if (a == -128) p_tuzak_eksi_tasma_i128(a, 128, "tam8", "-128", "127", satir, sutun);
    return (int8_t)(-a);
}

static inline int16_t p_topla_tam16(int16_t a, int16_t b, int satir, int sutun) {
    int32_t r = (int32_t)a + (int32_t)b;
    if (r < -32768 || r > 32767) p_tuzak_islem_tasma_i128("+", a, b, r, "tam16", "-32768", "32767", satir, sutun);
    return (int16_t)r;
}
static inline int16_t p_cikar_tam16(int16_t a, int16_t b, int satir, int sutun) {
    int32_t r = (int32_t)a - (int32_t)b;
    if (r < -32768 || r > 32767) p_tuzak_islem_tasma_i128("-", a, b, r, "tam16", "-32768", "32767", satir, sutun);
    return (int16_t)r;
}
static inline int16_t p_carp_tam16(int16_t a, int16_t b, int satir, int sutun) {
    int32_t r = (int32_t)a * (int32_t)b;
    if (r < -32768 || r > 32767) p_tuzak_islem_tasma_i128("*", a, b, r, "tam16", "-32768", "32767", satir, sutun);
    return (int16_t)r;
}
static inline int16_t p_eksi_tam16(int16_t a, int satir, int sutun) {
    if (a == -32768) p_tuzak_eksi_tasma_i128(a, 32768, "tam16", "-32768", "32767", satir, sutun);
    return (int16_t)(-a);
}

static inline int32_t p_topla_tam32(int32_t a, int32_t b, int satir, int sutun) {
    int64_t r = (int64_t)a + (int64_t)b;
    if (r < -2147483648LL || r > 2147483647LL) p_tuzak_islem_tasma_i128("+", a, b, r, "tam32", "-2147483648", "2147483647", satir, sutun);
    return (int32_t)r;
}
static inline int32_t p_cikar_tam32(int32_t a, int32_t b, int satir, int sutun) {
    int64_t r = (int64_t)a - (int64_t)b;
    if (r < -2147483648LL || r > 2147483647LL) p_tuzak_islem_tasma_i128("-", a, b, r, "tam32", "-2147483648", "2147483647", satir, sutun);
    return (int32_t)r;
}
static inline int32_t p_carp_tam32(int32_t a, int32_t b, int satir, int sutun) {
    int64_t r = (int64_t)a * (int64_t)b;
    if (r < -2147483648LL || r > 2147483647LL) p_tuzak_islem_tasma_i128("*", a, b, r, "tam32", "-2147483648", "2147483647", satir, sutun);
    return (int32_t)r;
}
static inline int32_t p_eksi_tam32(int32_t a, int satir, int sutun) {
    if (a == (-2147483647 - 1)) p_tuzak_eksi_tasma_i128(a, 2147483648LL, "tam32", "-2147483648", "2147483647", satir, sutun);
    return -a;
}

static inline int64_t p_topla_tam64(int64_t a, int64_t b, int satir, int sutun) {
    __int128 r = (__int128)a + (__int128)b;
    if (r < (__int128)(-9223372036854775807LL - 1LL) || r > (__int128)9223372036854775807LL) {
        p_tuzak_islem_tasma_i128("+", a, b, r, "tam64", "-9223372036854775808", "9223372036854775807", satir, sutun);
    }
    return (int64_t)r;
}
static inline int64_t p_cikar_tam64(int64_t a, int64_t b, int satir, int sutun) {
    __int128 r = (__int128)a - (__int128)b;
    if (r < (__int128)(-9223372036854775807LL - 1LL) || r > (__int128)9223372036854775807LL) {
        p_tuzak_islem_tasma_i128("-", a, b, r, "tam64", "-9223372036854775808", "9223372036854775807", satir, sutun);
    }
    return (int64_t)r;
}
static inline int64_t p_carp_tam64(int64_t a, int64_t b, int satir, int sutun) {
    __int128 r = (__int128)a * (__int128)b;
    if (r < (__int128)(-9223372036854775807LL - 1LL) || r > (__int128)9223372036854775807LL) {
        p_tuzak_islem_tasma_i128("*", a, b, r, "tam64", "-9223372036854775808", "9223372036854775807", satir, sutun);
    }
    return (int64_t)r;
}
static inline int64_t p_eksi_tam64(int64_t a, int satir, int sutun) {
    if (a == (-9223372036854775807LL - 1LL)) {
        __int128 res = -(__int128)a;
        p_tuzak_eksi_tasma_i128(a, res, "tam64", "-9223372036854775808", "9223372036854775807", satir, sutun);
    }
    return -a;
}

static inline uint8_t p_topla_dogal8(uint8_t a, uint8_t b, int satir, int sutun) {
    uint32_t r = (uint32_t)a + (uint32_t)b;
    if (r > 255) p_tuzak_islem_tasma_u128("+", a, b, r, "doğal8", "0", "255", satir, sutun);
    return (uint8_t)r;
}
static inline uint8_t p_cikar_dogal8(uint8_t a, uint8_t b, int satir, int sutun) {
    if (a < b) {
        __int128 r = (__int128)a - (__int128)b;
        p_tuzak_islem_tasma_i128("-", a, b, r, "doğal8", "0", "255", satir, sutun);
    }
    return a - b;
}
static inline uint8_t p_carp_dogal8(uint8_t a, uint8_t b, int satir, int sutun) {
    uint32_t r = (uint32_t)a * (uint32_t)b;
    if (r > 255) p_tuzak_islem_tasma_u128("*", a, b, r, "doğal8", "0", "255", satir, sutun);
    return (uint8_t)r;
}

static inline uint16_t p_topla_dogal16(uint16_t a, uint16_t b, int satir, int sutun) {
    uint32_t r = (uint32_t)a + (uint32_t)b;
    if (r > 65535) p_tuzak_islem_tasma_u128("+", a, b, r, "doğal16", "0", "65535", satir, sutun);
    return (uint16_t)r;
}
static inline uint16_t p_cikar_dogal16(uint16_t a, uint16_t b, int satir, int sutun) {
    if (a < b) {
        __int128 r = (__int128)a - (__int128)b;
        p_tuzak_islem_tasma_i128("-", a, b, r, "doğal16", "0", "65535", satir, sutun);
    }
    return a - b;
}
static inline uint16_t p_carp_dogal16(uint16_t a, uint16_t b, int satir, int sutun) {
    uint32_t r = (uint32_t)a * (uint32_t)b;
    if (r > 65535) p_tuzak_islem_tasma_u128("*", a, b, r, "doğal16", "0", "65535", satir, sutun);
    return (uint16_t)r;
}

static inline uint32_t p_topla_dogal32(uint32_t a, uint32_t b, int satir, int sutun) {
    uint64_t r = (uint64_t)a + (uint64_t)b;
    if (r > 4294967295ULL) p_tuzak_islem_tasma_u128("+", a, b, r, "doğal32", "0", "4294967295", satir, sutun);
    return (uint32_t)r;
}
static inline uint32_t p_cikar_dogal32(uint32_t a, uint32_t b, int satir, int sutun) {
    if (a < b) {
        __int128 r = (__int128)a - (__int128)b;
        p_tuzak_islem_tasma_i128("-", a, b, r, "doğal32", "0", "4294967295", satir, sutun);
    }
    return a - b;
}
static inline uint32_t p_carp_dogal32(uint32_t a, uint32_t b, int satir, int sutun) {
    uint64_t r = (uint64_t)a * (uint64_t)b;
    if (r > 4294967295ULL) p_tuzak_islem_tasma_u128("*", a, b, r, "doğal32", "0", "4294967295", satir, sutun);
    return (uint32_t)r;
}

static inline uint64_t p_topla_dogal64(uint64_t a, uint64_t b, int satir, int sutun) {
    unsigned __int128 r = (unsigned __int128)a + (unsigned __int128)b;
    if (r > (unsigned __int128)18446744073709551615ULL) {
        p_tuzak_islem_tasma_u128("+", a, b, r, "doğal64", "0", "18446744073709551615", satir, sutun);
    }
    return (uint64_t)r;
}
static inline uint64_t p_cikar_dogal64(uint64_t a, uint64_t b, int satir, int sutun) {
    if (a < b) {
        __int128 r = (__int128)a - (__int128)b;
        p_tuzak_islem_tasma_i128("-", a, b, r, "doğal64", "0", "18446744073709551615", satir, sutun);
    }
    return a - b;
}
static inline uint64_t p_carp_dogal64(uint64_t a, uint64_t b, int satir, int sutun) {
    unsigned __int128 r = (unsigned __int128)a * (unsigned __int128)b;
    if (r > (unsigned __int128)18446744073709551615ULL) {
        p_tuzak_islem_tasma_u128("*", a, b, r, "doğal64", "0", "18446744073709551615", satir, sutun);
    }
    return (uint64_t)r;
}

static inline uint64_t p_topla_boyut(uint64_t a, uint64_t b, int satir, int sutun) {
    unsigned __int128 r = (unsigned __int128)a + (unsigned __int128)b;
    if (r > (unsigned __int128)18446744073709551615ULL) {
        p_tuzak_islem_tasma_u128("+", a, b, r, "boyut", "0", "18446744073709551615", satir, sutun);
    }
    return (uint64_t)r;
}
static inline uint64_t p_cikar_boyut(uint64_t a, uint64_t b, int satir, int sutun) {
    if (a < b) {
        __int128 r = (__int128)a - (__int128)b;
        p_tuzak_islem_tasma_i128("-", a, b, r, "boyut", "0", "18446744073709551615", satir, sutun);
    }
    return a - b;
}
static inline uint64_t p_carp_boyut(uint64_t a, uint64_t b, int satir, int sutun) {
    unsigned __int128 r = (unsigned __int128)a * (unsigned __int128)b;
    if (r > (unsigned __int128)18446744073709551615ULL) {
        p_tuzak_islem_tasma_u128("*", a, b, r, "boyut", "0", "18446744073709551615", satir, sutun);
    }
    return (uint64_t)r;
}

/* Gerçek Sayı Aritmetiği */
static inline float p_topla_gercek32(float a, float b, int satir, int sutun) { (void)satir; (void)sutun; return (float)(a + b); }
static inline float p_cikar_gercek32(float a, float b, int satir, int sutun) { (void)satir; (void)sutun; return (float)(a - b); }
static inline float p_carp_gercek32(float a, float b, int satir, int sutun) { (void)satir; (void)sutun; return (float)(a * b); }
static inline float p_bol_gercek32(float a, float b, int satir, int sutun) {
    if (b == 0.0f) p_tuzak_sifira_bolme(satir, sutun);
    return (float)(a / b);
}
static inline float p_eksi_gercek32(float a, int satir, int sutun) { (void)satir; (void)sutun; return -a; }

static inline double p_topla_gercek64(double a, double b, int satir, int sutun) { (void)satir; (void)sutun; return a + b; }
static inline double p_cikar_gercek64(double a, double b, int satir, int sutun) { (void)satir; (void)sutun; return a - b; }
static inline double p_carp_gercek64(double a, double b, int satir, int sutun) { (void)satir; (void)sutun; return a * b; }
static inline double p_bol_gercek64(double a, double b, int satir, int sutun) {
    if (b == 0.0) p_tuzak_sifira_bolme(satir, sutun);
    return a / b;
}
static inline double p_eksi_gercek64(double a, int satir, int sutun) { (void)satir; (void)sutun; return -a; }

/* Taban Bölme ve Kalan (// ve %) */
#define P_DEF_TABAN_DIV_REM_SIGNED(type, name, min_val, type_str, alt_str, ust_str) \
static inline type p_taban_bol_##name(type a, type b, int satir, int sutun) { \
    if (b == 0) p_tuzak_sifira_bolme(satir, sutun); \
    if (a == min_val && b == -1) { \
        __int128 r = -(__int128)min_val; \
        p_tuzak_islem_tasma_i128("//", a, b, r, type_str, alt_str, ust_str, satir, sutun); \
    } \
    type q = a / b; \
    type r = a % b; \
    if (r != 0 && ((a < 0) ^ (b < 0))) { \
        q -= 1; \
    } \
    return q; \
} \
static inline type p_taban_kalan_##name(type a, type b, int satir, int sutun) { \
    if (b == 0) p_tuzak_sifira_bolme(satir, sutun); \
    if (a == min_val && b == -1) return 0; \
    type r = a % b; \
    if (r != 0 && ((a < 0) ^ (b < 0))) { \
        r += b; \
    } \
    return r; \
}

#define P_DEF_TABAN_DIV_REM_UNSIGNED(type, name) \
static inline type p_taban_bol_##name(type a, type b, int satir, int sutun) { \
    if (b == 0) p_tuzak_sifira_bolme(satir, sutun); \
    return a / b; \
} \
static inline type p_taban_kalan_##name(type a, type b, int satir, int sutun) { \
    if (b == 0) p_tuzak_sifira_bolme(satir, sutun); \
    return a % b; \
}

P_DEF_TABAN_DIV_REM_SIGNED(int8_t, tam8, -128, "tam8", "-128", "127")
P_DEF_TABAN_DIV_REM_SIGNED(int16_t, tam16, -32768, "tam16", "-32768", "32767")
P_DEF_TABAN_DIV_REM_SIGNED(int32_t, tam32, (-2147483647 - 1), "tam32", "-2147483648", "2147483647")
P_DEF_TABAN_DIV_REM_SIGNED(int64_t, tam64, (-9223372036854775807LL - 1LL), "tam64", "-9223372036854775808", "9223372036854775807")

P_DEF_TABAN_DIV_REM_UNSIGNED(uint8_t, dogal8)
P_DEF_TABAN_DIV_REM_UNSIGNED(uint16_t, dogal16)
P_DEF_TABAN_DIV_REM_UNSIGNED(uint32_t, dogal32)
P_DEF_TABAN_DIV_REM_UNSIGNED(uint64_t, dogal64)

/* Gerçek Sayılarda Taban Bölme ve Kalan (Python float divmod ile birebir) */
static inline double p_taban_bol_gercek64(double vx, double wx, int satir, int sutun) { \
    if (wx == 0.0) p_tuzak_sifira_bolme(satir, sutun); \
    double mod = fmod(vx, wx); \
    double div = (vx - mod) / wx; \
    if (mod != 0.0) { \
        if ((wx < 0.0) != (mod < 0.0)) { \
            mod += wx; \
            div -= 1.0; \
        } \
    } else { \
        div = copysign(div, vx / wx); \
    } \
    double floordiv = floor(div); \
    if (div - floordiv > 0.5) floordiv += 1.0; \
    return floordiv; \
}

static inline double p_taban_kalan_gercek64(double vx, double wx, int satir, int sutun) { \
    if (wx == 0.0) p_tuzak_sifira_bolme(satir, sutun); \
    double mod = fmod(vx, wx); \
    if (mod != 0.0) { \
        if ((wx < 0.0) != (mod < 0.0)) { \
            mod += wx; \
        } \
    } else { \
        mod = copysign(0.0, wx); \
    } \
    return mod; \
}

static inline float p_taban_bol_gercek32(float vx, float wx, int satir, int sutun) { \
    return (float)p_taban_bol_gercek64((double)vx, (double)wx, satir, sutun); \
}
static inline float p_taban_kalan_gercek32(float vx, float wx, int satir, int sutun) { \
    return (float)p_taban_kalan_gercek64((double)vx, (double)wx, satir, sutun); \
}

/* Sıfıra Kesen Bölme ve Kalan (kes_böl / kes_kalan) */
#define P_DEF_KES_DIV_REM_SIGNED(type, name, min_val, type_str, alt_str, ust_str) \
static inline type p_kes_bol_##name(type a, type b, int satir, int sutun) { \
    if (b == 0) p_tuzak_sifira_bolme(satir, sutun); \
    if (a == min_val && b == -1) { \
        char msg[256]; \
        snprintf(msg, sizeof(msg), "Taşma: kes_böl(%lld, %lld), '%s' aralığının (%s .. %s) dışında.", (long long)a, (long long)b, type_str, alt_str, ust_str); \
        p_tuzak_blok("Taşma Hatası", msg, satir, sutun, "Daha geniş bir tür kullan."); \
    } \
    return a / b; \
} \
static inline type p_kes_kalan_##name(type a, type b, int satir, int sutun) { \
    if (b == 0) p_tuzak_sifira_bolme(satir, sutun); \
    if (a == min_val && b == -1) return 0; \
    return a % b; \
}

#define P_DEF_KES_DIV_REM_UNSIGNED(type, name) \
static inline type p_kes_bol_##name(type a, type b, int satir, int sutun) { \
    if (b == 0) p_tuzak_sifira_bolme(satir, sutun); \
    return a / b; \
} \
static inline type p_kes_kalan_##name(type a, type b, int satir, int sutun) { \
    if (b == 0) p_tuzak_sifira_bolme(satir, sutun); \
    return a % b; \
}

P_DEF_KES_DIV_REM_SIGNED(int8_t, tam8, -128, "tam8", "-128", "127")
P_DEF_KES_DIV_REM_SIGNED(int16_t, tam16, -32768, "tam16", "-32768", "32767")
P_DEF_KES_DIV_REM_SIGNED(int32_t, tam32, (-2147483647 - 1), "tam32", "-2147483648", "2147483647")
P_DEF_KES_DIV_REM_SIGNED(int64_t, tam64, (-9223372036854775807LL - 1LL), "tam64", "-9223372036854775808", "9223372036854775807")

P_DEF_KES_DIV_REM_UNSIGNED(uint8_t, dogal8)
P_DEF_KES_DIV_REM_UNSIGNED(uint16_t, dogal16)
P_DEF_KES_DIV_REM_UNSIGNED(uint32_t, dogal32)
P_DEF_KES_DIV_REM_UNSIGNED(uint64_t, dogal64)

static inline void p_us_metin_hesapla(int64_t base, uint64_t exp, char *out_buf, size_t buf_size) {
    bool negatif = false;
    uint64_t ubase = 0;
    if (base < 0) {
        if (exp % 2 != 0) negatif = true;
        ubase = (uint64_t)(-(base + 1)) + 1;
    } else {
        ubase = (uint64_t)base;
    }
    uint8_t digits[512];
    memset(digits, 0, sizeof(digits));
    digits[0] = 1;
    int len = 1;
    for (uint64_t step = 0; step < exp; step++) {
        uint64_t carry = 0;
        for (int i = 0; i < len; i++) {
            uint64_t cur = (uint64_t)digits[i] * ubase + carry;
            digits[i] = (uint8_t)(cur % 10);
            carry = cur / 10;
        }
        while (carry > 0 && len < 510) {
            digits[len++] = (uint8_t)(carry % 10);
            carry /= 10;
        }
    }
    int pos = 0;
    if (negatif) out_buf[pos++] = '-';
    for (int i = len - 1; i >= 0; i--) {
        if (pos + 1 < (int)buf_size) out_buf[pos++] = '0' + digits[i];
    }
    out_buf[pos] = '\0';
}

/* Tekrarlı Kare Alma ile Üs (^) */
#define P_DEF_US_SIGNED(type, name, type_str, alt_str, ust_str, alt_val, ust_val) \
static inline type p_us_##name(type base, int64_t exp, int satir, int sutun) { \
    if (exp < 0) p_tuzak_negatif_us(satir, sutun); \
    if (base == 0) return (exp == 0) ? 1 : 0; \
    if (base == 1) return 1; \
    if (base == -1) return (exp % 2 == 0) ? 1 : -1; \
    if (exp > 64) { \
        char msg[256]; \
        snprintf(msg, sizeof(msg), "Taşma: %lld ^ %lld, '%s' aralığının (%s .. %s) dışında.", (long long)base, (long long)exp, type_str, alt_str, ust_str); \
        p_tuzak_blok("Taşma Hatası", msg, satir, sutun, "Daha geniş bir tür kullan (tam64) ya da taşma davranışını açıkça seç."); \
    } \
    __int128 res = 1; \
    __int128 b = base; \
    uint64_t e = (uint64_t)exp; \
    bool tasma_var = false; \
    while (e > 0) { \
        if (e & 1) { \
            __int128 carp; \
            if (__builtin_mul_overflow(res, b, &carp)) { \
                tasma_var = true; \
                break; \
            } \
            res = carp; \
        } \
        e >>= 1; \
        if (e > 0) { \
            __int128 b_kare; \
            if (__builtin_mul_overflow(b, b, &b_kare)) { \
                if (e > 0 && (e & 1)) { tasma_var = true; break; } \
            } \
            b = b_kare; \
        } \
    } \
    if (!tasma_var) { \
        if (res < (alt_val) || res > (ust_val)) { \
            tasma_var = true; \
        } \
    } \
    if (tasma_var) { \
        char res_str[512]; \
        p_us_metin_hesapla((int64_t)base, (uint64_t)exp, res_str, sizeof(res_str)); \
        char msg[600]; \
        snprintf(msg, sizeof(msg), "Taşma: %lld ^ %lld = %s, '%s' aralığının (%s .. %s) dışında.", (long long)base, (long long)exp, res_str, type_str, alt_str, ust_str); \
        p_tuzak_blok("Taşma Hatası", msg, satir, sutun, "Daha geniş bir tür kullan (tam64) ya da taşma davranışını açıkça seç: sarmal_topla / doygun_topla."); \
    } \
    return (type)res; \
}

#define P_DEF_US_UNSIGNED(type, name, type_str, alt_str, ust_str, ust_val) \
static inline type p_us_##name(type base, int64_t exp, int satir, int sutun) { \
    if (exp < 0) p_tuzak_negatif_us(satir, sutun); \
    if (base == 0) return (exp == 0) ? 1 : 0; \
    if (base == 1) return 1; \
    if (exp > 64) { \
        char msg[256]; \
        snprintf(msg, sizeof(msg), "Taşma: %llu ^ %lld, '%s' aralığının (%s .. %s) dışında.", (unsigned long long)base, (long long)exp, type_str, alt_str, ust_str); \
        p_tuzak_blok("Taşma Hatası", msg, satir, sutun, "Daha geniş bir tür kullan (tam64) ya da taşma davranışını açıkça seç."); \
    } \
    unsigned __int128 res = 1; \
    unsigned __int128 b = base; \
    uint64_t e = (uint64_t)exp; \
    bool tasma_var = false; \
    while (e > 0) { \
        if (e & 1) { \
            unsigned __int128 carp; \
            if (__builtin_mul_overflow(res, b, &carp)) { \
                tasma_var = true; \
                break; \
            } \
            res = carp; \
        } \
        e >>= 1; \
        if (e > 0) { \
            unsigned __int128 b_kare; \
            if (__builtin_mul_overflow(b, b, &b_kare)) { \
                if (e > 0 && (e & 1)) { tasma_var = true; break; } \
            } \
            b = b_kare; \
        } \
    } \
    if (!tasma_var) { \
        if (res > (ust_val)) { \
            tasma_var = true; \
        } \
    } \
    if (tasma_var) { \
        char res_str[512]; \
        p_us_metin_hesapla((int64_t)base, (uint64_t)exp, res_str, sizeof(res_str)); \
        char msg[600]; \
        snprintf(msg, sizeof(msg), "Taşma: %llu ^ %lld = %s, '%s' aralığının (%s .. %s) dışında.", (unsigned long long)base, (long long)exp, res_str, type_str, alt_str, ust_str); \
        p_tuzak_blok("Taşma Hatası", msg, satir, sutun, "Daha geniş bir tür kullan (tam64) ya da taşma davranışını açıkça seç: sarmal_topla / doygun_topla."); \
    } \
    return (type)res; \
}

P_DEF_US_SIGNED(int8_t, tam8, "tam8", "-128", "127", -128, 127)
P_DEF_US_SIGNED(int16_t, tam16, "tam16", "-32768", "32767", -32768, 32767)
P_DEF_US_SIGNED(int32_t, tam32, "tam32", "-2147483648", "2147483647", -2147483648LL, 2147483647LL)
P_DEF_US_SIGNED(int64_t, tam64, "tam64", "-9223372036854775808", "9223372036854775807", -9223372036854775807LL - 1LL, 9223372036854775807LL)

P_DEF_US_UNSIGNED(uint8_t, dogal8, "doğal8", "0", "255", 255)
P_DEF_US_UNSIGNED(uint16_t, dogal16, "doğal16", "0", "65535", 65535)
P_DEF_US_UNSIGNED(uint32_t, dogal32, "doğal32", "0", "4294967295", 4294967295ULL)
P_DEF_US_UNSIGNED(uint64_t, dogal64, "doğal64", "0", "18446744073709551615", 18446744073709551615ULL)

static inline double p_us_gercek64(double base, double exp, int satir, int sutun) { \
    (void)satir; (void)sutun; \
    return pow(base, exp); \
}
static inline float p_us_gercek32(float base, float exp, int satir, int sutun) { \
    (void)satir; (void)sutun; \
    return (float)pow((double)base, (double)exp); \
}

/* Sarmal ve Doygun Aritmetik */
static inline int8_t p_sarmal_topla_tam8(int8_t a, int8_t b) { return (int8_t)((uint8_t)a + (uint8_t)b); }
static inline int8_t p_sarmal_cikar_tam8(int8_t a, int8_t b) { return (int8_t)((uint8_t)a - (uint8_t)b); }
static inline int8_t p_sarmal_carp_tam8(int8_t a, int8_t b) { return (int8_t)((uint8_t)a * (uint8_t)b); }

static inline int16_t p_sarmal_topla_tam16(int16_t a, int16_t b) { return (int16_t)((uint16_t)a + (uint16_t)b); }
static inline int16_t p_sarmal_cikar_tam16(int16_t a, int16_t b) { return (int16_t)((uint16_t)a - (uint16_t)b); }
static inline int16_t p_sarmal_carp_tam16(int16_t a, int16_t b) { return (int16_t)((uint16_t)a * (uint16_t)b); }

static inline int32_t p_sarmal_topla_tam32(int32_t a, int32_t b) { return (int32_t)((uint32_t)a + (uint32_t)b); }
static inline int32_t p_sarmal_cikar_tam32(int32_t a, int32_t b) { return (int32_t)((uint32_t)a - (uint32_t)b); }
static inline int32_t p_sarmal_carp_tam32(int32_t a, int32_t b) { return (int32_t)((uint32_t)a * (uint32_t)b); }

static inline int64_t p_sarmal_topla_tam64(int64_t a, int64_t b) { return (int64_t)((uint64_t)a + (uint64_t)b); }
static inline int64_t p_sarmal_cikar_tam64(int64_t a, int64_t b) { return (int64_t)((uint64_t)a - (uint64_t)b); }
static inline int64_t p_sarmal_carp_tam64(int64_t a, int64_t b) { return (int64_t)((uint64_t)a * (uint64_t)b); }

static inline uint8_t p_sarmal_topla_dogal8(uint8_t a, uint8_t b) { return a + b; }
static inline uint8_t p_sarmal_cikar_dogal8(uint8_t a, uint8_t b) { return a - b; }
static inline uint8_t p_sarmal_carp_dogal8(uint8_t a, uint8_t b) { return a * b; }

static inline uint16_t p_sarmal_topla_dogal16(uint16_t a, uint16_t b) { return a + b; }
static inline uint16_t p_sarmal_cikar_dogal16(uint16_t a, uint16_t b) { return a - b; }
static inline uint16_t p_sarmal_carp_dogal16(uint16_t a, uint16_t b) { return a * b; }

static inline uint32_t p_sarmal_topla_dogal32(uint32_t a, uint32_t b) { return a + b; }
static inline uint32_t p_sarmal_cikar_dogal32(uint32_t a, uint32_t b) { return a - b; }
static inline uint32_t p_sarmal_carp_dogal32(uint32_t a, uint32_t b) { return a * b; }

static inline uint64_t p_sarmal_topla_dogal64(uint64_t a, uint64_t b) { return a + b; }
static inline uint64_t p_sarmal_cikar_dogal64(uint64_t a, uint64_t b) { return a - b; }
static inline uint64_t p_sarmal_carp_dogal64(uint64_t a, uint64_t b) { return a * b; }

/* Doygun Aritmetik */
static inline int8_t p_doygun_topla_tam8(int8_t a, int8_t b) {
    int32_t r = (int32_t)a + (int32_t)b;
    if (r < -128) return -128;
    if (r > 127) return 127;
    return (int8_t)r;
}
static inline int8_t p_doygun_cikar_tam8(int8_t a, int8_t b) {
    int32_t r = (int32_t)a - (int32_t)b;
    if (r < -128) return -128;
    if (r > 127) return 127;
    return (int8_t)r;
}
static inline int8_t p_doygun_carp_tam8(int8_t a, int8_t b) {
    int32_t r = (int32_t)a * (int32_t)b;
    if (r < -128) return -128;
    if (r > 127) return 127;
    return (int8_t)r;
}

static inline int16_t p_doygun_topla_tam16(int16_t a, int16_t b) {
    int32_t r = (int32_t)a + (int32_t)b;
    if (r < -32768) return -32768;
    if (r > 32767) return 32767;
    return (int16_t)r;
}
static inline int16_t p_doygun_cikar_tam16(int16_t a, int16_t b) {
    int32_t r = (int32_t)a - (int32_t)b;
    if (r < -32768) return -32768;
    if (r > 32767) return 32767;
    return (int16_t)r;
}
static inline int16_t p_doygun_carp_tam16(int16_t a, int16_t b) {
    int32_t r = (int32_t)a * (int32_t)b;
    if (r < -32768) return -32768;
    if (r > 32767) return 32767;
    return (int16_t)r;
}

static inline int32_t p_doygun_topla_tam32(int32_t a, int32_t b) {
    int64_t r = (int64_t)a + (int64_t)b;
    if (r < -2147483648LL) return -2147483648LL;
    if (r > 2147483647LL) return 2147483647LL;
    return (int32_t)r;
}
static inline int32_t p_doygun_cikar_tam32(int32_t a, int32_t b) {
    int64_t r = (int64_t)a - (int64_t)b;
    if (r < -2147483648LL) return -2147483648LL;
    if (r > 2147483647LL) return 2147483647LL;
    return (int32_t)r;
}
static inline int32_t p_doygun_carp_tam32(int32_t a, int32_t b) {
    int64_t r = (int64_t)a * (int64_t)b;
    if (r < -2147483648LL) return -2147483648LL;
    if (r > 2147483647LL) return 2147483647LL;
    return (int32_t)r;
}

static inline int64_t p_doygun_topla_tam64(int64_t a, int64_t b) {
    int64_t r;
    if (__builtin_add_overflow(a, b, &r)) {
        return (a < 0) ? (-9223372036854775807LL - 1LL) : 9223372036854775807LL;
    }
    return r;
}
static inline int64_t p_doygun_cikar_tam64(int64_t a, int64_t b) {
    int64_t r;
    if (__builtin_sub_overflow(a, b, &r)) {
        return (a < 0) ? (-9223372036854775807LL - 1LL) : 9223372036854775807LL;
    }
    return r;
}
static inline int64_t p_doygun_carp_tam64(int64_t a, int64_t b) {
    int64_t r;
    if (__builtin_mul_overflow(a, b, &r)) {
        return ((a < 0) ^ (b < 0)) ? (-9223372036854775807LL - 1LL) : 9223372036854775807LL;
    }
    return r;
}

static inline uint8_t p_doygun_topla_dogal8(uint8_t a, uint8_t b) {
    int32_t r = (int32_t)a + (int32_t)b;
    return (r > 255) ? 255 : (uint8_t)r;
}
static inline uint8_t p_doygun_cikar_dogal8(uint8_t a, uint8_t b) {
    return (a < b) ? 0 : a - b;
}
static inline uint8_t p_doygun_carp_dogal8(uint8_t a, uint8_t b) {
    int32_t r = (int32_t)a * (int32_t)b;
    return (r > 255) ? 255 : (uint8_t)r;
}

static inline uint16_t p_doygun_topla_dogal16(uint16_t a, uint16_t b) {
    int32_t r = (int32_t)a + (int32_t)b;
    return (r > 65535) ? 65535 : (uint16_t)r;
}
static inline uint16_t p_doygun_cikar_dogal16(uint16_t a, uint16_t b) {
    return (a < b) ? 0 : a - b;
}
static inline uint16_t p_doygun_carp_dogal16(uint16_t a, uint16_t b) {
    int32_t r = (int32_t)a * (int32_t)b;
    return (r > 65535) ? 65535 : (uint16_t)r;
}

static inline uint32_t p_doygun_topla_dogal32(uint32_t a, uint32_t b) {
    int64_t r = (int64_t)a + (int64_t)b;
    return (r > 4294967295LL) ? 4294967295U : (uint32_t)r;
}
static inline uint32_t p_doygun_cikar_dogal32(uint32_t a, uint32_t b) {
    return (a < b) ? 0 : a - b;
}
static inline uint32_t p_doygun_carp_dogal32(uint32_t a, uint32_t b) {
    int64_t r = (int64_t)a * (int64_t)b;
    return (r > 4294967295LL) ? 4294967295U : (uint32_t)r;
}

static inline uint64_t p_doygun_topla_dogal64(uint64_t a, uint64_t b) {
    uint64_t r;
    if (__builtin_add_overflow(a, b, &r)) return UINT64_MAX;
    return r;
}
static inline uint64_t p_doygun_cikar_dogal64(uint64_t a, uint64_t b) {
    return (a < b) ? 0 : a - b;
}
static inline uint64_t p_doygun_carp_dogal64(uint64_t a, uint64_t b) {
    uint64_t r;
    if (__builtin_mul_overflow(a, b, &r)) return UINT64_MAX;
    return r;
}

/* Bit İşlemleri */
static inline int8_t p_bit_ve_tam8(int8_t a, int8_t b) { return (int8_t)(a & b); }
static inline int16_t p_bit_ve_tam16(int16_t a, int16_t b) { return (int16_t)(a & b); }
static inline int32_t p_bit_ve_tam32(int32_t a, int32_t b) { return (int32_t)(a & b); }
static inline int64_t p_bit_ve_tam64(int64_t a, int64_t b) { return (int64_t)(a & b); }
static inline uint8_t p_bit_ve_dogal8(uint8_t a, uint8_t b) { return (uint8_t)(a & b); }
static inline uint16_t p_bit_ve_dogal16(uint16_t a, uint16_t b) { return (uint16_t)(a & b); }
static inline uint32_t p_bit_ve_dogal32(uint32_t a, uint32_t b) { return (uint32_t)(a & b); }
static inline uint64_t p_bit_ve_dogal64(uint64_t a, uint64_t b) { return (uint64_t)(a & b); }

static inline int8_t p_bit_veya_tam8(int8_t a, int8_t b) { return (int8_t)(a | b); }
static inline int16_t p_bit_veya_tam16(int16_t a, int16_t b) { return (int16_t)(a | b); }
static inline int32_t p_bit_veya_tam32(int32_t a, int32_t b) { return (int32_t)(a | b); }
static inline int64_t p_bit_veya_tam64(int64_t a, int64_t b) { return (int64_t)(a | b); }
static inline uint8_t p_bit_veya_dogal8(uint8_t a, uint8_t b) { return (uint8_t)(a | b); }
static inline uint16_t p_bit_veya_dogal16(uint16_t a, uint16_t b) { return (uint16_t)(a | b); }
static inline uint32_t p_bit_veya_dogal32(uint32_t a, uint32_t b) { return (uint32_t)(a | b); }
static inline uint64_t p_bit_veya_dogal64(uint64_t a, uint64_t b) { return (uint64_t)(a | b); }

static inline int8_t p_bit_ozel_veya_tam8(int8_t a, int8_t b) { return (int8_t)(a ^ b); }
static inline int16_t p_bit_ozel_veya_tam16(int16_t a, int16_t b) { return (int16_t)(a ^ b); }
static inline int32_t p_bit_ozel_veya_tam32(int32_t a, int32_t b) { return (int32_t)(a ^ b); }
static inline int64_t p_bit_ozel_veya_tam64(int64_t a, int64_t b) { return (int64_t)(a ^ b); }
static inline uint8_t p_bit_ozel_veya_dogal8(uint8_t a, uint8_t b) { return (uint8_t)(a ^ b); }
static inline uint16_t p_bit_ozel_veya_dogal16(uint16_t a, uint16_t b) { return (uint16_t)(a ^ b); }
static inline uint32_t p_bit_ozel_veya_dogal32(uint32_t a, uint32_t b) { return (uint32_t)(a ^ b); }
static inline uint64_t p_bit_ozel_veya_dogal64(uint64_t a, uint64_t b) { return (uint64_t)(a ^ b); }

static inline int8_t p_bit_degil_tam8(int8_t a) { return (int8_t)(~a); }
static inline int16_t p_bit_degil_tam16(int16_t a) { return (int16_t)(~a); }
static inline int32_t p_bit_degil_tam32(int32_t a) { return (int32_t)(~a); }
static inline int64_t p_bit_degil_tam64(int64_t a) { return (int64_t)(~a); }
static inline uint8_t p_bit_degil_dogal8(uint8_t a) { return (uint8_t)(~(uint32_t)a); }
static inline uint16_t p_bit_degil_dogal16(uint16_t a) { return (uint16_t)(~(uint32_t)a); }
static inline uint32_t p_bit_degil_dogal32(uint32_t a) { return (uint32_t)(~a); }
static inline uint64_t p_bit_degil_dogal64(uint64_t a) { return (uint64_t)(~a); }

static inline int8_t p_sola_kaydir_tam8(int8_t a, int64_t n, int satir, int sutun) {
    if (n < 0 || n >= 8) p_tuzak_kaydirma(n, "tam8", 8, satir, sutun);
    return (int8_t)((uint8_t)((uint8_t)a << (uint32_t)n));
}
static inline int16_t p_sola_kaydir_tam16(int16_t a, int64_t n, int satir, int sutun) {
    if (n < 0 || n >= 16) p_tuzak_kaydirma(n, "tam16", 16, satir, sutun);
    return (int16_t)((uint16_t)((uint16_t)a << (uint32_t)n));
}
static inline int32_t p_sola_kaydir_tam32(int32_t a, int64_t n, int satir, int sutun) {
    if (n < 0 || n >= 32) p_tuzak_kaydirma(n, "tam32", 32, satir, sutun);
    return (int32_t)((uint32_t)((uint32_t)a << (uint32_t)n));
}
static inline int64_t p_sola_kaydir_tam64(int64_t a, int64_t n, int satir, int sutun) {
    if (n < 0 || n >= 64) p_tuzak_kaydirma(n, "tam64", 64, satir, sutun);
    return (int64_t)((uint64_t)((uint64_t)a << (uint32_t)n));
}
static inline uint8_t p_sola_kaydir_dogal8(uint8_t a, int64_t n, int satir, int sutun) {
    if (n < 0 || n >= 8) p_tuzak_kaydirma(n, "doğal8", 8, satir, sutun);
    return (uint8_t)((uint8_t)a << (uint32_t)n);
}
static inline uint16_t p_sola_kaydir_dogal16(uint16_t a, int64_t n, int satir, int sutun) {
    if (n < 0 || n >= 16) p_tuzak_kaydirma(n, "doğal16", 16, satir, sutun);
    return (uint16_t)((uint16_t)a << (uint32_t)n);
}
static inline uint32_t p_sola_kaydir_dogal32(uint32_t a, int64_t n, int satir, int sutun) {
    if (n < 0 || n >= 32) p_tuzak_kaydirma(n, "doğal32", 32, satir, sutun);
    return (uint32_t)((uint32_t)a << (uint32_t)n);
}
static inline uint64_t p_sola_kaydir_dogal64(uint64_t a, int64_t n, int satir, int sutun) {
    if (n < 0 || n >= 64) p_tuzak_kaydirma(n, "doğal64", 64, satir, sutun);
    return (uint64_t)((uint64_t)a << (uint32_t)n);
}

static inline int8_t p_saga_kaydir_tam8(int8_t a, int64_t n, int satir, int sutun) {
    if (n < 0 || n >= 8) p_tuzak_kaydirma(n, "tam8", 8, satir, sutun);
    if (a >= 0) return (int8_t)(a >> (uint32_t)n);
    return (int8_t)(~(int8_t)(((uint8_t)(~a)) >> (uint32_t)n));
}
static inline int16_t p_saga_kaydir_tam16(int16_t a, int64_t n, int satir, int sutun) {
    if (n < 0 || n >= 16) p_tuzak_kaydirma(n, "tam16", 16, satir, sutun);
    if (a >= 0) return (int16_t)(a >> (uint32_t)n);
    return (int16_t)(~(int16_t)(((uint16_t)(~a)) >> (uint32_t)n));
}
static inline int32_t p_saga_kaydir_tam32(int32_t a, int64_t n, int satir, int sutun) {
    if (n < 0 || n >= 32) p_tuzak_kaydirma(n, "tam32", 32, satir, sutun);
    if (a >= 0) return (int32_t)(a >> (uint32_t)n);
    return (int32_t)(~(int32_t)(((uint32_t)(~a)) >> (uint32_t)n));
}
static inline int64_t p_saga_kaydir_tam64(int64_t a, int64_t n, int satir, int sutun) {
    if (n < 0 || n >= 64) p_tuzak_kaydirma(n, "tam64", 64, satir, sutun);
    if (a >= 0) return (int64_t)(a >> (uint32_t)n);
    return (int64_t)(~(int64_t)(((uint64_t)(~a)) >> (uint32_t)n));
}
static inline uint8_t p_saga_kaydir_dogal8(uint8_t a, int64_t n, int satir, int sutun) {
    if (n < 0 || n >= 8) p_tuzak_kaydirma(n, "doğal8", 8, satir, sutun);
    return (uint8_t)(a >> (uint32_t)n);
}
static inline uint16_t p_saga_kaydir_dogal16(uint16_t a, int64_t n, int satir, int sutun) {
    if (n < 0 || n >= 16) p_tuzak_kaydirma(n, "doğal16", 16, satir, sutun);
    return (uint16_t)(a >> (uint32_t)n);
}
static inline uint32_t p_saga_kaydir_dogal32(uint32_t a, int64_t n, int satir, int sutun) {
    if (n < 0 || n >= 32) p_tuzak_kaydirma(n, "doğal32", 32, satir, sutun);
    return (uint32_t)(a >> (uint32_t)n);
}
static inline uint64_t p_saga_kaydir_dogal64(uint64_t a, int64_t n, int satir, int sutun) {
    if (n < 0 || n >= 64) p_tuzak_kaydirma(n, "doğal64", 64, satir, sutun);
    return (uint64_t)(a >> (uint32_t)n);
}

/* Mutlak Değer */
static inline int8_t p_mutlak_tam8(int8_t a, int satir, int sutun) {
    if (a == -128) p_tuzak_mutlak_tasma_i128(a, 128, "tam8", "-128", "127", satir, sutun);
    return (a < 0) ? (int8_t)(-a) : a;
}
static inline int16_t p_mutlak_tam16(int16_t a, int satir, int sutun) {
    if (a == -32768) p_tuzak_mutlak_tasma_i128(a, 32768, "tam16", "-32768", "32767", satir, sutun);
    return (a < 0) ? (int16_t)(-a) : a;
}
static inline int32_t p_mutlak_tam32(int32_t a, int satir, int sutun) {
    if (a == (-2147483647 - 1)) p_tuzak_mutlak_tasma_i128(a, 2147483648LL, "tam32", "-2147483648", "2147483647", satir, sutun);
    return (a < 0) ? -a : a;
}
static inline int64_t p_mutlak_tam64(int64_t a, int satir, int sutun) {
    if (a == (-9223372036854775807LL - 1LL)) {
        __int128 r = -(__int128)a;
        p_tuzak_mutlak_tasma_i128(a, r, "tam64", "-9223372036854775808", "9223372036854775807", satir, sutun);
    }
    return (a < 0) ? -a : a;
}
static inline uint8_t p_mutlak_dogal8(uint8_t a, int satir, int sutun) { (void)satir; (void)sutun; return a; }
static inline uint16_t p_mutlak_dogal16(uint16_t a, int satir, int sutun) { (void)satir; (void)sutun; return a; }
static inline uint32_t p_mutlak_dogal32(uint32_t a, int satir, int sutun) { (void)satir; (void)sutun; return a; }
static inline uint64_t p_mutlak_dogal64(uint64_t a, int satir, int sutun) { (void)satir; (void)sutun; return a; }
static inline float p_mutlak_gercek32(float a, int satir, int sutun) { (void)satir; (void)sutun; return fabsf(a); }
static inline double p_mutlak_gercek64(double a, int satir, int sutun) { (void)satir; (void)sutun; return fabs(a); }

/* Karekök ve Yakın Mı */
static inline double p_karekok(double x, int satir, int sutun) {
    if (x < 0.0) p_tuzak_karekok_negatif(satir, sutun);
    return sqrt(x);
}
static inline bool p_yakin_mi(double a, double b, double tol) {
    return fabs(a - b) <= tol;
}

#define P_DEF_EN_BUYUK_KUCUK(type, tag) \
static inline type p_en_buyuk_##tag(type a, type b) { return a >= b ? a : b; } \
static inline type p_en_kucuk_##tag(type a, type b) { return a <= b ? a : b; }

P_DEF_EN_BUYUK_KUCUK(int8_t, tam8)
P_DEF_EN_BUYUK_KUCUK(int16_t, tam16)
P_DEF_EN_BUYUK_KUCUK(int32_t, tam32)
P_DEF_EN_BUYUK_KUCUK(int64_t, tam64)
P_DEF_EN_BUYUK_KUCUK(uint8_t, dogal8)
P_DEF_EN_BUYUK_KUCUK(uint16_t, dogal16)
P_DEF_EN_BUYUK_KUCUK(uint32_t, dogal32)
P_DEF_EN_BUYUK_KUCUK(uint64_t, dogal64)
P_DEF_EN_BUYUK_KUCUK(uint64_t, boyut)
P_DEF_EN_BUYUK_KUCUK(float, gercek32)
P_DEF_EN_BUYUK_KUCUK(double, gercek64)

/* belki T Yapıları ve Yardımcıları */
typedef struct { bool var_mi; int8_t deger; } p_belki_tam8;
typedef struct { bool var_mi; int16_t deger; } p_belki_tam16;
typedef struct { bool var_mi; int32_t deger; } p_belki_tam32;
typedef struct { bool var_mi; int64_t deger; } p_belki_tam64;
typedef struct { bool var_mi; uint8_t deger; } p_belki_dogal8;
typedef struct { bool var_mi; uint16_t deger; } p_belki_dogal16;
typedef struct { bool var_mi; uint32_t deger; } p_belki_dogal32;
typedef struct { bool var_mi; uint64_t deger; } p_belki_dogal64;
typedef struct { bool var_mi; uint64_t deger; } p_belki_boyut;
typedef struct { bool var_mi; float deger; } p_belki_gercek32;
typedef struct { bool var_mi; double deger; } p_belki_gercek64;
typedef struct { bool var_mi; bool deger; } p_belki_mantik;
typedef struct { bool var_mi; uint32_t deger; } p_belki_karakter;
typedef struct { bool var_mi; const char* deger; } p_belki_metin;

#define P_DEF_BOSSA(type, tag) \
static inline type p_bossa_##tag(p_belki_##tag b, type varsayilan) { \
    return b.var_mi ? b.deger : varsayilan; \
}

P_DEF_BOSSA(int8_t, tam8)
P_DEF_BOSSA(int16_t, tam16)
P_DEF_BOSSA(int32_t, tam32)
P_DEF_BOSSA(int64_t, tam64)
P_DEF_BOSSA(uint8_t, dogal8)
P_DEF_BOSSA(uint16_t, dogal16)
P_DEF_BOSSA(uint32_t, dogal32)
P_DEF_BOSSA(uint64_t, dogal64)
P_DEF_BOSSA(float, gercek32)
P_DEF_BOSSA(double, gercek64)
P_DEF_BOSSA(bool, mantik)
P_DEF_BOSSA(uint32_t, karakter)
P_DEF_BOSSA(const char*, metin)

/* Açık Dönüşüm Yardımcıları (Trunc + Aralık Denetimi) */
#define P_DEF_DONUSTUR_INT_FROM_FLOAT(type, name, min_val, max_val, type_str, alt_str, ust_str) \
static inline type p_donustur_##name##_float(double d, int satir, int sutun) { \
    if (isnan(d) || isinf(d)) p_tuzak_blok("Taşma Hatası", "Belirsiz veya sonsuz gerçek sayı '" type_str "' türüne dönüştürülemez.", satir, sutun, "Geçerli bir gerçek sayı kullan."); \
    double t = trunc(d); \
    if (t < (double)(min_val) || t > (double)(max_val)) p_tuzak_donusum_tasma_double(t, type_str, alt_str, ust_str, satir, sutun); \
    return (type)t; \
}

#define P_DEF_DONUSTUR_INT_FROM_INT(type, name, min_val, max_val, type_str, alt_str, ust_str) \
static inline type p_donustur_##name##_int(int64_t v, int satir, int sutun) { \
    if (v < (int64_t)(min_val) || v > (int64_t)(max_val)) p_tuzak_donusum_tasma_i128((__int128)v, type_str, alt_str, ust_str, satir, sutun); \
    return (type)v; \
} \
static inline type p_donustur_##name##_uint(uint64_t v, int satir, int sutun) { \
    if (v > (uint64_t)(max_val)) p_tuzak_donusum_tasma_u128((unsigned __int128)v, type_str, alt_str, ust_str, satir, sutun); \
    return (type)v; \
}

P_DEF_DONUSTUR_INT_FROM_FLOAT(int8_t, tam8, -128, 127, "tam8", "-128", "127")
P_DEF_DONUSTUR_INT_FROM_INT(int8_t, tam8, -128, 127, "tam8", "-128", "127")

P_DEF_DONUSTUR_INT_FROM_FLOAT(int16_t, tam16, -32768, 32767, "tam16", "-32768", "32767")
P_DEF_DONUSTUR_INT_FROM_INT(int16_t, tam16, -32768, 32767, "tam16", "-32768", "32767")

P_DEF_DONUSTUR_INT_FROM_FLOAT(int32_t, tam32, -2147483648LL, 2147483647LL, "tam32", "-2147483648", "2147483647")
P_DEF_DONUSTUR_INT_FROM_INT(int32_t, tam32, -2147483648LL, 2147483647LL, "tam32", "-2147483648", "2147483647")

static inline int64_t p_donustur_tam64_float(double d, int satir, int sutun) {
    if (isnan(d) || isinf(d)) p_tuzak_blok("Taşma Hatası", "Belirsiz veya sonsuz gerçek sayı 'tam64' türüne dönüştürülemez.", satir, sutun, "Geçerli bir gerçek sayı kullan.");
    double t = trunc(d);
    if (t < -9223372036854775808.0 || t >= 9223372036854775808.0) {
        p_tuzak_donusum_tasma_double(t, "tam64", "-9223372036854775808", "9223372036854775807", satir, sutun);
    }
    return (int64_t)t;
}
static inline int64_t p_donustur_tam64_int(int64_t v, int satir, int sutun) { (void)satir; (void)sutun; return v; }
static inline int64_t p_donustur_tam64_uint(uint64_t v, int satir, int sutun) {
    if (v > (uint64_t)9223372036854775807ULL) p_tuzak_donusum_tasma_u128((unsigned __int128)v, "tam64", "-9223372036854775808", "9223372036854775807", satir, sutun);
    return (int64_t)v;
}

P_DEF_DONUSTUR_INT_FROM_FLOAT(uint8_t, dogal8, 0, 255, "doğal8", "0", "255")
P_DEF_DONUSTUR_INT_FROM_INT(uint8_t, dogal8, 0, 255, "doğal8", "0", "255")

P_DEF_DONUSTUR_INT_FROM_FLOAT(uint16_t, dogal16, 0, 65535, "doğal16", "0", "65535")
P_DEF_DONUSTUR_INT_FROM_INT(uint16_t, dogal16, 0, 65535, "doğal16", "0", "65535")

P_DEF_DONUSTUR_INT_FROM_FLOAT(uint32_t, dogal32, 0, 4294967295ULL, "doğal32", "0", "4294967295")
P_DEF_DONUSTUR_INT_FROM_INT(uint32_t, dogal32, 0, 4294967295ULL, "doğal32", "0", "4294967295")

static inline uint64_t p_donustur_dogal64_float(double d, int satir, int sutun) {
    if (isnan(d) || isinf(d)) p_tuzak_blok("Taşma Hatası", "Belirsiz veya sonsuz gerçek sayı 'doğal64' türüne dönüştürülemez.", satir, sutun, "Geçerli bir gerçek sayı kullan.");
    double t = trunc(d);
    if (t < 0.0 || t >= 18446744073709551616.0) {
        p_tuzak_donusum_tasma_double(t, "doğal64", "0", "18446744073709551615", satir, sutun);
    }
    return (uint64_t)t;
}
static inline uint64_t p_donustur_dogal64_int(int64_t v, int satir, int sutun) {
    if (v < 0) p_tuzak_donusum_tasma_i128((__int128)v, "doğal64", "0", "18446744073709551615", satir, sutun);
    return (uint64_t)v;
}
static inline uint64_t p_donustur_dogal64_uint(uint64_t v, int satir, int sutun) { (void)satir; (void)sutun; return v; }

static inline uint64_t p_donustur_boyut_float(double d, int satir, int sutun) {
    if (isnan(d) || isinf(d)) p_tuzak_blok("Taşma Hatası", "Belirsiz veya sonsuz gerçek sayı 'boyut' türüne dönüştürülemez.", satir, sutun, "Geçerli bir gerçek sayı kullan.");
    double t = trunc(d);
    if (t < 0.0 || t >= 18446744073709551616.0) {
        p_tuzak_donusum_tasma_double(t, "boyut", "0", "18446744073709551615", satir, sutun);
    }
    return (uint64_t)t;
}
static inline uint64_t p_donustur_boyut_int(int64_t v, int satir, int sutun) {
    if (v < 0) p_tuzak_donusum_tasma_i128((__int128)v, "boyut", "0", "18446744073709551615", satir, sutun);
    return (uint64_t)v;
}
static inline uint64_t p_donustur_boyut_uint(uint64_t v, int satir, int sutun) { (void)satir; (void)sutun; return v; }

static inline uint32_t p_donustur_karakter(uint64_t cp, int satir, int sutun) {
    if (cp > 0x10FFFF || (cp >= 0xD800 && cp <= 0xDFFF)) {
        p_tuzak_gecersiz_karakter(cp, satir, sutun);
    }
    return (uint32_t)cp;
}

static inline float p_donustur_gercek32(float f) { return f; }
static inline double p_donustur_gercek64(double d) { return d; }

/* Gerçek Sayı Biçimlendirme (Python repr / en kısa geri dönüşlü kuralları) */
static void p_format_g64(double fx, char *out) {
    if (isnan(fx)) { strcpy(out, "belirsiz"); return; }
    if (isinf(fx)) { strcpy(out, fx < 0 ? "-sonsuz" : "sonsuz"); return; }
    if (fx == 0.0) {
        if (signbit(fx)) strcpy(out, "-0");
        else strcpy(out, "0");
        return;
    }

    bool neg = signbit(fx);
    double afx = fabs(fx);

    char cand[64];
    int best_p = 16;
    for (int p = 0; p <= 16; p++) {
        snprintf(cand, sizeof(cand), "%.*e", p, afx);
        double parsed = strtod(cand, NULL);
        if (parsed == afx) {
            best_p = p;
            break;
        }
    }
    snprintf(cand, sizeof(cand), "%.*e", best_p, afx);

    char digits[64];
    int dcount = 0;
    char *e_ptr = strchr(cand, 'e');
    for (char *c = cand; c < e_ptr; c++) {
        if (*c >= '0' && *c <= '9') {
            digits[dcount++] = *c;
        }
    }
    digits[dcount] = '\0';
    int exp_val = atoi(e_ptr + 1);

    char *w = out;
    if (neg) *w++ = '-';

    if (exp_val >= -4 && exp_val < 16) {
        if (exp_val >= 0) {
            int int_digits = exp_val + 1;
            if (dcount <= int_digits) {
                memcpy(w, digits, dcount);
                w += dcount;
                for (int i = 0; i < int_digits - dcount; i++) *w++ = '0';
                *w = '\0';
            } else {
                memcpy(w, digits, int_digits);
                w += int_digits;
                *w++ = '.';
                int frac_digits = dcount - int_digits;
                memcpy(w, digits + int_digits, frac_digits);
                w += frac_digits;
                *w = '\0';
            }
        } else {
            *w++ = '0';
            *w++ = '.';
            int leading_zeros = -exp_val - 1;
            for (int i = 0; i < leading_zeros; i++) *w++ = '0';
            memcpy(w, digits, dcount);
            w += dcount;
            *w = '\0';
        }
    } else {
        *w++ = digits[0];
        if (dcount > 1) {
            *w++ = '.';
            memcpy(w, digits + 1, dcount - 1);
            w += dcount - 1;
        }
        *w++ = 'e';
        if (exp_val >= 0) {
            *w++ = '+';
            if (exp_val < 10) *w++ = '0';
            sprintf(w, "%d", exp_val);
        } else {
            *w++ = '-';
            int aexp = -exp_val;
            if (aexp < 10) *w++ = '0';
            sprintf(w, "%d", aexp);
        }
    }
}

static void p_format_g32(float fx, char *out) {
    if (isnan(fx)) { strcpy(out, "belirsiz"); return; }
    if (isinf(fx)) { strcpy(out, fx < 0 ? "-sonsuz" : "sonsuz"); return; }
    if (fx == 0.0f) {
        if (signbit(fx)) strcpy(out, "-0");
        else strcpy(out, "0");
        return;
    }
    char cand[64];
    bool found = false;
    for (int p = 1; p <= 9; p++) {
        snprintf(cand, sizeof(cand), "%.*g", p, (double)fx);
        float parsed = strtof(cand, NULL);
        if (parsed == fx) {
            strcpy(out, cand);
            found = true;
            break;
        }
    }
    if (!found) {
        snprintf(out, 64, "%.9g", (double)fx);
    }
    if (!strchr(out, 'e') && strchr(out, '.')) {
        char *end = out + strlen(out) - 1;
        while (*end == '0') { *end = '\0'; end--; }
        if (*end == '.') { *end = '\0'; }
    }
}

/* UTF-8 Karakter ve Değer Yazdırma Yardımcıları */
static inline void p_yazdir_karakter(uint32_t cp) {
    if (cp <= 0x7F) {
        putchar((char)cp);
    } else if (cp <= 0x7FF) {
        putchar((char)(0xC0 | ((cp >> 6) & 0x1F)));
        putchar((char)(0x80 | (cp & 0x3F)));
    } else if (cp <= 0xFFFF) {
        putchar((char)(0xE0 | ((cp >> 12) & 0x0F)));
        putchar((char)(0x80 | ((cp >> 6) & 0x3F)));
        putchar((char)(0x80 | (cp & 0x3F)));
    } else if (cp <= 0x10FFFF) {
        putchar((char)(0xF0 | ((cp >> 18) & 0x07)));
        putchar((char)(0x80 | ((cp >> 12) & 0x3F)));
        putchar((char)(0x80 | ((cp >> 6) & 0x3F)));
        putchar((char)(0x80 | (cp & 0x3F)));
    }
}

static inline void p_yazdir_tam8(int8_t v) { printf("%d", (int)v); }
static inline void p_yazdir_dogal8(uint8_t v) { printf("%u", (unsigned)v); }
static inline void p_yazdir_tam16(int16_t v) { printf("%d", (int)v); }
static inline void p_yazdir_dogal16(uint16_t v) { printf("%u", (unsigned)v); }
static inline void p_yazdir_tam32(int32_t v) { printf("%d", v); }
static inline void p_yazdir_dogal32(uint32_t v) { printf("%u", v); }
static inline void p_yazdir_tam64(int64_t v) { printf("%" PRId64, v); }
static inline void p_yazdir_dogal64(uint64_t v) { printf("%" PRIu64, v); }
static inline void p_yazdir_boyut(uint64_t v) { printf("%" PRIu64, v); }
static inline void p_yazdir_mantik(bool b) { fputs(b ? "doğru" : "yanlış", stdout); }
static inline void p_yazdir_metin(const char *s) { fputs(s, stdout); }
static inline void p_yazdir_gercek64(double d) {
    char buf[128];
    p_format_g64(d, buf);
    fputs(buf, stdout);
}
static inline void p_yazdir_gercek32(float f) {
    char buf[64];
    p_format_g32(f, buf);
    fputs(buf, stdout);
}

#define P_DEF_YAZDIR_BELKI(type, tag) \
static inline void p_yazdir_belki_##tag(p_belki_##tag b) { \
    if (!b.var_mi) { \
        fputs("boş", stdout); \
    } else { \
        p_yazdir_##tag(b.deger); \
    } \
}

P_DEF_YAZDIR_BELKI(int8_t, tam8)
P_DEF_YAZDIR_BELKI(int16_t, tam16)
P_DEF_YAZDIR_BELKI(int32_t, tam32)
P_DEF_YAZDIR_BELKI(int64_t, tam64)
P_DEF_YAZDIR_BELKI(uint8_t, dogal8)
P_DEF_YAZDIR_BELKI(uint16_t, dogal16)
P_DEF_YAZDIR_BELKI(uint32_t, dogal32)
P_DEF_YAZDIR_BELKI(uint64_t, dogal64)
P_DEF_YAZDIR_BELKI(uint64_t, boyut)
P_DEF_YAZDIR_BELKI(float, gercek32)
P_DEF_YAZDIR_BELKI(double, gercek64)
P_DEF_YAZDIR_BELKI(bool, mantik)
P_DEF_YAZDIR_BELKI(uint32_t, karakter)
P_DEF_YAZDIR_BELKI(const char*, metin)

/* Değeri Metne Çevirme Yardımcıları (Arena ile kalıcı / sızıntısız) */
static inline const char* p_metin_gercek64(double d) {
    char b[128];
    p_format_g64(d, b);
    size_t len = strlen(b);
    char *res = (char*)p_arena_alloc(len + 1);
    memcpy(res, b, len + 1);
    return res;
}
static inline const char* p_metin_gercek32(float f) {
    char b[64];
    p_format_g32(f, b);
    size_t len = strlen(b);
    char *res = (char*)p_arena_alloc(len + 1);
    memcpy(res, b, len + 1);
    return res;
}
static inline const char* p_metin_tam64(int64_t v) {
    char b[64];
    snprintf(b, sizeof(b), "%" PRId64, v);
    size_t len = strlen(b);
    char *res = (char*)p_arena_alloc(len + 1);
    memcpy(res, b, len + 1);
    return res;
}
static inline const char* p_metin_tam32(int32_t v) { return p_metin_tam64((int64_t)v); }
static inline const char* p_metin_tam16(int16_t v) { return p_metin_tam64((int64_t)v); }
static inline const char* p_metin_tam8(int8_t v) { return p_metin_tam64((int64_t)v); }
static inline const char* p_metin_dogal64(uint64_t v) {
    char b[64];
    snprintf(b, sizeof(b), "%" PRIu64, v);
    size_t len = strlen(b);
    char *res = (char*)p_arena_alloc(len + 1);
    memcpy(res, b, len + 1);
    return res;
}
static inline const char* p_metin_dogal32(uint32_t v) { return p_metin_dogal64((uint64_t)v); }
static inline const char* p_metin_dogal16(uint16_t v) { return p_metin_dogal64((uint64_t)v); }
static inline const char* p_metin_dogal8(uint8_t v) { return p_metin_dogal64((uint64_t)v); }
static inline const char* p_metin_boyut(uint64_t v) { return p_metin_dogal64(v); }
static inline const char* p_metin_mantik(bool b) { return b ? "doğru" : "yanlış"; }

static inline const char* p_metin_karakter(uint32_t cp) {
    char *r = (char*)p_arena_alloc(5);
    if (cp <= 0x7F) {
        r[0] = (char)cp; r[1] = '\0';
    } else if (cp <= 0x7FF) {
        r[0] = (char)(0xC0 | ((cp >> 6) & 0x1F));
        r[1] = (char)(0x80 | (cp & 0x3F));
        r[2] = '\0';
    } else if (cp <= 0xFFFF) {
        r[0] = (char)(0xE0 | ((cp >> 12) & 0x0F));
        r[1] = (char)(0x80 | ((cp >> 6) & 0x3F));
        r[2] = (char)(0x80 | (cp & 0x3F));
        r[3] = '\0';
    } else {
        r[0] = (char)(0xF0 | ((cp >> 18) & 0x07));
        r[1] = (char)(0x80 | ((cp >> 12) & 0x3F));
        r[2] = (char)(0x80 | ((cp >> 6) & 0x3F));
        r[3] = (char)(0x80 | (cp & 0x3F));
        r[4] = '\0';
    }
    return r;
}

#define P_DEF_METIN_BELKI(type, tag) \
static inline const char* p_metin_belki_##tag(p_belki_##tag b) { \
    if (!b.var_mi) { \
        return "boş"; \
    } else { \
        return p_metin_##tag(b.deger); \
    } \
}

P_DEF_METIN_BELKI(int8_t, tam8)
P_DEF_METIN_BELKI(int16_t, tam16)
P_DEF_METIN_BELKI(int32_t, tam32)
P_DEF_METIN_BELKI(int64_t, tam64)
P_DEF_METIN_BELKI(uint8_t, dogal8)
P_DEF_METIN_BELKI(uint16_t, dogal16)
P_DEF_METIN_BELKI(uint32_t, dogal32)
P_DEF_METIN_BELKI(uint64_t, dogal64)
P_DEF_METIN_BELKI(uint64_t, boyut)
P_DEF_METIN_BELKI(float, gercek32)
P_DEF_METIN_BELKI(double, gercek64)
P_DEF_METIN_BELKI(bool, mantik)
P_DEF_METIN_BELKI(uint32_t, karakter)
static inline const char* p_metin_belki_metin(p_belki_metin b) {
    if (!b.var_mi) return "boş";
    return b.deger;
}

/* Metin İşlemleri */
static inline const char* p_metin_birlestir(const char *s1, const char *s2) {
    size_t l1 = strlen(s1);
    size_t l2 = strlen(s2);
    char *res = (char*)p_arena_alloc(l1 + l2 + 1);
    memcpy(res, s1, l1);
    memcpy(res + l1, s2, l2);
    res[l1 + l2] = '\0';
    return res;
}

static inline int64_t p_karakter_sayisi(const char *s) {
    int64_t count = 0;
    const unsigned char *p = (const unsigned char*)s;
    while (*p) {
        if ((*p & 0xC0) != 0x80) {
            count++;
        }
        p++;
    }
    return count;
}

static inline const char* p_girdi(const char *istem) {
    if (istem && istem[0]) {
        fputs(istem, stdout);
        fflush(stdout);
    }
    size_t cap = 256;
    size_t len = 0;
    char *buf = (char*)p_arena_alloc(cap);
    int c;
    while ((c = getchar()) != EOF && c != '\n') {
        if (len + 2 >= cap) {
            size_t new_cap = cap * 2;
            char *new_buf = (char*)p_arena_alloc(new_cap);
            memcpy(new_buf, buf, len);
            buf = new_buf;
            cap = new_cap;
        }
        buf[len++] = (char)c;
    }
    if (len > 0 && buf[len - 1] == '\r') {
        len--;
    }
    buf[len] = '\0';
    return buf;
}

/* Metinden Sayıya Ayrıştırma (Yeni Katı Dilbilgisi) */
static inline bool p_metin_ayristir_tam(const char *s, __int128 *out_val, bool *out_overflow) {
    const char *p = s;
    while (*p == ' ' || *p == '\t') p++;
    int isaret = 1;
    if (*p == '+') {
        p++;
    } else if (*p == '-') {
        isaret = -1;
        p++;
    }
    if (!(*p >= '0' && *p <= '9')) return false;

    unsigned __int128 uval = 0;
    bool overflow = false;
    while (*p >= '0' && *p <= '9') {
        int d = *p - '0';
        unsigned __int128 next = uval * 10 + d;
        if (next < uval) overflow = true;
        uval = next;
        p++;
    }
    while (*p == ' ' || *p == '\t') p++;
    if (*p != '\0') return false;

    *out_overflow = overflow;
    if (isaret == -1) {
        *out_val = -(__int128)uval;
    } else {
        *out_val = (__int128)uval;
    }
    return true;
}

static inline bool p_metin_ayristir_gercek(const char *s, double *out_val) {
    const char *p = s;
    while (*p == ' ' || *p == '\t') p++;
    if (*p == '+' || *p == '-') {
        p++;
    }
    int t_bas = 0;
    while (*p >= '0' && *p <= '9') {
        t_bas++;
        p++;
    }
    int k_bas = 0;
    if (*p == '.' || *p == ',') {
        p++;
        while (*p >= '0' && *p <= '9') {
            k_bas++;
            p++;
        }
    }
    if (t_bas == 0 && k_bas == 0) return false;
    while (*p == ' ' || *p == '\t') p++;
    if (*p != '\0') return false;

    size_t len = strlen(s);
    char buf[128];
    if (len >= sizeof(buf)) {
        char *dyn = (char*)malloc(len + 1);
        for (size_t i = 0; i < len; i++) dyn[i] = (s[i] == ',') ? '.' : s[i];
        dyn[len] = '\0';
        *out_val = strtod(dyn, NULL);
        free(dyn);
    } else {
        for (size_t i = 0; i < len; i++) buf[i] = (s[i] == ',') ? '.' : s[i];
        buf[len] = '\0';
        *out_val = strtod(buf, NULL);
    }
    return true;
}

#define P_DEF_DONUSTUR_INT_FROM_METIN(type, name, min_val, max_val, type_str, alt_str, ust_str) \
static inline type p_donustur_##name##_metin(const char *s, int satir, int sutun) { \
    __int128 val; \
    bool overflow; \
    if (!p_metin_ayristir_tam(s, &val, &overflow)) { \
        p_tuzak_metin_donusum_gecersiz(s, type_str, satir, sutun); \
    } \
    if (overflow || val < (__int128)(min_val) || val > (__int128)(max_val)) { \
        p_tuzak_donusum_tasma_i128(val, type_str, alt_str, ust_str, satir, sutun); \
    } \
    return (type)val; \
}

#define P_DEF_DONUSTUR_UINT_FROM_METIN(type, name, max_val, type_str, alt_str, ust_str) \
static inline type p_donustur_##name##_metin(const char *s, int satir, int sutun) { \
    __int128 val; \
    bool overflow; \
    if (!p_metin_ayristir_tam(s, &val, &overflow)) { \
        p_tuzak_metin_donusum_gecersiz(s, type_str, satir, sutun); \
    } \
    if (overflow || val < 0 || (unsigned __int128)val > (unsigned __int128)(max_val)) { \
        p_tuzak_donusum_tasma_i128(val, type_str, alt_str, ust_str, satir, sutun); \
    } \
    return (type)val; \
}

P_DEF_DONUSTUR_INT_FROM_METIN(int8_t, tam8, -128, 127, "tam8", "-128", "127")
P_DEF_DONUSTUR_INT_FROM_METIN(int16_t, tam16, -32768, 32767, "tam16", "-32768", "32767")
P_DEF_DONUSTUR_INT_FROM_METIN(int32_t, tam32, -2147483648LL, 2147483647LL, "tam32", "-2147483648", "2147483647")
P_DEF_DONUSTUR_INT_FROM_METIN(int64_t, tam64, -9223372036854775807LL - 1LL, 9223372036854775807LL, "tam64", "-9223372036854775808", "9223372036854775807")

P_DEF_DONUSTUR_UINT_FROM_METIN(uint8_t, dogal8, 255, "doğal8", "0", "255")
P_DEF_DONUSTUR_UINT_FROM_METIN(uint16_t, dogal16, 65535, "doğal16", "0", "65535")
P_DEF_DONUSTUR_UINT_FROM_METIN(uint32_t, dogal32, 4294967295ULL, "doğal32", "0", "4294967295")
P_DEF_DONUSTUR_UINT_FROM_METIN(uint64_t, dogal64, 18446744073709551615ULL, "doğal64", "0", "18446744073709551615")

static inline double p_donustur_gercek64_metin(const char *s, int satir, int sutun) { \
    double val; \
    if (!p_metin_ayristir_gercek(s, &val)) { \
        p_tuzak_metin_donusum_gecersiz(s, "gerçek64", satir, sutun); \
    } \
    return val; \
}

static inline float p_donustur_gercek32_metin(const char *s, int satir, int sutun) { \
    double val; \
    if (!p_metin_ayristir_gercek(s, &val)) { \
        p_tuzak_metin_donusum_gecersiz(s, "gerçek32", satir, sutun); \
    } \
    return (float)val; \
}

static inline uint32_t p_donustur_karakter_metin(const char *s, int satir, int sutun) {
    const unsigned char *p = (const unsigned char*)s;
    if (*p == '\0') {
        p_tuzak_tek_karakter_degil(s, satir, sutun);
    }
    uint32_t cp = 0;
    int len = 0;
    if (*p <= 0x7F) {
        cp = *p; len = 1;
    } else if ((*p & 0xE0) == 0xC0) {
        cp = *p & 0x1F; len = 2;
    } else if ((*p & 0xF0) == 0xE0) {
        cp = *p & 0x0F; len = 3;
    } else if ((*p & 0xF8) == 0xF0) {
        cp = *p & 0x07; len = 4;
    } else {
        p_tuzak_tek_karakter_degil(s, satir, sutun);
    }
    for (int i = 1; i < len; i++) {
        if ((p[i] & 0xC0) != 0x80) p_tuzak_tek_karakter_degil(s, satir, sutun);
        cp = (cp << 6) | (p[i] & 0x3F);
    }
    if (p[len] != '\0') {
        p_tuzak_tek_karakter_degil(s, satir, sutun);
    }
    return cp;
}


/* Dinamik Metin Formatlama Tamponu (Arena ile sızıntısız) */
typedef struct {
    char *data;
    size_t len;
    size_t cap;
} p_buf;

static inline void p_buf_init(p_buf *b) {
    b->cap = 128;
    b->len = 0;
    b->data = (char*)p_arena_alloc(b->cap);
    b->data[0] = '\0';
}

static inline void p_buf_putc(p_buf *b, char c) {
    if (b->len + 2 >= b->cap) {
        size_t new_cap = (b->cap + 128) * 2;
        char *new_data = (char*)p_arena_alloc(new_cap);
        memcpy(new_data, b->data, b->len);
        b->data = new_data;
        b->cap = new_cap;
    }
    b->data[b->len++] = c;
    b->data[b->len] = '\0';
}

static inline void p_buf_puts(p_buf *b, const char *s) {
    size_t slen = strlen(s);
    if (b->len + slen + 1 >= b->cap) {
        size_t new_cap = (b->cap + slen + 128) * 2;
        char *new_data = (char*)p_arena_alloc(new_cap);
        memcpy(new_data, b->data, b->len);
        b->data = new_data;
        b->cap = new_cap;
    }
    memcpy(b->data + b->len, s, slen);
    b->len += slen;
    b->data[b->len] = '\0';
}

/* İndeks ve Dilim Tuzakları (calisma.py ile birebir) */
static P_NORETURN void p_tuzak_indeks_sinir(int64_t idx, int64_t len, int satir, int sutun) {
    char msg[128];
    char ipucu[256];
    snprintf(msg, sizeof(msg), "İndeks sınırların dışında: %lld", (long long)idx);
    if (len == 0) {
        snprintf(ipucu, sizeof(ipucu), "Dizi boş, hiç eleman yok.");
    } else {
        snprintf(ipucu, sizeof(ipucu), "Uzunluk %lld; geçerli indeksler 0 ile %lld arası (sondan: -1 ile -%lld).", (long long)len, (long long)(len - 1), (long long)len);
    }
    p_tuzak_blok("Çalışma Zamanı Hatası", msg, satir, sutun, ipucu);
}

static inline P_NORETURN void p_tuzak_uzaklik(int64_t off, int64_t len, int satir, int sutun) {
    char msg[160];
    snprintf(msg, sizeof(msg), "Dizi uzaklığı sınır dışında: uzaklık %lld, dizi uzunluğu %lld.", (long long)off, (long long)len);
    p_tuzak_blok("İndeks Hatası", msg, satir, sutun, "Uzaklık 0 ile uzunluk - 1 arasında olmalıdır.");
}

static P_NORETURN void p_tuzak_liste_boyutu_asildi(int64_t idx, int64_t len, int satir, int sutun) {
    char msg[128];
    char ipucu[256];
    snprintf(msg, sizeof(msg), "Liste boyutu aşıldı: indeks %lld", (long long)idx);
    if (len == 0) {
        snprintf(ipucu, sizeof(ipucu), "Dizi boş, hiç eleman yok.");
    } else {
        snprintf(ipucu, sizeof(ipucu), "Uzunluk %lld; geçerli indeksler 0 ile %lld arası (sondan: -1 ile -%lld).", (long long)len, (long long)(len - 1), (long long)len);
    }
    p_tuzak_blok("Çalışma Zamanı Hatası", msg, satir, sutun, ipucu);
}

static inline void p_dilim_hesapla(int64_t uzunluk, bool has_bas, int64_t bas, bool has_bit, int64_t bit, int64_t *out_start, int64_t *out_len, int satir, int sutun) {
    (void)satir; (void)sutun;
    /* Python dilimi d[a:b]: 0 tabanlı, negatifler sondan, bitiş hariç */
    int64_t py_start = 0;
    if (has_bas) {
        py_start = bas;
    }
    int64_t py_stop = uzunluk;
    if (has_bit) {
        py_stop = bit;
    }
    if (py_start < 0) {
        py_start += uzunluk;
        if (py_start < 0) py_start = 0;
    }
    if (py_start > uzunluk) py_start = uzunluk;

    if (py_stop < 0) {
        py_stop += uzunluk;
        if (py_stop < 0) py_stop = 0;
    }
    if (py_stop > uzunluk) py_stop = uzunluk;

    if (py_stop < py_start) py_stop = py_start;
    *out_start = py_start;
    *out_len = py_stop - py_start;
}

/* Temel Türlerin Temsil Yardımcıları (deger_metinlestir_sistem ile birebir) */
static inline void p_temsil_tam8(int8_t v, p_buf *b, bool in_c) { (void)in_c; char s[32]; snprintf(s, sizeof(s), "%d", (int)v); p_buf_puts(b, s); }
static inline void p_temsil_dogal8(uint8_t v, p_buf *b, bool in_c) { (void)in_c; char s[32]; snprintf(s, sizeof(s), "%u", (unsigned)v); p_buf_puts(b, s); }
static inline void p_temsil_tam16(int16_t v, p_buf *b, bool in_c) { (void)in_c; char s[32]; snprintf(s, sizeof(s), "%d", (int)v); p_buf_puts(b, s); }
static inline void p_temsil_dogal16(uint16_t v, p_buf *b, bool in_c) { (void)in_c; char s[32]; snprintf(s, sizeof(s), "%u", (unsigned)v); p_buf_puts(b, s); }
static inline void p_temsil_tam32(int32_t v, p_buf *b, bool in_c) { (void)in_c; char s[32]; snprintf(s, sizeof(s), "%d", v); p_buf_puts(b, s); }
static inline void p_temsil_dogal32(uint32_t v, p_buf *b, bool in_c) { (void)in_c; char s[32]; snprintf(s, sizeof(s), "%u", v); p_buf_puts(b, s); }
static inline void p_temsil_tam64(int64_t v, p_buf *b, bool in_c) { (void)in_c; char s[64]; snprintf(s, sizeof(s), "%" PRId64, v); p_buf_puts(b, s); }
static inline void p_temsil_dogal64(uint64_t v, p_buf *b, bool in_c) { (void)in_c; char s[64]; snprintf(s, sizeof(s), "%" PRIu64, v); p_buf_puts(b, s); }
static inline void p_temsil_boyut(uint64_t v, p_buf *b, bool in_c) { (void)in_c; char s[64]; snprintf(s, sizeof(s), "%" PRIu64, v); p_buf_puts(b, s); }
static inline void p_temsil_mantik(bool val, p_buf *b, bool in_c) { (void)in_c; p_buf_puts(b, val ? "doğru" : "yanlış"); }
static inline void p_temsil_gercek64(double d, p_buf *b, bool in_c) { (void)in_c; char s[128]; p_format_g64(d, s); p_buf_puts(b, s); }
static inline void p_temsil_gercek32(float f, p_buf *b, bool in_c) { (void)in_c; char s[64]; p_format_g32(f, s); p_buf_puts(b, s); }

static inline void p_buf_put_utf8(p_buf *b, uint32_t cp) {
    if (cp <= 0x7F) {
        p_buf_putc(b, (char)cp);
    } else if (cp <= 0x7FF) {
        p_buf_putc(b, (char)(0xC0 | ((cp >> 6) & 0x1F)));
        p_buf_putc(b, (char)(0x80 | (cp & 0x3F)));
    } else if (cp <= 0xFFFF) {
        p_buf_putc(b, (char)(0xE0 | ((cp >> 12) & 0x0F)));
        p_buf_putc(b, (char)(0x80 | ((cp >> 6) & 0x3F)));
        p_buf_putc(b, (char)(0x80 | (cp & 0x3F)));
    } else if (cp <= 0x10FFFF) {
        p_buf_putc(b, (char)(0xF0 | ((cp >> 18) & 0x07)));
        p_buf_putc(b, (char)(0x80 | ((cp >> 12) & 0x3F)));
        p_buf_putc(b, (char)(0x80 | ((cp >> 6) & 0x3F)));
        p_buf_putc(b, (char)(0x80 | (cp & 0x3F)));
    }
}

static inline void p_temsil_karakter(uint32_t cp, p_buf *b, bool in_c) {
    if (in_c) {
        p_buf_putc(b, '"');
        if (cp == '"') p_buf_puts(b, "\\\"");
        else if (cp == '\\') p_buf_puts(b, "\\\\");
        else if (cp == '\n') p_buf_puts(b, "\\n");
        else if (cp == '\t') p_buf_puts(b, "\\t");
        else if (cp == '\r') p_buf_puts(b, "\\r");
        else p_buf_put_utf8(b, cp);
        p_buf_putc(b, '"');
    } else {
        p_buf_put_utf8(b, cp);
    }
}

static inline void p_temsil_metin(const char *s, p_buf *b, bool in_c) {
    if (in_c) {
        p_buf_putc(b, '"');
        for (const char *p = s; *p; p++) {
            if (*p == '"') p_buf_puts(b, "\\\"");
            else if (*p == '\\') p_buf_puts(b, "\\\\");
            else if (*p == '\n') p_buf_puts(b, "\\n");
            else if (*p == '\t') p_buf_puts(b, "\\t");
            else if (*p == '\r') p_buf_puts(b, "\\r");
            else p_buf_putc(b, *p);
        }
        p_buf_putc(b, '"');
    } else {
        p_buf_puts(b, s);
    }
}

#define P_DEF_TEMSIL_BELKI(type, tag) \
static inline void p_temsil_belki_##tag(p_belki_##tag v, p_buf *b, bool in_c) { \
    if (!v.var_mi) { p_buf_puts(b, "boş"); } \
    else { p_temsil_##tag(v.deger, b, in_c); } \
}

P_DEF_TEMSIL_BELKI(int8_t, tam8)
P_DEF_TEMSIL_BELKI(int16_t, tam16)
P_DEF_TEMSIL_BELKI(int32_t, tam32)
P_DEF_TEMSIL_BELKI(int64_t, tam64)
P_DEF_TEMSIL_BELKI(uint8_t, dogal8)
P_DEF_TEMSIL_BELKI(uint16_t, dogal16)
P_DEF_TEMSIL_BELKI(uint32_t, dogal32)
P_DEF_TEMSIL_BELKI(uint64_t, dogal64)
P_DEF_TEMSIL_BELKI(uint64_t, boyut)
P_DEF_TEMSIL_BELKI(float, gercek32)
P_DEF_TEMSIL_BELKI(double, gercek64)
P_DEF_TEMSIL_BELKI(bool, mantik)
P_DEF_TEMSIL_BELKI(uint32_t, karakter)
P_DEF_TEMSIL_BELKI(const char*, metin)

/* FNV-1a 64-bit Karma Fonksiyonları ve Sözlük Anahtar Tuzağı */
static inline uint64_t p_fnv1a_bytes(const uint8_t *data, size_t len) {
    uint64_t h = 14695981039346656037ULL;
    for (size_t i = 0; i < len; i++) {
        h ^= (uint64_t)data[i];
        h *= 1099511628211ULL;
    }
    return h;
}
static inline uint64_t p_fnv1a_metin(const char *s) {
    return p_fnv1a_bytes((const uint8_t*)s, strlen(s));
}
static inline uint64_t p_fnv1a_u64(uint64_t v) {
    uint64_t h = 14695981039346656037ULL;
    for (int i = 0; i < 8; i++) {
        h ^= (v >> (i * 8)) & 0xFFULL;
        h *= 1099511628211ULL;
    }
    return h;
}
static inline P_NORETURN void p_tuzak_anahtar_yok(const char *key_str, int satir, int sutun) {
    p_buf mb;
    p_buf_init(&mb);
    p_buf_putc(&mb, '\'');
    p_buf_puts(&mb, key_str);
    p_buf_puts(&mb, "' anahtarı sözlükte bulunamadı.");
    p_tuzak_blok("Anahtar Hatası", mb.data, satir, sutun, "Önce 'k s içinde' veya 's.al(k)' ile denetleyebilirsin.");
}

static inline void p_temsil_bolge(p_bolge bg, p_buf *b, bool in_c) {
    (void)in_c;
    char s[96];
    snprintf(s, sizeof(s), "Bölge(%s, kullanılan=%" PRId64 ")", bg.aktif ? "açık" : "kapalı", p_bolge_kullanilan(&bg));
    p_buf_puts(b, s);
}
static inline const char* p_metin_bolge(p_bolge bg) {
    p_buf b; p_buf_init(&b); p_temsil_bolge(bg, &b, false); return b.data;
}
static inline void p_yazdir_bolge(p_bolge bg) {
    fputs(p_metin_bolge(bg), stdout);
}

/* Yerleşik kesit doğal8 ve karakter dizisi Türleri */
typedef struct {
    const uint8_t *veri;
    int64_t uzunluk;
} p_kesit_dogal8;

typedef struct {
    uint32_t *veri;
    int64_t uzunluk;
    int64_t kapasite;
} p_dizi_karakter;

static inline void p_temsil_kesit_dogal8(p_kesit_dogal8 k, p_buf *b, bool in_c) {
    (void)in_c;
    p_buf_putc(b, '[');
    for (int64_t i = 0; i < k.uzunluk; i++) {
        if (i > 0) p_buf_puts(b, ", ");
        p_temsil_dogal8(k.veri[i], b, true);
    }
    p_buf_putc(b, ']');
}
static inline const char* p_metin_kesit_dogal8(p_kesit_dogal8 k) {
    p_buf b; p_buf_init(&b); p_temsil_kesit_dogal8(k, &b, false); return b.data;
}
static inline void p_yazdir_kesit_dogal8(p_kesit_dogal8 k) {
    fputs(p_metin_kesit_dogal8(k), stdout);
}
static inline uint8_t p_kesit_get_dogal8(p_kesit_dogal8 k, int64_t idx, int satir, int sutun) {
    int64_t u = k.uzunluk;
    if (idx < -u || idx >= u) p_tuzak_indeks_sinir(idx, u, satir, sutun);
    int64_t py_idx = idx >= 0 ? idx : (idx + u);
    return k.veri[py_idx];
}
static inline uint8_t p_kesit_get_uzaklik_dogal8(p_kesit_dogal8 k, int64_t off, int satir, int sutun) {
    if (off < 0 || off >= k.uzunluk) p_tuzak_uzaklik(off, k.uzunluk, satir, sutun);
    return k.veri[off];
}
static inline p_kesit_dogal8 p_kesit_dilim_dogal8(p_kesit_dogal8 k, bool has_bas, int64_t bas, bool has_bit, int64_t bit, int satir, int sutun) {
    int64_t act_start, act_len;
    p_dilim_hesapla(k.uzunluk, has_bas, bas, has_bit, bit, &act_start, &act_len, satir, sutun);
    if (act_len <= 0) return (p_kesit_dogal8){ NULL, 0 };
    uint8_t *new_buf = (uint8_t*)p_arena_alloc(act_len * sizeof(uint8_t));
    memcpy(new_buf, k.veri + act_start, act_len * sizeof(uint8_t));
    return (p_kesit_dogal8){ new_buf, act_len };
}

static inline void p_temsil_dizi_karakter(p_dizi_karakter d, p_buf *b, bool in_c) {
    (void)in_c;
    p_buf_putc(b, '[');
    for (int64_t i = 0; i < d.uzunluk; i++) {
        if (i > 0) p_buf_puts(b, ", ");
        p_temsil_karakter(d.veri[i], b, true);
    }
    p_buf_putc(b, ']');
}
static inline const char* p_metin_dizi_karakter(p_dizi_karakter d) {
    p_buf b; p_buf_init(&b); p_temsil_dizi_karakter(d, &b, false); return b.data;
}
static inline void p_yazdir_dizi_karakter(p_dizi_karakter d) {
    fputs(p_metin_dizi_karakter(d), stdout);
}
static inline uint32_t p_dizi_get_karakter(p_dizi_karakter d, int64_t idx, int satir, int sutun) {
    int64_t u = d.uzunluk;
    if (idx < -u || idx >= u) p_tuzak_indeks_sinir(idx, u, satir, sutun);
    int64_t py_idx = idx >= 0 ? idx : (idx + u);
    return d.veri[py_idx];
}
static inline uint32_t* p_dizi_ref_karakter(p_dizi_karakter *d, int64_t idx, int satir, int sutun, bool is_write) {
    int64_t u = d->uzunluk;
    if (idx < -u || idx >= u) {
        if (is_write) p_tuzak_liste_boyutu_asildi(idx, u, satir, sutun);
        else p_tuzak_indeks_sinir(idx, u, satir, sutun);
    }
    int64_t py_idx = idx >= 0 ? idx : (idx + u);
    return &d->veri[py_idx];
}
static inline uint32_t p_dizi_get_uzaklik_karakter(p_dizi_karakter d, int64_t off, int satir, int sutun) {
    if (off < 0 || off >= d.uzunluk) p_tuzak_uzaklik(off, d.uzunluk, satir, sutun);
    return d.veri[off];
}
static inline uint32_t* p_dizi_ref_uzaklik_karakter(p_dizi_karakter *d, int64_t off, int satir, int sutun) {
    if (off < 0 || off >= d->uzunluk) p_tuzak_uzaklik(off, d->uzunluk, satir, sutun);
    return &d->veri[off];
}
static inline void p_dizi_ekle_karakter(p_dizi_karakter *d, uint32_t x) {
    if (d->uzunluk >= d->kapasite) {
        int64_t new_cap = d->kapasite == 0 ? 4 : d->kapasite * 2;
        uint32_t *new_veri = (uint32_t*)p_arena_alloc(new_cap * sizeof(uint32_t));
        if (d->uzunluk > 0 && d->veri) memcpy(new_veri, d->veri, d->uzunluk * sizeof(uint32_t));
        d->veri = new_veri;
        d->kapasite = new_cap;
    }
    d->veri[d->uzunluk++] = x;
}
static inline p_dizi_karakter p_dizi_kopya_karakter(p_dizi_karakter d) {
    if (d.uzunluk == 0) return (p_dizi_karakter){ NULL, 0, 0 };
    uint32_t *new_veri = (uint32_t*)p_arena_alloc(d.uzunluk * sizeof(uint32_t));
    memcpy(new_veri, d.veri, d.uzunluk * sizeof(uint32_t));
    return (p_dizi_karakter){ new_veri, d.uzunluk, d.uzunluk };
}
static inline p_dizi_karakter p_dizi_ekli_karakter(p_dizi_karakter d, uint32_t x) {
    int64_t new_len = d.uzunluk + 1;
    uint32_t *new_veri = (uint32_t*)p_arena_alloc(new_len * sizeof(uint32_t));
    if (d.uzunluk > 0 && d.veri) memcpy(new_veri, d.veri, d.uzunluk * sizeof(uint32_t));
    new_veri[d.uzunluk] = x;
    return (p_dizi_karakter){ new_veri, new_len, new_len };
}
static inline bool p_icinde_dizi_karakter(uint32_t x, p_dizi_karakter d) {
    for (int64_t i = 0; i < d.uzunluk; i++) {
        if (d.veri[i] == x) return true;
    }
    return false;
}

/* Metin baytlar() ve karakterler() */
static inline p_kesit_dogal8 p_metin_baytlar(const char *s) {
    int64_t len = (int64_t)strlen(s);
    if (len <= 0) return (p_kesit_dogal8){ NULL, 0 };
    uint8_t *new_buf = (uint8_t*)p_arena_alloc(len * sizeof(uint8_t));
    memcpy(new_buf, s, len);
    return (p_kesit_dogal8){ new_buf, len };
}

static inline p_dizi_karakter p_metin_karakterler(const char *s) {
    int64_t count = p_karakter_sayisi(s);
    if (count == 0) return (p_dizi_karakter){ NULL, 0, 0 };
    uint32_t *buf = (uint32_t*)p_arena_alloc(count * sizeof(uint32_t));
    const unsigned char *p = (const unsigned char*)s;
    int64_t idx = 0;
    while (*p && idx < count) {
        uint32_t cp = 0;
        int len = 0;
        if (*p <= 0x7F) { cp = *p; len = 1; }
        else if ((*p & 0xE0) == 0xC0) { cp = *p & 0x1F; len = 2; }
        else if ((*p & 0xF0) == 0xE0) { cp = *p & 0x0F; len = 3; }
        else if ((*p & 0xF8) == 0xF0) { cp = *p & 0x07; len = 4; }
        else { cp = *p; len = 1; }
        for (int i = 1; i < len && p[i]; i++) {
            cp = (cp << 6) | (p[i] & 0x3F);
        }
        buf[idx++] = cp;
        p += len;
    }
    return (p_dizi_karakter){ buf, count, count };
}

static inline const char* p_metin_dilim(const char *s, bool has_bas, int64_t bas, bool has_bit, int64_t bit, int satir, int sutun) {
    int64_t count = p_karakter_sayisi(s);
    int64_t act_start, act_len;
    p_dilim_hesapla(count, has_bas, bas, has_bit, bit, &act_start, &act_len, satir, sutun);
    if (act_len <= 0) return "";
    const unsigned char *p = (const unsigned char*)s;
    int64_t cur = 0;
    while (*p && cur < act_start) {
        if ((*p & 0xC0) != 0x80) cur++;
        p++;
    }
    const unsigned char *p_start = p;
    cur = 0;
    while (*p && cur < act_len) {
        if ((*p & 0xC0) != 0x80) cur++;
        p++;
    }
    size_t byte_len = p - p_start;
    char *res = (char*)p_arena_alloc(byte_len + 1);
    memcpy(res, p_start, byte_len);
    res[byte_len] = '\0';
    return res;
}
"""
C_CALISMA_ZAMANI_BASLIGI = C_CALISMA_ZAMANI_BASLIGI.replace(
    "/* Birebir Tuzak ve Hata Bloğu Çıktısı", C_RENK_KARARI + "/* Birebir Tuzak ve Hata Bloğu Çıktısı", 1)



# -----------------------------------------------------------------------------
# C Üreteci Sınıfı
# -----------------------------------------------------------------------------
class CUretici:
    """Petek AST'sini saf C11 koduna çeviren kod üreteci."""

    _HAZIR_BELKI_ETIKETLERI = {
        "tam8", "tam16", "tam32", "tam64",
        "dogal8", "dogal16", "dogal32", "dogal64", "boyut",
        "gercek32", "gercek64", "mantik", "karakter", "metin",
    }

    def __init__(self, dosya_adi="<kod>", kaynak_kod="", sozlesmesiz=False):
        self.dosya_adi = dosya_adi
        self.kaynak_kod = kaynak_kod
        self.sozlesmesiz = sozlesmesiz
        self.kuresel_degiskenler = []          # [(ad, c_tur, dugum, mod_kimlik, acik_mi)]
        self.islevler = []                     # [(islev_dugumu, mod_kimlik)]
        self.islev_imzalari = {}               # (mod_kimlik, ad) -> (c_donus, params, varsayilanlar, c_fn_ad)
        self.kaliplar = {}                     # kanonik_kalip_ad -> KalipTanimDugumu
        self.kalip_modulleri = {}              # kanonik_kalip_ad -> YuklenenModul | None
        self.kalip_degistiren_metotlar = {}
        self.tipler = []
        self.dongu_yigiti = []
        self.etiket_sayaci = 0
        self.degisken_sayaci = 0
        self._aktif_islev_donus = None
        self._aktif_islev_donus_petek = None
        self._aktif_kalip = None
        self._aktif_modul = None               # YuklenenModul | None
        self._yuklenen_moduller = []           # [YuklenenModul, ...]
        self._ana_modul_baglantilari = {}      # takma_ad -> YuklenenModul
        self._mod_kuresel_adlari = {}          # mod_kimlik -> set(ad)
        self._yerel_kapsam_yigini = []         # [set(ad), ...]
        self.isaretsel_degiskenler = set()
        self._raii_kapsamlar = []

    def _aktif_modul_kimlik(self):
        return self._aktif_modul.kimlik if self._aktif_modul is not None else None

    def _aktif_baglantilar(self):
        if self._aktif_modul is not None:
            return self._aktif_modul.bagimliliklar
        return self._ana_modul_baglantilari

    def _sembol_c_adi(self, ad, mod_kimlik=None):
        if mod_kimlik:
            return f"pm_{c_ad_parcasi(mod_kimlik)}_{c_ad_parcasi(ad)}"
        return c_ad_donustur(ad)

    def _yerel_mi(self, ad):
        return any(ad in s for s in self._yerel_kapsam_yigini)

    def _degisken_c_adi(self, ad):
        mk = self._aktif_modul_kimlik()
        if mk and not self._yerel_mi(ad) and ad in self._mod_kuresel_adlari.get(mk, set()):
            return self._sembol_c_adi(ad, mk)
        return c_ad_donustur(ad)

    def _alan_tur_str(self, alan):
        st = getattr(alan, "statik_tur", None)
        if st and st not in ("herhangi", "hata"):
            return kanonik_tur(st)
        if getattr(alan, "tur", None) is not None:
            return kanonik_tur(alan.tur.metin())
        if getattr(getattr(alan, "deger", None), "statik_tur", None):
            return kanonik_tur(alan.deger.statik_tur)
        return "tam64"

    def _islev_donus_tur_str(self, fn):
        coz = getattr(fn, "cozulmus_donus_turu", None)
        if coz:
            return kanonik_tur(coz)
        if getattr(fn, "donus_turu", None) is not None:
            return kanonik_tur(fn.donus_turu.metin())
        return "boş"

    def _islev_param_tur_str(self, fn, p_ad):
        coz = getattr(fn, "cozulmus_param_turleri", None) or {}
        if p_ad in coz and coz[p_ad]:
            return kanonik_tur(coz[p_ad])
        p_turleri = getattr(fn, "parametre_turleri", {}) or {}
        p_obj = p_turleri.get(p_ad)
        if p_obj is not None:
            return kanonik_tur(p_obj.metin())
        return "tam64"

    def _degisken_tanim_tur_str(self, d):
        st = getattr(d, "statik_tur", None)
        if st and st not in ("herhangi", "hata"):
            return kanonik_tur(st)
        if getattr(d, "tur", None) is not None:
            return kanonik_tur(d.tur.metin())
        if getattr(getattr(d, "deger", None), "statik_tur", None):
            return kanonik_tur(d.deger.statik_tur)
        return "tam64"

    def _modul_uye_bilgisi(self, nitelik_dugumu):
        """NitelikErisimDugumu bir modül üyesine (m.PI / m.sayac) gidiyorsa (YuklenenModul, uye_ad) döner."""
        mu = getattr(nitelik_dugumu, "modul_uye", None)
        if mu is not None:
            return mu[0], mu[1]
        if isinstance(nitelik_dugumu.hedef, DegiskenDugumu):
            bag = self._aktif_baglantilar()
            if nitelik_dugumu.hedef.ad in bag:
                return bag[nitelik_dugumu.hedef.ad], nitelik_dugumu.nitelik
        return None

    def _kalip_yikici_adi(self, tur_str):
        """Verilen tür 'bırakılınca()' yıkıcısına sahip bir kalıpsa (kalip_ad, yikici_ad) döner."""
        k = kanonik_tur(tur_str)
        if k in self.kaliplar:
            kal = self.kaliplar[k]
            for m in kal.metotlar:
                if ascii_katla(turkce_kucuk(m.ad)) == "birakilinca":
                    return k, m.ad
        return None

    def _adreslenebilir_mi(self, dugum):
        """İfade C'de '_ref_uret' ile adres alınabilir bir sol taraf (lvalue) mı?"""
        if isinstance(dugum, AdliArgumanDugumu):
            dugum = dugum.deger
        if isinstance(dugum, DegiskenDugumu):
            return True
        if isinstance(dugum, NitelikErisimDugumu):
            if self._modul_uye_bilgisi(dugum) is not None:
                return True
            return self._adreslenebilir_mi(dugum.hedef)
        if isinstance(dugum, IndeksErisimDugumu):
            h_tur = kanonik_tur(getattr(dugum.hedef, "statik_tur", ""))
            if h_tur.startswith("kesit ") or h_tur == "metin":
                return False
            return self._adreslenebilir_mi(dugum.hedef)
        return False

    def _sikisik_kalip_erisim_mi(self, dugum):
        """Nitelik erişimi bir 'sıkışık kalıp' alanına (veya iç içe alanına) mı gidiyor?"""
        cur = dugum
        while isinstance(cur, NitelikErisimDugumu):
            h_tur = kanonik_tur(getattr(cur.hedef, "statik_tur", ""))
            if h_tur in self.kaliplar and getattr(self.kaliplar[h_tur], "sikisik", False):
                return True
            cur = cur.hedef
        return False

    def _rval_nitelik_uret(self, dugum):
        """Paketli (packed) struct alanını işaretçi almadan değer olarak okur."""
        if isinstance(dugum, AdliArgumanDugumu):
            dugum = dugum.deger
        if isinstance(dugum, NitelikErisimDugumu):
            mu = self._modul_uye_bilgisi(dugum)
            if mu is not None:
                return self._sembol_c_adi(mu[1], mu[0].kimlik)
            hedef = dugum.hedef
            c_nit = c_ad_donustur(dugum.nitelik)
            if isinstance(hedef, DegiskenDugumu):
                if hedef.ad in ("bu", "kendisi") and hedef.ad in self.isaretsel_degiskenler:
                    return f"(p_bu->{c_nit})"
                c_ad = self._degisken_c_adi(hedef.ad)
                if hedef.ad in self.isaretsel_degiskenler:
                    return f"({c_ad}->{c_nit})"
                return f"({c_ad}.{c_nit})"
            if isinstance(hedef, NitelikErisimDugumu):
                return f"({self._rval_nitelik_uret(hedef)}.{c_nit})"
            return f"(({self._ifade_uret(hedef)}).{c_nit})"
        return self._ifade_uret(dugum)

    def _lval_uret(self, dugum):
        """Paketli (packed) struct alan adresi almadan doğrudan C lvalue ifadesi üretir."""
        if isinstance(dugum, AdliArgumanDugumu):
            dugum = dugum.deger
        if isinstance(dugum, DegiskenDugumu):
            if dugum.ad in ("bu", "kendisi") and dugum.ad in self.isaretsel_degiskenler:
                return "(*p_bu)"
            c_ad = self._degisken_c_adi(dugum.ad)
            if dugum.ad in self.isaretsel_degiskenler:
                return f"(*{c_ad})"
            return c_ad
        if isinstance(dugum, NitelikErisimDugumu):
            mu = self._modul_uye_bilgisi(dugum)
            if mu is not None:
                return self._sembol_c_adi(mu[1], mu[0].kimlik)
            return f"(({self._lval_uret(dugum.hedef)}).{c_ad_donustur(dugum.nitelik)})"
        if isinstance(dugum, IndeksErisimDugumu):
            return f"(*({self._ref_uret(dugum, is_write=True)}))"
        return self._ifade_uret_ham(dugum)

    def _raii_kaydet(self, petek_ad, c_ad, tur_str, suresince=False):
        if not self._raii_kapsamlar:
            return
        k = kanonik_tur(tur_str)
        if k == "Bölge":
            self._raii_kapsamlar[-1]["ogeler"].append({
                "petek_ad": petek_ad, "c_ad": c_ad, "tur": "bolge",
                "kalip_ad": None, "yikici_ad": None, "suresince": suresince,
            })
            return
        yik = self._kalip_yikici_adi(k)
        if yik is not None:
            self._raii_kapsamlar[-1]["ogeler"].append({
                "petek_ad": petek_ad, "c_ad": c_ad, "tur": "kalip",
                "kalip_ad": yik[0], "yikici_ad": yik[1], "suresince": suresince,
            })

    def _raii_temizlik_satirlari(self, ogeler, girinti, haric_petek_ad=None):
        satirlar = []
        for oge in reversed(ogeler):
            if haric_petek_ad is not None and not oge["suresince"] and oge["petek_ad"] == haric_petek_ad:
                continue
            if oge["tur"] == "bolge":
                satirlar.append(f"{girinti}p_bolge_kapat(&{oge['c_ad']});")
            else:
                c_kad = c_ad_parcasi(oge["kalip_ad"])
                c_mad = c_ad_parcasi(oge["yikici_ad"])
                satirlar.append(f"{girinti}p_kalip_{c_kad}_{c_mad}(&{oge['c_ad']});")
        return satirlar

    def _raii_temizlik_tumu(self, girinti, dur_turu="islev", haric_petek_ad=None):
        satirlar = []
        for cerceve in reversed(self._raii_kapsamlar):
            satirlar.extend(self._raii_temizlik_satirlari(cerceve["ogeler"], girinti, haric_petek_ad=haric_petek_ad))
            if dur_turu == "dongu" and cerceve["tur"] == "dongu":
                break
            if dur_turu == "islev" and cerceve["tur"] == "islev":
                break
        return satirlar

    def _yeni_etiket(self, on_ek="lbl"):
        self.etiket_sayaci += 1
        return f"lbl_{on_ek}_{self.etiket_sayaci}"

    def _yeni_degisken(self, on_ek="tmp"):
        self.degisken_sayaci += 1
        return f"ptmp_{on_ek}_{self.degisken_sayaci}"

    def _c_dizgi_kacis(self, s):
        """Metin değişmezini C dizgi kaçışına dönüştürür."""
        return (
            s.replace("\\", "\\\\")
             .replace('"', '\\"')
             .replace("\n", "\\n")
             .replace("\t", "\\t")
             .replace("\r", "\\r")
        )

    def _on_inceleme(self, ast):
        """Tüm modüllerdeki ve ana dosyadaki bildirimleri toplar, kalıpları ve türleri topolojik analiz eder."""
        self._yuklenen_moduller = list(getattr(ast, "yuklenen_moduller", None) or [])
        self._ana_modul_baglantilari = dict(getattr(ast, "modul_baglantilari", None) or {})
        ana_deyimler = ast.deyimler if isinstance(ast, ProgramDugumu) else [ast]

        # Birimler: [(modul_obj_or_None, deyimler), ...] (topolojik sırada bağımlılar önce, ana en son)
        birimler = []
        for mod in self._yuklenen_moduller:
            m_deyim = mod.ast.deyimler if isinstance(mod.ast, ProgramDugumu) else [mod.ast]
            birimler.append((mod, m_deyim))
        birimler.append((None, ana_deyimler))

        # 1. Tüm modüllerdeki ve ana programdaki somut (ve monomorf) kalıpları topla
        monomorf_kaliplar = list(getattr(ast, "monomorf_kaliplar", None) or [])
        monomorf_islevler = list(getattr(ast, "monomorf_islevler", None) or [])

        for mod, deyimler in birimler:
            mk = mod.kimlik if mod is not None else None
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

        # 2. Türleri topla (çözülmüş kanonik türleri kullan)
        toplanan_turler = set(self.kaliplar.keys())

        def _ekle_tur(t_str):
            if not t_str:
                return
            k = kanonik_tur(t_str)
            if not k or k in ("hata", "herhangi", "yok", "boş", "bos", "işlev", "kalıp", "metot", "yerleşik", "tür", "genel_kalıp", "genel_işlev") or k.startswith("modül<"):
                return
            toplanan_turler.add(k)

        def _tur_topla(d):
            if d is None:
                return
            if isinstance(d, (KalipTanimDugumu, IslevTanimDugumu)) and getattr(d, "tur_parametreleri", None):
                return
            _ekle_tur(getattr(d, "statik_tur", None))
            _ekle_tur(getattr(d, "ortuk_donusum", None))
            for attr_ad in ("sonuc_turu", "hedef_sonuc_turu", "sol_sonuc_turu", "kaynak_turu"):
                _ekle_tur(getattr(d, attr_ad, None))
            if isinstance(d, IslevTanimDugumu):
                _ekle_tur(self._islev_donus_tur_str(d))
                for p_ad in d.parametreler:
                    if p_ad not in ("bu", "kendisi"):
                        _ekle_tur(self._islev_param_tur_str(d, p_ad))
            if isinstance(d, DegiskenTanimDugumu):
                _ekle_tur(self._degisken_tanim_tur_str(d))
            for k, v in vars(d).items():
                if k in ("modul", "modul_uye", "modul_cagrisi", "yuklenen_moduller", "modul_baglantilari", "tum_kaliplar", "monomorf_kaliplar", "monomorf_islevler"):
                    continue
                if isinstance(v, Dugum):
                    _tur_topla(v)
                elif isinstance(v, (list, tuple)):
                    for item in v:
                        if isinstance(item, Dugum):
                            _tur_topla(item)

        for _mod, deyimler in birimler:
            for d in deyimler:
                _tur_topla(d)
        for k_d, _mod in monomorf_kaliplar:
            _tur_topla(k_d)
        for f_d, _mod in monomorf_islevler:
            _tur_topla(f_d)

        for kal in self.kaliplar.values():
            for alan in kal.alanlar:
                _ekle_tur(self._alan_tur_str(alan))
            for m in kal.metotlar:
                _ekle_tur(self._islev_donus_tur_str(m))
                for p_ad in m.parametreler:
                    if p_ad not in ("bu", "kendisi"):
                        _ekle_tur(self._islev_param_tur_str(m, p_ad))

        def _deps_of(t):
            k = kanonik_tur(t)
            res = set()
            if k.startswith("kesit "):
                res.add(k[6:].strip())
            elif k.endswith(" dizisi"):
                elem = k[:-7].strip()
                res.add(elem)
                res.add(f"kesit {elem}")
            elif m := re.match(r"^(\d+)\s+(.+)$", k):
                elem = m.group(2).strip()
                res.add(elem)
                res.add(f"kesit {elem}")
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
                    res.add(self._alan_tur_str(alan))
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

        bilesik_turler = [t for t in genisletilmis if tur_adi_norm(t) not in TEMEL_TURLER]

        sirali = []
        ziyaret_edildi = set()
        ziyaret_ediliyor = set()

        def _ziyaret_et(node):
            if node in ziyaret_edildi or node in ziyaret_ediliyor or tur_adi_norm(node) in TEMEL_TURLER:
                return
            ziyaret_ediliyor.add(node)
            for dep in _deps_of(node):
                dep_k = kanonik_tur(dep)
                if dep_k and tur_adi_norm(dep_k) not in TEMEL_TURLER:
                    _ziyaret_et(dep_k)
            ziyaret_ediliyor.remove(node)
            ziyaret_edildi.add(node)
            sirali.append(node)

        for t in sorted(bilesik_turler):
            _ziyaret_et(t)

        self.tipler = sirali

        # 3. Küreseller ve işlevler (her modül ve ana program için)
        self._tanimli_cagri_adlari = set()
        for _mod, _deyimler in birimler:
            for _d in _deyimler:
                if isinstance(_d, IslevTanimDugumu):
                    self._tanimli_cagri_adlari.add(_d.ad)
                elif isinstance(_d, KalipTanimDugumu):
                    self._tanimli_cagri_adlari.add(_d.ad)
                    for _m in getattr(_d, "metotlar", ()) or ():
                        self._tanimli_cagri_adlari.add(_m.ad)
                    for _a in getattr(_d, "alanlar", ()) or ():
                        if getattr(_a, "ad", None):
                            self._tanimli_cagri_adlari.add(_a.ad)
        for mod, deyimler in birimler:
            mk = mod.kimlik if mod is not None else None
            gorulen_kureseller = set()
            self._mod_kuresel_adlari[mk] = gorulen_kureseller

            def _kuresel_tara(d):
                if d is None:
                    return
                if isinstance(d, (IslevTanimDugumu, KalipTanimDugumu, KullanDugumu)):
                    return
                if isinstance(d, DegiskenTanimDugumu):
                    if d.ad not in gorulen_kureseller:
                        gorulen_kureseller.add(d.ad)
                        tur_str = self._degisken_tanim_tur_str(d)
                        c_tur = tur_c_karsiligi(tur_str, d)
                        acik_mi = bool(getattr(d, "acik", False)) if mk else False
                        self.kuresel_degiskenler.append((d.ad, c_tur, d, mk, acik_mi))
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

            def _islev_kaydet(d_fn, mod_obj, mk_val):
                donus_str = self._islev_donus_tur_str(d_fn)
                c_donus = tur_c_karsiligi(donus_str, d_fn)
                params = []
                p_degisir = getattr(d_fn, "parametre_degisir", {}) or {}
                for p_ad in d_fn.parametreler:
                    tur_str = self._islev_param_tur_str(d_fn, p_ad)
                    is_deg = bool(p_degisir.get(p_ad, False))
                    is_dbt = dbt_mi_tur(tur_str, self.kaliplar)
                    if is_deg:
                        c_ptur = f"{tur_c_karsiligi(tur_str, d_fn)}*"
                    elif is_dbt:
                        c_ptur = f"const {tur_c_karsiligi(tur_str, d_fn)}*"
                    else:
                        c_ptur = tur_c_karsiligi(tur_str, d_fn)
                    params.append((p_ad, c_ptur, is_dbt, tur_str, is_deg))
                varsayilanlar = d_fn.varsayilanlar or {}
                c_fn_ad = self._sembol_c_adi(d_fn.ad, mk_val)
                self.islev_imzalari[(mk_val, d_fn.ad)] = (c_donus, params, varsayilanlar, c_fn_ad)
                self.islevler.append((d_fn, mod_obj))

            for d in deyimler:
                if isinstance(d, (IslevTanimDugumu, KalipTanimDugumu)) and getattr(d, "tur_parametreleri", None):
                    continue
                self._yapilari_denetle(d)
                if isinstance(d, IslevTanimDugumu):
                    _islev_kaydet(d, mod, mk)
                elif not isinstance(d, (KalipTanimDugumu, KullanDugumu)):
                    _kuresel_tara(d)

        for k_d, _mod in monomorf_kaliplar:
            self._yapilari_denetle(k_d)

        for f_d, mod in monomorf_islevler:
            mk = mod.kimlik if mod is not None else None
            self._yapilari_denetle(f_d)
            donus_str = self._islev_donus_tur_str(f_d)
            c_donus = tur_c_karsiligi(donus_str, f_d)
            params = []
            p_degisir = getattr(f_d, "parametre_degisir", {}) or {}
            for p_ad in f_d.parametreler:
                tur_str = self._islev_param_tur_str(f_d, p_ad)
                is_deg = bool(p_degisir.get(p_ad, False))
                is_dbt = dbt_mi_tur(tur_str, self.kaliplar)
                if is_deg:
                    c_ptur = f"{tur_c_karsiligi(tur_str, f_d)}*"
                elif is_dbt:
                    c_ptur = f"const {tur_c_karsiligi(tur_str, f_d)}*"
                else:
                    c_ptur = tur_c_karsiligi(tur_str, f_d)
                params.append((p_ad, c_ptur, is_dbt, tur_str, is_deg))
            varsayilanlar = f_d.varsayilanlar or {}
            c_fn_ad = self._sembol_c_adi(f_d.ad, mk)
            self.islev_imzalari[(mk, f_d.ad)] = (c_donus, params, varsayilanlar, c_fn_ad)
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
        """Desteklenmeyen AST düğümlerini tespit edip açık hata fırlatır."""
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
            raise PetekHatasi("C arka ucunda henüz desteklenmiyor: dene", satir=dugum.satir, sutun=dugum.sutun)
        if isinstance(dugum, SecimDugumu):
            raise PetekHatasi("C arka ucunda henüz desteklenmiyor: seç", satir=dugum.satir, sutun=dugum.sutun)
        if isinstance(dugum, AriGorevDugumu):
            raise PetekHatasi("C arka ucunda henüz desteklenmiyor: arı", satir=dugum.satir, sutun=dugum.sutun)
        if isinstance(dugum, ListeUreticiDugumu):
            raise PetekHatasi("C arka ucunda henüz desteklenmiyor: liste üretici", satir=dugum.satir, sutun=dugum.sutun)
        if isinstance(dugum, SozlukUreticiDugumu):
            raise PetekHatasi("C arka ucunda (sistem kipi) desteklenmiyor: sözlük kurucu", satir=dugum.satir, sutun=dugum.sutun)
        if isinstance(dugum, KisaIslevDugumu):
            raise PetekHatasi("C arka ucunda henüz desteklenmiyor: kısa işlev", satir=dugum.satir, sutun=dugum.sutun)
        if isinstance(dugum, EngelliCagriDugumu):
            raise PetekHatasi("C arka ucunda (sistem kipi) desteklenmiyor: çağrı engelleme eki", satir=dugum.satir, sutun=dugum.sutun)
        if isinstance(dugum, AkisCagriDugumu):
            raise PetekHatasi("C arka ucunda (sistem kipi) desteklenmiyor: çağrı sonu akış eki ()ıp/)ip)", satir=dugum.satir, sutun=dugum.sutun)
        if isinstance(dugum, ZincirCagriDugumu):
            raise PetekHatasi("C arka ucunda (sistem kipi) desteklenmiyor: çağrı sonu zincirleme eki ()ince)", satir=dugum.satir, sutun=dugum.sutun)
        if isinstance(dugum, IslevCagrisiDugumu):
            h_ad = dugum.hedef.ad if isinstance(dugum.hedef, DegiskenDugumu) else (
                dugum.hedef.nitelik if isinstance(dugum.hedef, NitelikErisimDugumu) else None
            )
            if h_ad and ortaklik_koku(h_ad) is not None and h_ad not in _tanimli:
                raise PetekHatasi("C arka ucunda (sistem kipi) desteklenmiyor: ortaklık çağrısı (_daş)", satir=dugum.satir, sutun=dugum.sutun)
        if isinstance(dugum, CokluAtamaDugumu):
            raise PetekHatasi("C arka ucunda (sistem kipi) desteklenmiyor: çoklu atama", satir=dugum.satir, sutun=dugum.sutun)
        if isinstance(dugum, SecimIfadesiDugumu):
            raise PetekHatasi("C arka ucunda (sistem kipi) desteklenmiyor: değer üreten seçim ifadesi", satir=dugum.satir, sutun=dugum.sutun)
        if isinstance(dugum, IkiTerimliIslemDugumu) and getattr(dugum, "zincirli", False):
            raise PetekHatasi("C arka ucunda (sistem kipi) desteklenmiyor: zincirli karşılaştırma", satir=dugum.satir, sutun=dugum.sutun)
        if type(dugum).__name__ == "OrneklerDugumu":
            raise PetekHatasi("C arka ucunda (sistem kipi) desteklenmiyor: örnekler bloğu", satir=dugum.satir, sutun=dugum.sutun)
        if type(dugum).__name__ == "KumeDugumu":
            raise PetekHatasi("C arka ucunda (sistem kipi) desteklenmiyor: küme", satir=dugum.satir, sutun=dugum.sutun)

        if isinstance(dugum, IkiTerimliIslemDugumu) and dugum.islec in ("==", "!="):
            st_sol = getattr(dugum.sol, "statik_tur", "")
            st_sag = getattr(dugum.sag, "statik_tur", "")
            if (dbt_mi_tur(st_sol, self.kaliplar) or dbt_mi_tur(st_sag, self.kaliplar)) and not (isinstance(dugum.sol, BosDugumu) or isinstance(dugum.sag, BosDugumu)):
                raise PetekHatasi("C arka ucunda henüz desteklenmiyor: dizi veya kalıp eşitliği", satir=dugum.satir, sutun=dugum.sutun)

        for k, v in vars(dugum).items():
            if k in ("modul", "modul_uye", "modul_cagrisi", "yuklenen_moduller", "modul_baglantilari", "tum_kaliplar", "monomorf_kaliplar", "monomorf_islevler"):
                continue
            if isinstance(v, Dugum):
                self._yapilari_denetle(v, _tanimli)
            elif isinstance(v, (list, tuple)):
                for item in v:
                    if isinstance(item, Dugum):
                        self._yapilari_denetle(item, _tanimli)

    def uret(self, ast):
        """AST'yi C kaynak metnine dönüştürür."""
        self._on_inceleme(ast)

        kod = []
        kod.append(C_CALISMA_ZAMANI_BASLIGI)

        # Kaynak dosya meta verileri
        kod.append("/* Kaynak Dosya Meta Verileri */")
        escaped_dosya = self._c_dizgi_kacis(self.dosya_adi)
        kod.append(f'const char *p_dosya_adi = "{escaped_dosya}";')
        satirlar = self.kaynak_kod.splitlines()
        kod.append("const char *p_kaynak_satirlari[] = {")
        for s in satirlar:
            kod.append(f'    "{self._c_dizgi_kacis(s)}",')
        kod.append("};")
        kod.append(f"const int p_kaynak_satir_sayisi = {len(satirlar)};")
        kod.append("")

        # Kalıp İleri Bildirimleri
        if self.kaliplar:
            kod.append("/* Kalıp İleri Bildirimleri */")
            for k_ad, kal in self.kaliplar.items():
                if getattr(kal, "sikisik", False):
                    continue
                c_kad = c_ad_parcasi(k_ad)
                kod.append(f"typedef struct p_kalip_{c_kad} p_kalip_{c_kad};")
            kod.append("")

        # Tür Tanımları ve Yardımcıları (Topolojik Sırada)
        if self.tipler:
            kod.append("/* Bileşik Tür Tanımları ve Yardımcıları */")
            for t in self.tipler:
                k = kanonik_tur(t)
                if k in ("kesit doğal8", "karakter dizisi"):
                    continue  # Başlıkta tanımlı

                if k in self.kaliplar:
                    kal = self.kaliplar[k]
                    c_kad = c_ad_parcasi(k)
                    if getattr(kal, "sikisik", False):
                        kod.append("typedef struct __attribute__((packed)) {")
                    else:
                        kod.append(f"struct p_kalip_{c_kad} {{")
                    for alan in kal.alanlar:
                        alan_tur = self._alan_tur_str(alan)
                        c_atur = tur_c_karsiligi(alan_tur, alan)
                        kod.append(f"    {c_atur} {c_ad_donustur(alan.ad)};")
                    if getattr(kal, "sikisik", False):
                        kod.append(f"}} p_kalip_{c_kad};")
                    else:
                        kod.append("};")

                    # Kalıp kopya
                    kod.append(f"static inline p_kalip_{c_kad} p_kalip_kopya_{c_kad}(p_kalip_{c_kad} k) {{")
                    kod.append(f"    p_kalip_{c_kad} res;")
                    for alan in kal.alanlar:
                        a_name = c_ad_donustur(alan.ad)
                        alan_tur = self._alan_tur_str(alan)
                        kopya_e = self._c_kopya_ifadesi(f"k.{a_name}", alan_tur)
                        kod.append(f"    res.{a_name} = {kopya_e};")
                    kod.append("    return res;")
                    kod.append("}")

                    # Kalıp temsil ve yazdırma
                    gorunen = getattr(kal, "gorunen_ad", None) or kal.ad
                    kod.append(f"static inline void p_temsil_kalip_{c_kad}(p_kalip_{c_kad} k, p_buf *b, bool in_c) {{")
                    kod.append("    (void)in_c;")
                    kod.append(f'    p_buf_puts(b, "{gorunen}(");')
                    for idx_a, alan in enumerate(kal.alanlar):
                        if idx_a > 0:
                            kod.append('    p_buf_puts(b, ", ");')
                        kod.append(f'    p_buf_puts(b, "{alan.ad}=");')
                        alan_tur = self._alan_tur_str(alan)
                        a_tag = tur_etiketi(alan_tur)
                        kod.append(f"    p_temsil_{a_tag}(k.{c_ad_donustur(alan.ad)}, b, false);")
                    kod.append("    p_buf_putc(b, ')');")
                    kod.append("}")

                    kod.append(f"static inline const char* p_metin_kalip_{c_kad}(p_kalip_{c_kad} k) {{")
                    kod.append("    p_buf b; p_buf_init(&b);")
                    kod.append(f"    p_temsil_kalip_{c_kad}(k, &b, false);")
                    kod.append("    return b.data;")
                    kod.append("}")

                    kod.append(f"static inline void p_yazdir_kalip_{c_kad}(p_kalip_{c_kad} k) {{")
                    kod.append(f"    fputs(p_metin_kalip_{c_kad}(k), stdout);")
                    kod.append("}")
                    kod.append("")

                elif k.startswith("belki "):
                    alt_tur = k[6:].strip()
                    alt_tag = tur_etiketi(alt_tur)
                    if alt_tag in self._HAZIR_BELKI_ETIKETLERI:
                        continue
                    c_alt = tur_c_karsiligi(alt_tur)
                    kod.append("typedef struct {")
                    kod.append("    bool var_mi;")
                    kod.append(f"    {c_alt} deger;")
                    kod.append(f"}} p_belki_{alt_tag};")

                    kod.append(f"static inline p_belki_{alt_tag} p_belki_kopya_{alt_tag}(p_belki_{alt_tag} v) {{")
                    kod.append("    if (!v.var_mi) return v;")
                    kod.append(f"    v.deger = {self._c_kopya_ifadesi('v.deger', alt_tur)};")
                    kod.append("    return v;")
                    kod.append("}")

                    kod.append(f"static inline void p_temsil_belki_{alt_tag}(p_belki_{alt_tag} v, p_buf *b, bool in_c) {{")
                    kod.append('    if (!v.var_mi) { p_buf_puts(b, "boş"); }')
                    kod.append(f"    else {{ p_temsil_{alt_tag}(v.deger, b, in_c); }}")
                    kod.append("}")

                    kod.append(f"static inline const char* p_metin_belki_{alt_tag}(p_belki_{alt_tag} v) {{")
                    kod.append("    p_buf b; p_buf_init(&b);")
                    kod.append(f"    p_temsil_belki_{alt_tag}(v, &b, false);")
                    kod.append("    return b.data;")
                    kod.append("}")

                    kod.append(f"static inline void p_yazdir_belki_{alt_tag}(p_belki_{alt_tag} v) {{")
                    kod.append(f"    fputs(p_metin_belki_{alt_tag}(v), stdout);")
                    kod.append("}")
                    kod.append("")

                elif sozluk_p := sozluk_turlerini_ayir(k):
                    k_tur, v_tur = sozluk_p
                    k_tag = tur_etiketi(k_tur)
                    v_tag = tur_etiketi(v_tur)
                    soz_ek = f"{k_tag}__{v_tag}"
                    c_k = tur_c_karsiligi(k_tur)
                    c_v = tur_c_karsiligi(v_tur)
                    hash_expr = "p_fnv1a_metin(k)" if k_tur == "metin" else "p_fnv1a_u64((uint64_t)(k))"
                    eq_expr = "(strcmp(g->anahtar, k) == 0)" if k_tur == "metin" else "(g->anahtar == k)"
                    key_str_expr = "k" if k_tur == "metin" else f"p_metin_{k_tag}(k)"
                    val_kopya_g = self._c_kopya_ifadesi("s->girdiler[idx].deger", v_tur)
                    val_kopya_s = self._c_kopya_ifadesi("s.girdiler[i].deger", v_tur)
                    val_kopya_si = self._c_kopya_ifadesi("s.girdiler[idx].deger", v_tur)

                    kod.append("typedef struct {")
                    kod.append("    uint8_t durum;")
                    kod.append("    uint64_t karma;")
                    kod.append(f"    {c_k} anahtar;")
                    kod.append(f"    {c_v} deger;")
                    kod.append(f"}} p_soz_girdi_{soz_ek};")

                    kod.append("typedef struct {")
                    kod.append(f"    p_soz_girdi_{soz_ek} *girdiler;")
                    kod.append("    int64_t girdi_uzunluk;")
                    kod.append("    int64_t girdi_kapasite;")
                    kod.append("    int64_t *kovalar;")
                    kod.append("    int64_t kova_kapasite;")
                    kod.append("    int64_t uzunluk;")
                    kod.append(f"}} p_sozluk_{soz_ek};")

                    kod.append(f"static inline p_sozluk_{soz_ek} p_sozluk_bos_{soz_ek}(void) {{")
                    kod.append(f"    return (p_sozluk_{soz_ek}){{ NULL, 0, 0, NULL, 0, 0 }};")
                    kod.append("}")

                    kod.append(f"static inline void p_sozluk_rehash_{soz_ek}(p_sozluk_{soz_ek} *s, int64_t yeni_kova_kap) {{")
                    kod.append("    if (yeni_kova_kap < 8) yeni_kova_kap = 8;")
                    kod.append("    int64_t *yeni_kovalar = (int64_t*)p_arena_alloc((size_t)yeni_kova_kap * sizeof(int64_t));")
                    kod.append("    for (int64_t i = 0; i < yeni_kova_kap; i++) yeni_kovalar[i] = -1;")
                    kod.append("    int64_t yeni_girdi_kap = s->uzunluk > 4 ? s->uzunluk * 2 : 8;")
                    kod.append("    if (yeni_girdi_kap < s->uzunluk + 1) yeni_girdi_kap = s->uzunluk + 1;")
                    kod.append(f"    p_soz_girdi_{soz_ek} *yeni_girdiler = (p_soz_girdi_{soz_ek}*)p_arena_alloc((size_t)yeni_girdi_kap * sizeof(p_soz_girdi_{soz_ek}));")
                    kod.append("    int64_t w = 0;")
                    kod.append("    uint64_t mask = (uint64_t)(yeni_kova_kap - 1);")
                    kod.append("    for (int64_t i = 0; i < s->girdi_uzunluk; i++) {")
                    kod.append("        if (s->girdiler[i].durum == 1) {")
                    kod.append("            yeni_girdiler[w] = s->girdiler[i];")
                    kod.append("            uint64_t slot = yeni_girdiler[w].karma & mask;")
                    kod.append("            while (yeni_kovalar[slot] >= 0) slot = (slot + 1) & mask;")
                    kod.append("            yeni_kovalar[slot] = w;")
                    kod.append("            w++;")
                    kod.append("        }")
                    kod.append("    }")
                    kod.append("    s->girdiler = yeni_girdiler;")
                    kod.append("    s->girdi_uzunluk = w;")
                    kod.append("    s->girdi_kapasite = yeni_girdi_kap;")
                    kod.append("    s->kovalar = yeni_kovalar;")
                    kod.append("    s->kova_kapasite = yeni_kova_kap;")
                    kod.append("    s->uzunluk = w;")
                    kod.append("}")

                    kod.append(f"static inline int64_t p_sozluk_bul_{soz_ek}(const p_sozluk_{soz_ek} *s, {c_k} k, uint64_t h, int64_t *out_bucket) {{")
                    kod.append("    if (s->kova_kapasite <= 0 || s->uzunluk == 0) return -1;")
                    kod.append("    uint64_t mask = (uint64_t)(s->kova_kapasite - 1);")
                    kod.append("    uint64_t slot = h & mask;")
                    kod.append("    for (int64_t probe = 0; probe < s->kova_kapasite; probe++) {")
                    kod.append("        int64_t eidx = s->kovalar[slot];")
                    kod.append("        if (eidx == -1) return -1;")
                    kod.append("        if (eidx >= 0) {")
                    kod.append(f"            const p_soz_girdi_{soz_ek} *g = &s->girdiler[eidx];")
                    kod.append(f"            if (g->durum == 1 && g->karma == h && {eq_expr}) {{")
                    kod.append("                if (out_bucket) *out_bucket = (int64_t)slot;")
                    kod.append("                return eidx;")
                    kod.append("            }")
                    kod.append("        }")
                    kod.append("        slot = (slot + 1) & mask;")
                    kod.append("    }")
                    kod.append("    return -1;")
                    kod.append("}")

                    kod.append(f"static inline void p_sozluk_koy_{soz_ek}(p_sozluk_{soz_ek} *s, {c_k} k, {c_v} v) {{")
                    kod.append(f"    uint64_t h = {hash_expr};")
                    kod.append(f"    int64_t var_idx = p_sozluk_bul_{soz_ek}(s, k, h, NULL);")
                    kod.append("    if (var_idx >= 0) {")
                    kod.append("        s->girdiler[var_idx].deger = v;")
                    kod.append("        return;")
                    kod.append("    }")
                    kod.append("    if (s->kova_kapasite == 0 || (s->girdi_uzunluk + 1) * 100 > s->kova_kapasite * 65) {")
                    kod.append("        int64_t next_kap = s->kova_kapasite == 0 ? 8 : ((s->uzunluk + 1) * 100 > s->kova_kapasite * 50 ? s->kova_kapasite * 2 : s->kova_kapasite);")
                    kod.append(f"        p_sozluk_rehash_{soz_ek}(s, next_kap);")
                    kod.append("    }")
                    kod.append("    if (s->girdi_uzunluk >= s->girdi_kapasite) {")
                    kod.append("        int64_t yeni_gkap = s->girdi_kapasite == 0 ? 8 : s->girdi_kapasite * 2;")
                    kod.append(f"        p_soz_girdi_{soz_ek} *yeni_g = (p_soz_girdi_{soz_ek}*)p_arena_alloc((size_t)yeni_gkap * sizeof(p_soz_girdi_{soz_ek}));")
                    kod.append(f"        if (s->girdi_uzunluk > 0 && s->girdiler) memcpy(yeni_g, s->girdiler, (size_t)s->girdi_uzunluk * sizeof(p_soz_girdi_{soz_ek}));")
                    kod.append("        s->girdiler = yeni_g;")
                    kod.append("        s->girdi_kapasite = yeni_gkap;")
                    kod.append("    }")
                    kod.append("    uint64_t mask = (uint64_t)(s->kova_kapasite - 1);")
                    kod.append("    uint64_t slot = h & mask;")
                    kod.append("    while (s->kovalar[slot] >= 0) slot = (slot + 1) & mask;")
                    kod.append("    int64_t idx = s->girdi_uzunluk++;")
                    kod.append("    s->girdiler[idx].durum = 1;")
                    kod.append("    s->girdiler[idx].karma = h;")
                    kod.append("    s->girdiler[idx].anahtar = k;")
                    kod.append("    s->girdiler[idx].deger = v;")
                    kod.append("    s->kovalar[slot] = idx;")
                    kod.append("    s->uzunluk++;")
                    kod.append("}")

                    kod.append(f"static inline {c_v} p_sozluk_get_{soz_ek}(p_sozluk_{soz_ek} s, {c_k} k, int satir, int sutun) {{")
                    kod.append(f"    uint64_t h = {hash_expr};")
                    kod.append(f"    int64_t idx = p_sozluk_bul_{soz_ek}(&s, k, h, NULL);")
                    kod.append(f"    if (idx < 0) p_tuzak_anahtar_yok({key_str_expr}, satir, sutun);")
                    kod.append("    return s.girdiler[idx].deger;")
                    kod.append("}")

                    kod.append(f"static inline {c_v}* p_sozluk_ref_var_{soz_ek}(p_sozluk_{soz_ek} *s, {c_k} k, int satir, int sutun) {{")
                    kod.append(f"    uint64_t h = {hash_expr};")
                    kod.append(f"    int64_t idx = p_sozluk_bul_{soz_ek}(s, k, h, NULL);")
                    kod.append(f"    if (idx < 0) p_tuzak_anahtar_yok({key_str_expr}, satir, sutun);")
                    kod.append("    return &s->girdiler[idx].deger;")
                    kod.append("}")

                    c_v_cref = f"{c_v} const *" if c_v.endswith("*") else f"const {c_v}*"
                    kod.append(f"static inline {c_v_cref} p_sozluk_cref_var_{soz_ek}(const p_sozluk_{soz_ek} *s, {c_k} k, int satir, int sutun) {{")
                    kod.append(f"    uint64_t h = {hash_expr};")
                    kod.append(f"    int64_t idx = p_sozluk_bul_{soz_ek}(s, k, h, NULL);")
                    kod.append(f"    if (idx < 0) p_tuzak_anahtar_yok({key_str_expr}, satir, sutun);")
                    kod.append("    return &s->girdiler[idx].deger;")
                    kod.append("}")

                    kod.append(f"static inline p_belki_{v_tag} p_sozluk_al_{soz_ek}(p_sozluk_{soz_ek} s, {c_k} k) {{")
                    kod.append(f"    uint64_t h = {hash_expr};")
                    kod.append(f"    int64_t idx = p_sozluk_bul_{soz_ek}(&s, k, h, NULL);")
                    kod.append(f"    if (idx < 0) return (p_belki_{v_tag}){{ .var_mi = false }};")
                    kod.append(f"    return (p_belki_{v_tag}){{ .var_mi = true, .deger = {val_kopya_si} }};")
                    kod.append("}")

                    kod.append(f"static inline bool p_sozluk_icinde_{soz_ek}({c_k} k, p_sozluk_{soz_ek} s) {{")
                    kod.append(f"    uint64_t h = {hash_expr};")
                    kod.append(f"    return p_sozluk_bul_{soz_ek}(&s, k, h, NULL) >= 0;")
                    kod.append("}")

                    kod.append(f"static inline bool p_sozluk_sil_{soz_ek}(p_sozluk_{soz_ek} *s, {c_k} k) {{")
                    kod.append(f"    uint64_t h = {hash_expr};")
                    kod.append("    int64_t bucket = -1;")
                    kod.append(f"    int64_t idx = p_sozluk_bul_{soz_ek}(s, k, h, &bucket);")
                    kod.append("    if (idx < 0) return false;")
                    kod.append("    s->girdiler[idx].durum = 0;")
                    kod.append("    s->kovalar[bucket] = -2;")
                    kod.append("    s->uzunluk--;")
                    kod.append("    return true;")
                    kod.append("}")

                    kod.append(f"static inline void p_sozluk_temizlen_{soz_ek}(p_sozluk_{soz_ek} *s) {{")
                    kod.append("    s->girdi_uzunluk = 0;")
                    kod.append("    s->uzunluk = 0;")
                    kod.append("    if (s->kovalar && s->kova_kapasite > 0) {")
                    kod.append("        for (int64_t i = 0; i < s->kova_kapasite; i++) s->kovalar[i] = -1;")
                    kod.append("    }")
                    kod.append("}")

                    kod.append(f"static inline p_sozluk_{soz_ek} p_sozluk_kopya_{soz_ek}(p_sozluk_{soz_ek} s) {{")
                    kod.append(f"    p_sozluk_{soz_ek} r = p_sozluk_bos_{soz_ek}();")
                    kod.append("    for (int64_t i = 0; i < s.girdi_uzunluk; i++) {")
                    kod.append("        if (s.girdiler[i].durum == 1) {")
                    kod.append(f"            p_sozluk_koy_{soz_ek}(&r, s.girdiler[i].anahtar, {val_kopya_s});")
                    kod.append("        }")
                    kod.append("    }")
                    kod.append("    return r;")
                    kod.append("}")

                    kod.append(f"static inline p_dizi_{k_tag} p_sozluk_anahtarlar_{soz_ek}(p_sozluk_{soz_ek} s) {{")
                    kod.append(f"    if (s.uzunluk == 0) return (p_dizi_{k_tag}){{ NULL, 0, 0 }};")
                    kod.append(f"    {c_k} *buf = ({c_k}*)p_arena_alloc((size_t)s.uzunluk * sizeof({c_k}));")
                    kod.append("    int64_t w = 0;")
                    kod.append("    for (int64_t i = 0; i < s.girdi_uzunluk; i++) {")
                    kod.append("        if (s.girdiler[i].durum == 1) buf[w++] = s.girdiler[i].anahtar;")
                    kod.append("    }")
                    kod.append(f"    return (p_dizi_{k_tag}){{ buf, w, w }};")
                    kod.append("}")

                    kod.append(f"static inline p_dizi_{v_tag} p_sozluk_degerler_{soz_ek}(p_sozluk_{soz_ek} s) {{")
                    kod.append(f"    if (s.uzunluk == 0) return (p_dizi_{v_tag}){{ NULL, 0, 0 }};")
                    kod.append(f"    {c_v} *buf = ({c_v}*)p_arena_alloc((size_t)s.uzunluk * sizeof({c_v}));")
                    kod.append("    int64_t w = 0;")
                    kod.append("    for (int64_t i = 0; i < s.girdi_uzunluk; i++) {")
                    kod.append(f"        if (s.girdiler[i].durum == 1) buf[w++] = {val_kopya_s};")
                    kod.append("    }")
                    kod.append(f"    return (p_dizi_{v_tag}){{ buf, w, w }};")
                    kod.append("}")

                    kod.append(f"static inline void p_temsil_sozluk_{soz_ek}(p_sozluk_{soz_ek} s, p_buf *b, bool in_c) {{")
                    kod.append("    (void)in_c;")
                    kod.append("    p_buf_putc(b, '{');")
                    kod.append("    int64_t yazilan = 0;")
                    kod.append("    for (int64_t i = 0; i < s.girdi_uzunluk; i++) {")
                    kod.append("        if (s.girdiler[i].durum != 1) continue;")
                    kod.append('        if (yazilan > 0) p_buf_puts(b, ", ");')
                    kod.append(f"        p_temsil_{k_tag}(s.girdiler[i].anahtar, b, true);")
                    kod.append('        p_buf_puts(b, ": ");')
                    kod.append(f"        p_temsil_{v_tag}(s.girdiler[i].deger, b, true);")
                    kod.append("        yazilan++;")
                    kod.append("    }")
                    kod.append("    p_buf_putc(b, '}');")
                    kod.append("}")

                    kod.append(f"static inline const char* p_metin_sozluk_{soz_ek}(p_sozluk_{soz_ek} s) {{")
                    kod.append("    p_buf b; p_buf_init(&b);")
                    kod.append(f"    p_temsil_sozluk_{soz_ek}(s, &b, false);")
                    kod.append("    return b.data;")
                    kod.append("}")

                    kod.append(f"static inline void p_yazdir_sozluk_{soz_ek}(p_sozluk_{soz_ek} s) {{")
                    kod.append(f"    fputs(p_metin_sozluk_{soz_ek}(s), stdout);")
                    kod.append("}")
                    kod.append("")
                    _ = val_kopya_g

                elif k.startswith("kesit "):
                    elem_tur = k[6:].strip()
                    tag = tur_etiketi(elem_tur)
                    c_elem = tur_c_karsiligi(elem_tur)
                    c_elem_tag = tur_etiketi(elem_tur)

                    kod.append(f"typedef struct {{")
                    c_elem_ro = c_elem if c_elem.startswith("const ") else f"const {c_elem}"
                    kod.append(f"    {c_elem_ro} *veri;")
                    kod.append("    int64_t uzunluk;")
                    kod.append(f"}} p_kesit_{tag};")

                    # get
                    kod.append(f"static inline {c_elem} p_kesit_get_{tag}(p_kesit_{tag} k, int64_t idx, int satir, int sutun) {{")
                    kod.append("    int64_t u = k.uzunluk;")
                    kod.append("    if (idx < -u || idx >= u) p_tuzak_indeks_sinir(idx, u, satir, sutun);")
                    kod.append("    int64_t py_idx = idx >= 0 ? idx : (idx + u);")
                    kod.append("    return k.veri[py_idx];")
                    kod.append("}")
                    kod.append(f"static inline {c_elem} p_kesit_get_uzaklik_{tag}(p_kesit_{tag} k, int64_t off, int satir, int sutun) {{")
                    kod.append("    if (off < 0 || off >= k.uzunluk) p_tuzak_uzaklik(off, k.uzunluk, satir, sutun);")
                    kod.append("    return k.veri[off];")
                    kod.append("}")

                    # dilim (D1: kopya üretir!)
                    kod.append(f"static inline p_kesit_{c_elem_tag} p_kesit_dilim_{tag}(p_kesit_{tag} k, bool has_bas, int64_t bas, bool has_bit, int64_t bit, int satir, int sutun) {{")
                    kod.append("    int64_t act_start, act_len;")
                    kod.append("    p_dilim_hesapla(k.uzunluk, has_bas, bas, has_bit, bit, &act_start, &act_len, satir, sutun);")
                    kod.append(f"    if (act_len <= 0) return (p_kesit_{c_elem_tag}){{ NULL, 0 }};")
                    kod.append(f"    {c_elem} *new_buf = ({c_elem}*)p_arena_alloc(act_len * sizeof({c_elem}));")
                    kod.append(f"    memcpy(new_buf, k.veri + act_start, act_len * sizeof({c_elem}));")
                    kod.append(f"    return (p_kesit_{c_elem_tag}){{ new_buf, act_len }};")
                    kod.append("}")

                    # temsil ve yazdırma
                    kod.append(f"static inline void p_temsil_kesit_{tag}(p_kesit_{tag} k, p_buf *b, bool in_c) {{")
                    kod.append("    (void)in_c;")
                    kod.append("    p_buf_putc(b, '[');")
                    kod.append("    for (int64_t i = 0; i < k.uzunluk; i++) {")
                    kod.append('        if (i > 0) p_buf_puts(b, ", ");')
                    kod.append(f"        p_temsil_{c_elem_tag}(k.veri[i], b, true);")
                    kod.append("    }")
                    kod.append("    p_buf_putc(b, ']');")
                    kod.append("}")

                    kod.append(f"static inline const char* p_metin_kesit_{tag}(p_kesit_{tag} k) {{")
                    kod.append("    p_buf b; p_buf_init(&b);")
                    kod.append(f"    p_temsil_kesit_{tag}(k, &b, false);")
                    kod.append("    return b.data;")
                    kod.append("}")

                    kod.append(f"static inline void p_yazdir_kesit_{tag}(p_kesit_{tag} k) {{")
                    kod.append(f"    fputs(p_metin_kesit_{tag}(k), stdout);")
                    kod.append("}")

                    # icinde
                    if not dbt_mi_tur(elem_tur, self.kaliplar):
                        kod.append(f"static inline bool p_icinde_kesit_{tag}({c_elem} x, p_kesit_{tag} k) {{")
                        kod.append("    for (int64_t i = 0; i < k.uzunluk; i++) {")
                        if elem_tur == "metin":
                            kod.append("        if (strcmp(k.veri[i], x) == 0) return true;")
                        else:
                            kod.append("        if (k.veri[i] == x) return true;")
                        kod.append("    }")
                        kod.append("    return false;")
                        kod.append("}")
                    if tag == "karakter":
                        kod.append("static inline p_kesit_karakter p_dizi_to_kesit_karakter(p_dizi_karakter d) {")
                        kod.append("    if (d.uzunluk <= 0 || !d.veri) return (p_kesit_karakter){ NULL, 0 };")
                        kod.append("    uint32_t *new_buf = (uint32_t*)p_arena_alloc(d.uzunluk * sizeof(uint32_t));")
                        kod.append("    memcpy(new_buf, d.veri, d.uzunluk * sizeof(uint32_t));")
                        kod.append("    return (p_kesit_karakter){ new_buf, d.uzunluk };")
                        kod.append("}")
                        kod.append("static inline p_kesit_karakter p_dizi_dilim_karakter(p_dizi_karakter d, bool has_bas, int64_t bas, bool has_bit, int64_t bit, int satir, int sutun) {")
                        kod.append("    int64_t act_start, act_len;")
                        kod.append("    p_dilim_hesapla(d.uzunluk, has_bas, bas, has_bit, bit, &act_start, &act_len, satir, sutun);")
                        kod.append("    if (act_len <= 0) return (p_kesit_karakter){ NULL, 0 };")
                        kod.append("    uint32_t *new_buf = (uint32_t*)p_arena_alloc(act_len * sizeof(uint32_t));")
                        kod.append("    memcpy(new_buf, d.veri + act_start, act_len * sizeof(uint32_t));")
                        kod.append("    return (p_kesit_karakter){ new_buf, act_len };")
                        kod.append("}")
                    kod.append("")

                elif k.endswith(" dizisi"):
                    elem_tur = k[:-7].strip()
                    tag = tur_etiketi(elem_tur)
                    c_elem = tur_c_karsiligi(elem_tur)
                    c_elem_tag = tur_etiketi(elem_tur)

                    kod.append(f"typedef struct {{")
                    kod.append(f"    {c_elem} *veri;")
                    kod.append("    int64_t uzunluk;")
                    kod.append("    int64_t kapasite;")
                    kod.append(f"}} p_dizi_{tag};")

                    # get
                    kod.append(f"static inline {c_elem} p_dizi_get_{tag}(p_dizi_{tag} d, int64_t idx, int satir, int sutun) {{")
                    kod.append("    int64_t u = d.uzunluk;")
                    kod.append("    if (idx < -u || idx >= u) p_tuzak_indeks_sinir(idx, u, satir, sutun);")
                    kod.append("    int64_t py_idx = idx >= 0 ? idx : (idx + u);")
                    kod.append("    return d.veri[py_idx];")
                    kod.append("}")

                    # ref
                    kod.append(f"static inline {c_elem}* p_dizi_ref_{tag}(p_dizi_{tag} *d, int64_t idx, int satir, int sutun, bool is_write) {{")
                    kod.append("    int64_t u = d->uzunluk;")
                    kod.append("    if (idx < -u || idx >= u) {")
                    kod.append("        if (is_write) p_tuzak_liste_boyutu_asildi(idx, u, satir, sutun);")
                    kod.append("        else p_tuzak_indeks_sinir(idx, u, satir, sutun);")
                    kod.append("    }")
                    kod.append("    int64_t py_idx = idx >= 0 ? idx : (idx + u);")
                    kod.append("    return &d->veri[py_idx];")
                    kod.append("}")
                    kod.append(f"static inline {c_elem} p_dizi_get_uzaklik_{tag}(p_dizi_{tag} d, int64_t off, int satir, int sutun) {{")
                    kod.append("    if (off < 0 || off >= d.uzunluk) p_tuzak_uzaklik(off, d.uzunluk, satir, sutun);")
                    kod.append("    return d.veri[off];")
                    kod.append("}")
                    kod.append(f"static inline {c_elem}* p_dizi_ref_uzaklik_{tag}(p_dizi_{tag} *d, int64_t off, int satir, int sutun) {{")
                    kod.append("    if (off < 0 || off >= d->uzunluk) p_tuzak_uzaklik(off, d->uzunluk, satir, sutun);")
                    kod.append("    return &d->veri[off];")
                    kod.append("}")

                    # ekle
                    kod.append(f"static inline void p_dizi_ekle_{tag}(p_dizi_{tag} *d, {c_elem} x) {{")
                    kod.append("    if (d->uzunluk >= d->kapasite) {")
                    kod.append("        int64_t new_cap = d->kapasite == 0 ? 4 : d->kapasite * 2;")
                    kod.append(f"        {c_elem} *new_veri = ({c_elem}*)p_arena_alloc(new_cap * sizeof({c_elem}));")
                    kod.append(f"        if (d->uzunluk > 0 && d->veri) memcpy(new_veri, d->veri, d->uzunluk * sizeof({c_elem}));")
                    kod.append("        d->veri = new_veri;")
                    kod.append("        d->kapasite = new_cap;")
                    kod.append("    }")
                    kod.append("    d->veri[d->uzunluk++] = x;")
                    kod.append("}")

                    # ekli
                    kod.append(f"static inline p_dizi_{tag} p_dizi_ekli_{tag}(p_dizi_{tag} d, {c_elem} x) {{")
                    kod.append("    int64_t new_len = d.uzunluk + 1;")
                    kod.append(f"    {c_elem} *new_veri = ({c_elem}*)p_arena_alloc(new_len * sizeof({c_elem}));")
                    kod.append(f"    if (d.uzunluk > 0 && d.veri) memcpy(new_veri, d.veri, d.uzunluk * sizeof({c_elem}));")
                    kod.append("    new_veri[d.uzunluk] = x;")
                    kod.append(f"    return (p_dizi_{tag}){{ new_veri, new_len, new_len }};")
                    kod.append("}")

                    # çıkar
                    kod.append(f"static inline {c_elem} p_dizi_cikar_{tag}(p_dizi_{tag} *d, int64_t idx, int satir, int sutun) {{")
                    kod.append("    int64_t u = d->uzunluk;")
                    kod.append("    if (idx < -u || idx >= u) {")
                    kod.append('        char msg[128], ipucu[256];')
                    kod.append('        snprintf(msg, sizeof(msg), "Geçersiz dizi indeksi: %lld", (long long)idx);')
                    kod.append('        if (u == 0) snprintf(ipucu, sizeof(ipucu), "Dizi boş, hiç eleman yok.");')
                    kod.append('        else snprintf(ipucu, sizeof(ipucu), "Uzunluk %lld; geçerli indeksler 0 ile %lld arası (sondan: -1 ile -%lld).", (long long)u, (long long)(u - 1), (long long)u);')
                    kod.append('        p_tuzak_blok("Çalışma Zamanı Hatası", msg, satir, sutun, ipucu);')
                    kod.append("    }")
                    kod.append("    int64_t py_idx = idx >= 0 ? idx : (idx + u);")
                    kod.append(f"    {c_elem} removed = d->veri[py_idx];")
                    kod.append("    for (int64_t i = py_idx; i + 1 < d->uzunluk; i++) {")
                    kod.append("        d->veri[i] = d->veri[i + 1];")
                    kod.append("    }")
                    kod.append("    d->uzunluk--;")
                    kod.append("    return removed;")
                    kod.append("}")

                    # dilim (D1: kopya üretir!)
                    kod.append(f"static inline p_kesit_{c_elem_tag} p_dizi_dilim_{tag}(p_dizi_{tag} d, bool has_bas, int64_t bas, bool has_bit, int64_t bit, int satir, int sutun) {{")
                    kod.append("    int64_t act_start, act_len;")
                    kod.append("    p_dilim_hesapla(d.uzunluk, has_bas, bas, has_bit, bit, &act_start, &act_len, satir, sutun);")
                    kod.append(f"    if (act_len <= 0) return (p_kesit_{c_elem_tag}){{ NULL, 0 }};")
                    kod.append(f"    {c_elem} *new_buf = ({c_elem}*)p_arena_alloc(act_len * sizeof({c_elem}));")
                    kod.append(f"    memcpy(new_buf, d.veri + act_start, act_len * sizeof({c_elem}));")
                    kod.append(f"    return (p_kesit_{c_elem_tag}){{ new_buf, act_len }};")
                    kod.append("}")

                    # T dizisi -> kesit T kopyası
                    kod.append(f"static inline p_kesit_{tag} p_dizi_to_kesit_{tag}(p_dizi_{tag} d) {{")
                    kod.append(f"    if (d.uzunluk <= 0 || !d.veri) return (p_kesit_{tag}){{ NULL, 0 }};")
                    kod.append(f"    {c_elem} *new_buf = ({c_elem}*)p_arena_alloc(d.uzunluk * sizeof({c_elem}));")
                    kod.append(f"    memcpy(new_buf, d.veri, d.uzunluk * sizeof({c_elem}));")
                    kod.append(f"    return (p_kesit_{tag}){{ new_buf, d.uzunluk }};")
                    kod.append("}")

                    # kopya
                    kod.append(f"static inline p_dizi_{tag} p_dizi_kopya_{tag}(p_dizi_{tag} d) {{")
                    kod.append(f"    if (d.uzunluk == 0) return (p_dizi_{tag}){{ NULL, 0, 0 }};")
                    kod.append(f"    {c_elem} *new_veri = ({c_elem}*)p_arena_alloc(d.uzunluk * sizeof({c_elem}));")
                    elem_kopya = self._c_kopya_ifadesi("d.veri[i]", elem_tur)
                    if elem_kopya != "d.veri[i]":
                        kod.append(f"    for (int64_t i = 0; i < d.uzunluk; i++) new_veri[i] = {elem_kopya};")
                    else:
                        kod.append(f"    memcpy(new_veri, d.veri, d.uzunluk * sizeof({c_elem}));")
                    kod.append(f"    return (p_dizi_{tag}){{ new_veri, d.uzunluk, d.uzunluk }};")
                    kod.append("}")

                    # temsil ve yazdırma
                    kod.append(f"static inline void p_temsil_dizi_{tag}(p_dizi_{tag} d, p_buf *b, bool in_c) {{")
                    kod.append("    (void)in_c;")
                    kod.append("    p_buf_putc(b, '[');")
                    kod.append("    for (int64_t i = 0; i < d.uzunluk; i++) {")
                    kod.append('        if (i > 0) p_buf_puts(b, ", ");')
                    kod.append(f"        p_temsil_{c_elem_tag}(d.veri[i], b, true);")
                    kod.append("    }")
                    kod.append("    p_buf_putc(b, ']');")
                    kod.append("}")

                    kod.append(f"static inline const char* p_metin_dizi_{tag}(p_dizi_{tag} d) {{")
                    kod.append("    p_buf b; p_buf_init(&b);")
                    kod.append(f"    p_temsil_dizi_{tag}(d, &b, false);")
                    kod.append("    return b.data;")
                    kod.append("}")

                    kod.append(f"static inline void p_yazdir_dizi_{tag}(p_dizi_{tag} d) {{")
                    kod.append(f"    fputs(p_metin_dizi_{tag}(d), stdout);")
                    kod.append("}")

                    # icinde
                    if not dbt_mi_tur(elem_tur, self.kaliplar):
                        kod.append(f"static inline bool p_icinde_dizi_{tag}({c_elem} x, p_dizi_{tag} d) {{")
                        kod.append("    for (int64_t i = 0; i < d.uzunluk; i++) {")
                        if elem_tur == "metin":
                            kod.append("        if (strcmp(d.veri[i], x) == 0) return true;")
                        else:
                            kod.append("        if (d.veri[i] == x) return true;")
                        kod.append("    }")
                        kod.append("    return false;")
                        kod.append("}")
                    kod.append("")

                elif m := re.match(r"^(\d+)\s+(.+)$", k):
                    N = m.group(1)
                    elem_tur = m.group(2).strip()
                    tag = tur_etiketi(elem_tur)
                    c_elem = tur_c_karsiligi(elem_tur)
                    c_elem_tag = tur_etiketi(elem_tur)

                    kod.append(f"typedef struct {{")
                    kod.append(f"    {c_elem} e[{N}];")
                    kod.append(f"}} p_arr_{N}_{tag};")

                    # get
                    kod.append(f"static inline {c_elem} p_arr_get_{N}_{tag}(p_arr_{N}_{tag} a, int64_t idx, int satir, int sutun) {{")
                    kod.append(f"    int64_t u = (int64_t){N};")
                    kod.append("    if (idx < -u || idx >= u) p_tuzak_indeks_sinir(idx, u, satir, sutun);")
                    kod.append("    int64_t py_idx = idx >= 0 ? idx : (idx + u);")
                    kod.append("    return a.e[py_idx];")
                    kod.append("}")

                    # ref
                    kod.append(f"static inline {c_elem}* p_arr_ref_{N}_{tag}(p_arr_{N}_{tag} *a, int64_t idx, int satir, int sutun, bool is_write) {{")
                    kod.append(f"    int64_t u = (int64_t){N};")
                    kod.append("    if (idx < -u || idx >= u) {")
                    kod.append("        if (is_write) p_tuzak_liste_boyutu_asildi(idx, u, satir, sutun);")
                    kod.append("        else p_tuzak_indeks_sinir(idx, u, satir, sutun);")
                    kod.append("    }")
                    kod.append("    int64_t py_idx = idx >= 0 ? idx : (idx + u);")
                    kod.append("    return &a->e[py_idx];")
                    kod.append("}")
                    kod.append(f"static inline {c_elem} p_arr_get_uzaklik_{N}_{tag}(p_arr_{N}_{tag} a, int64_t off, int satir, int sutun) {{")
                    kod.append(f"    if (off < 0 || off >= (int64_t){N}) p_tuzak_uzaklik(off, (int64_t){N}, satir, sutun);")
                    kod.append("    return a.e[off];")
                    kod.append("}")
                    kod.append(f"static inline {c_elem}* p_arr_ref_uzaklik_{N}_{tag}(p_arr_{N}_{tag} *a, int64_t off, int satir, int sutun) {{")
                    kod.append(f"    if (off < 0 || off >= (int64_t){N}) p_tuzak_uzaklik(off, (int64_t){N}, satir, sutun);")
                    kod.append("    return &a->e[off];")
                    kod.append("}")

                    # dilim (D1: kopya üretir, yığıt işaret etmez!)
                    kod.append(f"static inline p_kesit_{c_elem_tag} p_arr_dilim_{N}_{tag}(const p_arr_{N}_{tag} *a, bool has_bas, int64_t bas, bool has_bit, int64_t bit, int satir, int sutun) {{")
                    kod.append("    int64_t act_start, act_len;")
                    kod.append(f"    p_dilim_hesapla((int64_t){N}, has_bas, bas, has_bit, bit, &act_start, &act_len, satir, sutun);")
                    kod.append(f"    if (act_len <= 0) return (p_kesit_{c_elem_tag}){{ NULL, 0 }};")
                    kod.append(f"    {c_elem} *new_buf = ({c_elem}*)p_arena_alloc(act_len * sizeof({c_elem}));")
                    kod.append(f"    memcpy(new_buf, a->e + act_start, act_len * sizeof({c_elem}));")
                    kod.append(f"    return (p_kesit_{c_elem_tag}){{ new_buf, act_len }};")
                    kod.append("}")

                    # N T -> kesit T kopyası
                    kod.append(f"static inline p_kesit_{tag} p_arr_to_kesit_{N}_{tag}(p_arr_{N}_{tag} a) {{")
                    kod.append(f"    if ((int64_t){N} <= 0) return (p_kesit_{tag}){{ NULL, 0 }};")
                    kod.append(f"    {c_elem} *new_buf = ({c_elem}*)p_arena_alloc({N} * sizeof({c_elem}));")
                    kod.append(f"    memcpy(new_buf, a.e, {N} * sizeof({c_elem}));")
                    kod.append(f"    return (p_kesit_{tag}){{ new_buf, (int64_t){N} }};")
                    kod.append("}")

                    # kopya
                    kod.append(f"static inline p_arr_{N}_{tag} p_arr_kopya_{N}_{tag}(p_arr_{N}_{tag} a) {{")
                    kod.append(f"    p_arr_{N}_{tag} res;")
                    elem_kopya = self._c_kopya_ifadesi("a.e[i]", elem_tur)
                    if elem_kopya != "a.e[i]":
                        kod.append(f"    for (int64_t i = 0; i < (int64_t){N}; i++) res.e[i] = {elem_kopya};")
                    else:
                        kod.append(f"    memcpy(res.e, a.e, sizeof(res.e));")
                    kod.append("    return res;")
                    kod.append("}")

                    # temsil ve yazdırma
                    kod.append(f"static inline void p_temsil_arr_{N}_{tag}(p_arr_{N}_{tag} a, p_buf *b, bool in_c) {{")
                    kod.append("    (void)in_c;")
                    kod.append("    p_buf_putc(b, '[');")
                    kod.append(f"    for (int64_t i = 0; i < (int64_t){N}; i++) {{")
                    kod.append('        if (i > 0) p_buf_puts(b, ", ");')
                    kod.append(f"        p_temsil_{c_elem_tag}(a.e[i], b, true);")
                    kod.append("    }")
                    kod.append("    p_buf_putc(b, ']');")
                    kod.append("}")

                    kod.append(f"static inline const char* p_metin_arr_{N}_{tag}(p_arr_{N}_{tag} a) {{")
                    kod.append("    p_buf b; p_buf_init(&b);")
                    kod.append(f"    p_temsil_arr_{N}_{tag}(a, &b, false);")
                    kod.append("    return b.data;")
                    kod.append("}")

                    kod.append(f"static inline void p_yazdir_arr_{N}_{tag}(p_arr_{N}_{tag} a) {{")
                    kod.append(f"    fputs(p_metin_arr_{N}_{tag}(a), stdout);")
                    kod.append("}")

                    # icinde
                    if not dbt_mi_tur(elem_tur, self.kaliplar):
                        kod.append(f"static inline bool p_icinde_arr_{N}_{tag}({c_elem} x, p_arr_{N}_{tag} a) {{")
                        kod.append(f"    for (int64_t i = 0; i < (int64_t){N}; i++) {{")
                        if elem_tur == "metin":
                            kod.append("        if (strcmp(a.e[i], x) == 0) return true;")
                        else:
                            kod.append("        if (a.e[i] == x) return true;")
                        kod.append("    }")
                        kod.append("    return false;")
                        kod.append("}")
                    kod.append("")

                elif sonuc_p := sonuc_turlerini_ayir(k):
                    t_tur, h_tur = sonuc_p
                    s_tag = tur_etiketi(k)
                    c_t = tur_c_karsiligi(t_tur)
                    c_h = tur_c_karsiligi(h_tur)
                    t_tag = tur_etiketi(t_tur)
                    h_tag = tur_etiketi(h_tur)

                    kod.append("typedef struct {")
                    kod.append("    bool basarili;")
                    kod.append(f"    {c_t} deger;")
                    kod.append(f"    {c_h} hata;")
                    kod.append(f"}} p_{s_tag};")

                    kod.append(f"static inline p_{s_tag} p_tamam_{s_tag}({c_t} v) {{")
                    kod.append(f"    p_{s_tag} r; memset(&r, 0, sizeof(r));")
                    kod.append("    r.basarili = true; r.deger = v; return r;")
                    kod.append("}")

                    kod.append(f"static inline p_{s_tag} p_hata_{s_tag}({c_h} h) {{")
                    kod.append(f"    p_{s_tag} r; memset(&r, 0, sizeof(r));")
                    kod.append("    r.basarili = false; r.hata = h; return r;")
                    kod.append("}")

                    kod.append(f"static inline p_{s_tag} p_kopya_{s_tag}(p_{s_tag} s) {{")
                    kod.append("    if (s.basarili) {")
                    kod.append(f"        s.deger = {self._c_kopya_ifadesi('s.deger', t_tur)};")
                    kod.append("    } else {")
                    kod.append(f"        s.hata = {self._c_kopya_ifadesi('s.hata', h_tur)};")
                    kod.append("    }")
                    kod.append("    return s;")
                    kod.append("}")

                    kod.append(f"static inline void p_temsil_{s_tag}(p_{s_tag} s, p_buf *b, bool in_c) {{")
                    kod.append("    (void)in_c;")
                    kod.append("    if (s.basarili) {")
                    kod.append('        p_buf_puts(b, "Tamam(");')
                    kod.append(f"        p_temsil_{t_tag}(s.deger, b, false);")
                    kod.append("    } else {")
                    kod.append('        p_buf_puts(b, "Hata(");')
                    kod.append(f"        p_temsil_{h_tag}(s.hata, b, false);")
                    kod.append("    }")
                    kod.append("    p_buf_putc(b, ')');")
                    kod.append("}")

                    kod.append(f"static inline const char* p_metin_{s_tag}(p_{s_tag} s) {{")
                    kod.append("    p_buf b; p_buf_init(&b);")
                    kod.append(f"    p_temsil_{s_tag}(s, &b, false);")
                    kod.append("    return b.data;")
                    kod.append("}")

                    kod.append(f"static inline void p_yazdir_{s_tag}(p_{s_tag} s) {{")
                    kod.append(f"    fputs(p_metin_{s_tag}(s), stdout);")
                    kod.append("}")
                    kod.append("")

        # Küresel Değişken Tanımları
        if self.kuresel_degiskenler:
            kod.append("/* Küresel Değişkenler */")
            for ad, c_tur, _d, mk, acik_mi in self.kuresel_degiskenler:
                c_ad = self._sembol_c_adi(ad, mk)
                if mk is not None and acik_mi:
                    kod.append(f"{c_tur} {c_ad};")
                else:
                    kod.append(f"static __attribute__((unused)) {c_tur} {c_ad};")
            kod.append("")

        # Kalıp Metot İleri Bildirimleri
        if self.kaliplar:
            kod.append("/* Kalıp Metot İleri Bildirimleri */")
            for k_ad, kal in self.kaliplar.items():
                c_kad = c_ad_parcasi(k_ad)
                for m in kal.metotlar:
                    c_donus = tur_c_karsiligi(self._islev_donus_tur_str(m), m)
                    is_mut = m.ad in self.kalip_degistiren_metotlar.get(k_ad, set())
                    bu_const = "" if is_mut else "const "
                    param_strs = [f"{bu_const}p_kalip_{c_kad} *p_bu"]
                    p_degisir = getattr(m, "parametre_degisir", {}) or {}
                    for p_ad in m.parametreler:
                        if p_ad in ("bu", "kendisi"):
                            continue
                        tur_str = self._islev_param_tur_str(m, p_ad)
                        if p_degisir.get(p_ad, False):
                            c_ptur = f"{tur_c_karsiligi(tur_str, m)}*"
                        elif dbt_mi_tur(tur_str, self.kaliplar):
                            c_ptur = f"const {tur_c_karsiligi(tur_str, m)}*"
                        else:
                            c_ptur = tur_c_karsiligi(tur_str, m)
                        param_strs.append(f"{c_ptur} {c_ad_donustur(p_ad)}")
                    p_m_ad = c_ad_parcasi(m.ad)
                    kod.append(f"static __attribute__((unused)) {c_donus} p_kalip_{c_kad}_{p_m_ad}({', '.join(param_strs)});")
            kod.append("")

        # İşlev İleri Bildirimleri
        if self.islevler:
            kod.append("/* İşlev İleri Bildirimleri */")
            for islev, mod in self.islevler:
                mk = mod.kimlik if mod is not None else None
                c_donus, params, _, c_fn_ad = self.islev_imzalari[(mk, islev.ad)]
                param_strs = [f"{p_tur} {c_ad_donustur(p_ad)}" for p_ad, p_tur, _, _, _ in params]
                p_c = ", ".join(param_strs) if param_strs else "void"
                acik_mi = bool(getattr(islev, "acik", False)) if mk else False
                if acik_mi:
                    kod.append(f"{c_donus} {c_fn_ad}({p_c});")
                else:
                    kod.append(f"static __attribute__((unused)) {c_donus} {c_fn_ad}({p_c});")
            kod.append("")

        # Kalıp Metot Gövdeleri
        if self.kaliplar:
            kod.append("/* Kalıp Metot Tanımları */")
            for k_ad, kal in self.kaliplar.items():
                eski_mod = self._aktif_modul
                self._aktif_modul = self.kalip_modulleri.get(k_ad)
                for m in kal.metotlar:
                    kod.append(self._metot_uret(k_ad, m))
                    kod.append("")
                self._aktif_modul = eski_mod

        # İşlev Gövdeleri
        if self.islevler:
            kod.append("/* İşlev Tanımları */")
            for islev, mod in self.islevler:
                eski_mod = self._aktif_modul
                self._aktif_modul = mod
                kod.append(self._islev_uret(islev, mod))
                kod.append("")
                self._aktif_modul = eski_mod

        # Modül Başlatma İşlevleri (Topolojik Sırada, Her Biri Bir Kez)
        if self._yuklenen_moduller:
            kod.append("/* Modül Başlatma İşlevleri */")
            for mod in self._yuklenen_moduller:
                eski_mod = self._aktif_modul
                self._aktif_modul = mod
                init_fn = f"pm_{c_ad_parcasi(mod.kimlik)}__init"
                kod.append(f"static void {init_fn}(void) {{")
                self._raii_kapsamlar.append({"tur": "islev", "ogeler": []})
                m_deyimler = mod.ast.deyimler if isinstance(mod.ast, ProgramDugumu) else [mod.ast]
                for md in m_deyimler:
                    if isinstance(md, (IslevTanimDugumu, KalipTanimDugumu, KullanDugumu)):
                        continue
                    satir_kodu = self._deyim_uret(md, girinti="    ", kuresel_mi=True)
                    if satir_kodu:
                        kod.append(satir_kodu)
                m_cerceve = self._raii_kapsamlar.pop()
                kod.extend(self._raii_temizlik_satirlari(m_cerceve["ogeler"], "    "))
                kod.append("}")
                kod.append("")
                self._aktif_modul = eski_mod

        # main() Giriş Noktası
        self._aktif_modul = None
        kod.append("/* Program Ana Giriş Noktası */")
        kod.append("int main(void) {")
        kod.append("    atexit(p_arena_free_all);")
        for mod in self._yuklenen_moduller:
            kod.append(f"    pm_{c_ad_parcasi(mod.kimlik)}__init();")
        self._raii_kapsamlar.append({"tur": "islev", "ogeler": []})
        deyimler = ast.deyimler if isinstance(ast, ProgramDugumu) else [ast]
        for d in deyimler:
            if isinstance(d, (IslevTanimDugumu, KalipTanimDugumu, KullanDugumu)):
                continue
            satir_kodu = self._deyim_uret(d, girinti="    ", kuresel_mi=True)
            if satir_kodu:
                kod.append(satir_kodu)
        ana_cerceve = self._raii_kapsamlar.pop()
        kod.extend(self._raii_temizlik_satirlari(ana_cerceve["ogeler"], "    "))
        kod.append("    return 0;")
        kod.append("}")
        kod.append("")

        return "\n".join(kod)

    def _c_kopya_ifadesi(self, expr, tur_str):
        """DBT, belki DBT veya Sonuç türünde derin kopya C ifadesi üretir; skalerlerde expr'i aynen döner."""
        k = kanonik_tur(tur_str)
        if k == "Bölge":
            return expr
        if sonuc_turlerini_ayir(k) is not None:
            return f"p_kopya_{tur_etiketi(k)}({expr})"
        if sozluk_p := sozluk_turlerini_ayir(k):
            soz_ek = f"{tur_etiketi(sozluk_p[0])}__{tur_etiketi(sozluk_p[1])}"
            return f"p_sozluk_kopya_{soz_ek}({expr})"
        if k.startswith("belki "):
            alt = k[6:].strip()
            if self._c_kopya_ifadesi("__x__", alt) != "__x__":
                return f"p_belki_kopya_{tur_etiketi(alt)}({expr})"
            return expr
        if k in self.kaliplar:
            return f"p_kalip_kopya_{c_ad_parcasi(k)}({expr})"
        if k.endswith(" dizisi"):
            return f"p_dizi_kopya_{tur_etiketi(k[:-7].strip())}({expr})"
        if m := re.match(r"^(\d+)\s+(.+)$", k):
            return f"p_arr_kopya_{m.group(1)}_{tur_etiketi(m.group(2).strip())}({expr})"
        return expr

    def _metot_uret(self, kalip_ad, metot):
        c_kad = c_ad_parcasi(kalip_ad)
        p_m_ad = c_ad_parcasi(metot.ad)
        donus_str = self._islev_donus_tur_str(metot)
        c_donus = tur_c_karsiligi(donus_str, metot)
        self._aktif_islev_donus = c_donus
        self._aktif_islev_donus_petek = donus_str
        self._aktif_kalip = kalip_ad

        is_mut = metot.ad in self.kalip_degistiren_metotlar.get(kalip_ad, set())
        bu_const = "" if is_mut else "const "
        param_strs = [f"{bu_const}p_kalip_{c_kad} *p_bu"]
        self.isaretsel_degiskenler.add("bu")
        self.isaretsel_degiskenler.add("kendisi")

        p_degisir = getattr(metot, "parametre_degisir", {}) or {}
        local_dbt_params = set()
        yerel_adlar = {"bu", "kendisi"}
        for p_ad in metot.parametreler:
            if p_ad in ("bu", "kendisi"):
                continue
            yerel_adlar.add(p_ad)
            tur_str = self._islev_param_tur_str(metot, p_ad)
            if p_degisir.get(p_ad, False):
                c_ptur = f"{tur_c_karsiligi(tur_str, metot)}*"
                self.isaretsel_degiskenler.add(p_ad)
                local_dbt_params.add(p_ad)
            elif dbt_mi_tur(tur_str, self.kaliplar):
                c_ptur = f"const {tur_c_karsiligi(tur_str, metot)}*"
                self.isaretsel_degiskenler.add(p_ad)
                local_dbt_params.add(p_ad)
            else:
                c_ptur = tur_c_karsiligi(tur_str, metot)
            param_strs.append(f"{c_ptur} {c_ad_donustur(p_ad)}")

        baslik = f"static __attribute__((unused)) {c_donus} p_kalip_{c_kad}_{p_m_ad}({', '.join(param_strs)}) {{"

        self._yerel_kapsam_yigini.append(yerel_adlar)
        self._raii_kapsamlar.append({"tur": "islev", "ogeler": []})
        govde_kodlari = []
        for d in metot.govde:
            gk = self._deyim_uret(d, girinti="    ", kuresel_mi=False)
            if gk:
                govde_kodlari.append(gk)
        metot_cerceve = self._raii_kapsamlar.pop()
        self._yerel_kapsam_yigini.pop()
        if not metot.govde or not isinstance(metot.govde[-1], (DondurDugumu, HataDondurDugumu)):
            govde_kodlari.extend(self._raii_temizlik_satirlari(metot_cerceve["ogeler"], "    "))

        if c_donus != "void" and (not metot.govde or not isinstance(metot.govde[-1], (DondurDugumu, HataDondurDugumu))):
            if c_donus.startswith("p_belki_"):
                govde_kodlari.append(f"    return ({c_donus}){{ .var_mi = false }};")
            elif c_donus.startswith("p_"):
                govde_kodlari.append(f"    return ({c_donus}){{ 0 }};")
            else:
                govde_kodlari.append("    return 0;")

        self._aktif_islev_donus = None
        self._aktif_islev_donus_petek = None
        self._aktif_kalip = None
        self.isaretsel_degiskenler.discard("bu")
        self.isaretsel_degiskenler.discard("kendisi")
        for p_ad in local_dbt_params:
            self.isaretsel_degiskenler.discard(p_ad)

        # 'bu' kullanmayan metotta -Wextra 'unused parameter' uyarısı çıkmasın
        return baslik + "\n    (void)p_bu;\n" + "\n".join(govde_kodlari) + "\n}"

    def _islev_uret(self, islev, mod=None):
        mk = mod.kimlik if mod is not None else None
        c_donus, params, _, c_fn_ad = self.islev_imzalari[(mk, islev.ad)]
        self._aktif_islev_donus = c_donus
        self._aktif_islev_donus_petek = self._islev_donus_tur_str(islev)
        param_strs = []
        local_dbt_params = set()
        yerel_adlar = set()

        for p_ad, p_tur, is_dbt, _, is_deg in params:
            param_strs.append(f"{p_tur} {c_ad_donustur(p_ad)}")
            yerel_adlar.add(p_ad)
            if is_dbt or is_deg:
                self.isaretsel_degiskenler.add(p_ad)
                local_dbt_params.add(p_ad)

        p_c = ", ".join(param_strs) if param_strs else "void"
        acik_mi = bool(getattr(islev, "acik", False)) if mk else False
        if acik_mi:
            baslik = f"{c_donus} {c_fn_ad}({p_c}) {{"
        else:
            baslik = f"static __attribute__((unused)) {c_donus} {c_fn_ad}({p_c}) {{"

        self._yerel_kapsam_yigini.append(yerel_adlar)
        self._raii_kapsamlar.append({"tur": "islev", "ogeler": []})
        govde_kodlari = []
        for d in islev.govde:
            gk = self._deyim_uret(d, girinti="    ", kuresel_mi=False)
            if gk:
                govde_kodlari.append(gk)
        islev_cerceve = self._raii_kapsamlar.pop()
        self._yerel_kapsam_yigini.pop()
        if not islev.govde or not isinstance(islev.govde[-1], (DondurDugumu, HataDondurDugumu)):
            govde_kodlari.extend(self._raii_temizlik_satirlari(islev_cerceve["ogeler"], "    "))

        if c_donus != "void" and (not islev.govde or not isinstance(islev.govde[-1], (DondurDugumu, HataDondurDugumu))):
            if c_donus.startswith("p_belki_"):
                govde_kodlari.append(f"    return ({c_donus}){{ .var_mi = false }};")
            elif c_donus.startswith("p_"):
                govde_kodlari.append(f"    return ({c_donus}){{ 0 }};")
            else:
                govde_kodlari.append("    return 0;")

        self._aktif_islev_donus = None
        self._aktif_islev_donus_petek = None
        for p_ad in local_dbt_params:
            self.isaretsel_degiskenler.discard(p_ad)

        return baslik + "\n" + "\n".join(govde_kodlari) + "\n}"

    def _ref_uret(self, dugum, is_write=False, konum_dugumu=None):
        """Atama hedefi veya değişebilir alıcı için C işaretçi ifadesi (Type*) üretir."""
        if isinstance(dugum, AdliArgumanDugumu):
            dugum = dugum.deger
        if isinstance(dugum, DegiskenDugumu):
            if dugum.ad in ("bu", "kendisi") and dugum.ad in self.isaretsel_degiskenler:
                return "p_bu"
            c_ad = self._degisken_c_adi(dugum.ad)
            if dugum.ad in self.isaretsel_degiskenler:
                return c_ad
            return f"(&{c_ad})"

        if isinstance(dugum, NitelikErisimDugumu):
            mu = self._modul_uye_bilgisi(dugum)
            if mu is not None:
                return f"(&{self._sembol_c_adi(mu[1], mu[0].kimlik)})"
            base_ref = self._ref_uret(dugum.hedef, is_write=is_write)
            c_nit = c_ad_donustur(dugum.nitelik)
            return f"(&(({base_ref})->{c_nit}))"

        if isinstance(dugum, IndeksErisimDugumu):
            base_ref = self._ref_uret(dugum.hedef, is_write=is_write)
            idx_kodu = self._ifade_uret(dugum.indeks)
            h_tur = kanonik_tur(getattr(dugum.hedef, "statik_tur", ""))
            kd = konum_dugumu or dugum
            sat = getattr(kd, "satir", getattr(dugum, "satir", 0))
            sut = getattr(kd, "sutun", getattr(dugum, "sutun", 0))
            wr = 1 if is_write else 0
            uzaklik_mi = bool(getattr(dugum, "uzaklik_mi", False))

            if sozluk_p := sozluk_turlerini_ayir(h_tur):
                k_tur, v_tur = sozluk_p
                soz_ek = f"{tur_etiketi(k_tur)}__{tur_etiketi(v_tur)}"
                fn = f"p_sozluk_ref_var_{soz_ek}" if is_write else f"p_sozluk_cref_var_{soz_ek}"
                return f"{fn}({base_ref}, {idx_kodu}, {sat}, {sut})"
            elif m := re.match(r"^(\d+)\s+(.+)$", h_tur):
                N = m.group(1)
                elem_tag = tur_etiketi(m.group(2).strip())
                if uzaklik_mi:
                    return f"p_arr_ref_uzaklik_{N}_{elem_tag}({base_ref}, (int64_t)({idx_kodu}), {sat}, {sut})"
                return f"p_arr_ref_{N}_{elem_tag}({base_ref}, (int64_t)({idx_kodu}), {sat}, {sut}, {wr})"
            elif h_tur.endswith(" dizisi"):
                elem_tur = h_tur[:-7].strip()
                elem_tag = tur_etiketi(elem_tur)
                if uzaklik_mi:
                    return f"p_dizi_ref_uzaklik_{elem_tag}({base_ref}, (int64_t)({idx_kodu}), {sat}, {sut})"
                return f"p_dizi_ref_{elem_tag}({base_ref}, (int64_t)({idx_kodu}), {sat}, {sut}, {wr})"
            elif h_tur == "karakter dizisi":
                if uzaklik_mi:
                    return f"p_dizi_ref_uzaklik_karakter({base_ref}, (int64_t)({idx_kodu}), {sat}, {sut})"
                return f"p_dizi_ref_karakter({base_ref}, (int64_t)({idx_kodu}), {sat}, {sut}, {wr})"

        raise PetekHatasi(f"C arka ucunda henüz desteklenmiyor: geçersiz sol taraf ({type(dugum).__name__})", satir=getattr(dugum, "satir", 0), sutun=getattr(dugum, "sutun", 0))

    def _dbt_arg_gecir(self, dugum, tur_str):
        """DBT argümanını const X* işaretçisi olarak geçirir (C11 blok ömrü garantili)."""
        if isinstance(dugum, AdliArgumanDugumu):
            dugum = dugum.deger
        c_tur = tur_c_karsiligi(tur_str, dugum)
        if getattr(dugum, "ortuk_donusum", None) or self._sikisik_kalip_erisim_mi(dugum):
            val = self._ifade_uret(dugum)
            return f"(&(({c_tur}[]){{ {val} }}[0]))"
        if isinstance(dugum, DegiskenDugumu):
            if dugum.ad in ("bu", "kendisi") and dugum.ad in self.isaretsel_degiskenler:
                return "p_bu"
            c_ad = self._degisken_c_adi(dugum.ad)
            if dugum.ad in self.isaretsel_degiskenler:
                return c_ad
            return f"(&{c_ad})"
        elif isinstance(dugum, (NitelikErisimDugumu, IndeksErisimDugumu)):
            if self._adreslenebilir_mi(dugum):
                return self._ref_uret(dugum, is_write=False)
            val = self._ifade_uret(dugum)
            return f"(&(({c_tur}[]){{ {val} }}[0]))"
        else:
            val = self._ifade_uret(dugum)
            return f"(&(({c_tur}[]){{ {val} }}[0]))"

    def _deyim_uret(self, dugum, girinti="    ", kuresel_mi=False):
        if dugum is None or isinstance(dugum, KullanDugumu):
            return ""

        yorum = f"{girinti}/* satır {dugum.satir} */\n"

        if isinstance(dugum, DegiskenTanimDugumu):
            tur_str = self._degisken_tanim_tur_str(dugum)
            c_tur = tur_c_karsiligi(tur_str, dugum)
            if dugum.deger is None:
                if c_tur.startswith("p_belki_"):
                    deger_kodu = f"(({c_tur}){{ .var_mi = false }})"
                elif c_tur.startswith("p_"):
                    deger_kodu = f"(({c_tur}){{ 0 }})"
                else:
                    deger_kodu = "0"
            else:
                deger_kodu = self._ifade_uret(dugum.deger)
            if kuresel_mi:
                c_ad = self._sembol_c_adi(dugum.ad, self._aktif_modul_kimlik())
                self._raii_kaydet(dugum.ad, c_ad, tur_str, suresince=False)
                return f"{yorum}{girinti}{c_ad} = {deger_kodu};"
            else:
                c_ad = c_ad_donustur(dugum.ad)
                if self._yerel_kapsam_yigini:
                    self._yerel_kapsam_yigini[-1].add(dugum.ad)
                self._raii_kaydet(dugum.ad, c_ad, tur_str, suresince=False)
                return f"{yorum}{girinti}{c_tur} {c_ad} = {deger_kodu};"

        if isinstance(dugum, SuresinceDugumu):
            kaynak_tur = kanonik_tur(getattr(dugum, "kaynak_turu", None) or getattr(dugum.kaynak, "statik_tur", ""))
            c_tur = tur_c_karsiligi(kaynak_tur, dugum)
            c_ad = c_ad_donustur(dugum.ad)
            kaynak_kodu = self._ifade_uret(dugum.kaynak)
            kodlar = [
                f"{yorum}{girinti}{{",
                f"{girinti}    {c_tur} {c_ad} = {kaynak_kodu};",
                f"{girinti}    (void){c_ad};",
            ]
            self._yerel_kapsam_yigini.append({dugum.ad})
            self._raii_kapsamlar.append({"tur": "blok", "ogeler": []})
            self._raii_kaydet(dugum.ad, c_ad, kaynak_tur, suresince=True)
            for sub_d in dugum.govde:
                gk = self._deyim_uret(sub_d, girinti + "    ", kuresel_mi=False)
                if gk:
                    kodlar.append(gk)
            cerceve = self._raii_kapsamlar.pop()
            self._yerel_kapsam_yigini.pop()
            if not dugum.govde or not isinstance(dugum.govde[-1], (DondurDugumu, HataDondurDugumu, KirDugumu, DevamDugumu)):
                kodlar.extend(self._raii_temizlik_satirlari(cerceve["ogeler"], girinti + "    "))
            kodlar.append(f"{girinti}}}")
            return "\n".join(kodlar)

        if isinstance(dugum, AtamaDugumu):
            h_sat = getattr(dugum.hedef, "satir", dugum.satir)
            h_sut = getattr(dugum.hedef, "sutun", dugum.sutun)
            op_map = {
                "+=": "topla", "-=": "cikar", "*=": "carp",
                "//=": "taban_bol", "%=": "taban_kalan", "^=": "us", "/=": "bol"
            }

            if isinstance(dugum.hedef, IndeksErisimDugumu):
                h_tur = kanonik_tur(getattr(dugum.hedef.hedef, "statik_tur", ""))
                sat = dugum.satir
                sut = dugum.sutun
                tur_str = getattr(dugum.hedef, "statik_tur", "tam64")
                k_tur_hedef = kanonik_tur(tur_str)
                tur = tur_etiketi(tur_str)
                uzaklik_mi = bool(getattr(dugum.hedef, "uzaklik_mi", False))
                if dugum.islec == "/=" and (tur in SISTEM_TAMSAYI_TURLERI or tur in ("tam8", "tam16", "tam32", "tam64", "dogal8", "dogal16", "dogal32", "dogal64", "boyut")):
                    raise PetekHatasi("Tamsayı türünde '/=' işleci desteklenmez; '//=' kullanın.", satir=dugum.satir, sutun=dugum.sutun)
                c_target_tur = tur_c_karsiligi(tur_str, dugum.hedef)
                idx_kodu = self._ifade_uret(dugum.hedef.indeks)
                val_kodu = self._ifade_uret(dugum.deger)

                if sozluk_p := sozluk_turlerini_ayir(h_tur):
                    k_tur_s, v_tur_s = sozluk_p
                    soz_ek = f"{tur_etiketi(k_tur_s)}__{tur_etiketi(v_tur_s)}"
                    c_k_s = tur_c_karsiligi(k_tur_s)
                    c_soz_t = f"p_sozluk_{soz_ek}"
                    base_ref = self._ref_uret(dugum.hedef.hedef, is_write=True)
                    kodlar = [
                        f"{yorum}{girinti}{{",
                        f"{girinti}    {c_soz_t} *_base = {base_ref};",
                        f"{girinti}    {c_k_s} _key = ({idx_kodu});",
                    ]
                    if dugum.islec == "=":
                        kodlar.append(f"{girinti}    {c_target_tur} _val = ({val_kodu});")
                        kodlar.append(f"{girinti}    p_sozluk_koy_{soz_ek}(_base, _key, _val);")
                    else:
                        kodlar.append(f"{girinti}    {c_target_tur} *_target = p_sozluk_ref_var_{soz_ek}(_base, _key, {sat}, {sut});")
                        kodlar.append(f"{girinti}    {c_target_tur} _val = ({val_kodu});")
                        if dugum.islec == "+=" and k_tur_hedef == "metin":
                            kodlar.append(f"{girinti}    *_target = p_metin_birlestir(*_target, _val);")
                        else:
                            fn_ad = op_map.get(dugum.islec)
                            if not fn_ad:
                                raise PetekHatasi(f"C arka ucunda henüz desteklenmiyor: {dugum.islec}", satir=dugum.satir, sutun=dugum.sutun)
                            fn = ("p_bol_gercek32" if tur == "gercek32" else "p_bol_gercek64") if fn_ad == "bol" else f"p_{fn_ad}_{tur}"
                            kodlar.append(f"{girinti}    *_target = {fn}(*_target, _val, {h_sat}, {h_sut});")
                    kodlar.append(f"{girinti}}}")
                    return "\n".join(kodlar)

                if m := re.match(r"^(\d+)\s+(.+)$", h_tur):
                    N = m.group(1)
                    elem_tag = tur_etiketi(m.group(2).strip())
                    ref_call = (
                        f"p_arr_ref_uzaklik_{N}_{elem_tag}(_base, _idx, {sat}, {sut})"
                        if uzaklik_mi
                        else f"p_arr_ref_{N}_{elem_tag}(_base, _idx, {sat}, {sut}, 1)"
                    )
                    c_arr_type = f"p_arr_{N}_{elem_tag}"
                    base_type = f"{c_arr_type}*"
                elif h_tur.endswith(" dizisi"):
                    elem_tur = h_tur[:-7].strip()
                    elem_tag = tur_etiketi(elem_tur)
                    ref_call = (
                        f"p_dizi_ref_uzaklik_{elem_tag}(_base, _idx, {sat}, {sut})"
                        if uzaklik_mi
                        else f"p_dizi_ref_{elem_tag}(_base, _idx, {sat}, {sut}, 1)"
                    )
                    c_arr_type = f"p_dizi_{elem_tag}"
                    base_type = f"{c_arr_type}*"
                elif h_tur == "karakter dizisi":
                    ref_call = (
                        f"p_dizi_ref_uzaklik_karakter(_base, _idx, {sat}, {sut})"
                        if uzaklik_mi
                        else f"p_dizi_ref_karakter(_base, _idx, {sat}, {sut}, 1)"
                    )
                    c_arr_type = "p_dizi_karakter"
                    base_type = "p_dizi_karakter*"
                else:
                    ref_call = "_target"
                    c_arr_type = "void"
                    base_type = "void*"

                # Sıkışık kalıp alanı içindeki diziye atama: packed member işaretçisi almadan kopyala-yaz-geri-yaz
                if self._sikisik_kalip_erisim_mi(dugum.hedef.hedef):
                    zincir = []
                    cur = dugum.hedef.hedef
                    while isinstance(cur, NitelikErisimDugumu) and self._sikisik_kalip_erisim_mi(cur):
                        zincir.append(c_ad_donustur(cur.nitelik))
                        cur = cur.hedef
                    zincir.reverse()
                    kok_tur = kanonik_tur(getattr(cur, "statik_tur", ""))
                    c_kok_tur = tur_c_karsiligi(kok_tur, cur)
                    kok_ref = self._ref_uret(cur, is_write=True)
                    eri = "_pbase->" + ".".join(zincir)
                    kodlar = [
                        f"{yorum}{girinti}{{",
                        f"{girinti}    /* Sıkışık kalıp dizi alanı: packed işaretçi almadan güvenli yazma */",
                        f"{girinti}    {c_kok_tur} *_pbase = ({c_kok_tur}*)({kok_ref});",
                        f"{girinti}    {c_arr_type} _tmp_arr = {eri};",
                        f"{girinti}    {base_type} _base = &_tmp_arr;",
                        f"{girinti}    int64_t _idx = (int64_t)({idx_kodu});",
                        f"{girinti}    {c_target_tur} *_target = {ref_call};",
                        f"{girinti}    {c_target_tur} _val = ({val_kodu});",
                    ]
                    if dugum.islec == "=":
                        kodlar.append(f"{girinti}    *_target = _val;")
                    elif dugum.islec == "+=" and k_tur_hedef == "metin":
                        kodlar.append(f"{girinti}    *_target = p_metin_birlestir(*_target, _val);")
                    else:
                        fn_ad = op_map.get(dugum.islec)
                        if not fn_ad:
                            raise PetekHatasi(f"C arka ucunda henüz desteklenmiyor: {dugum.islec}", satir=dugum.satir, sutun=dugum.sutun)
                        fn = ("p_bol_gercek32" if tur == "gercek32" else "p_bol_gercek64") if fn_ad == "bol" else f"p_{fn_ad}_{tur}"
                        kodlar.append(f"{girinti}    *_target = {fn}(*_target, _val, {h_sat}, {h_sut});")
                    kodlar.append(f"{girinti}    {eri} = _tmp_arr;")
                    kodlar.append(f"{girinti}}}")
                    return "\n".join(kodlar)

                base_ref = self._ref_uret(dugum.hedef.hedef, is_write=True)
                kodlar = [
                    f"{yorum}{girinti}{{",
                    f"{girinti}    /* D4: soldan sağa değerlendirme sırası */",
                    f"{girinti}    {base_type} _base = {base_ref};",
                    f"{girinti}    int64_t _idx = (int64_t)({idx_kodu});",
                    f"{girinti}    {c_target_tur} *_target = {ref_call};",
                    f"{girinti}    {c_target_tur} _val = ({val_kodu});",
                ]
                if dugum.islec == "=":
                    kodlar.append(f"{girinti}    *_target = _val;")
                elif dugum.islec == "+=" and k_tur_hedef == "metin":
                    kodlar.append(f"{girinti}    *_target = p_metin_birlestir(*_target, _val);")
                else:
                    fn_ad = op_map.get(dugum.islec)
                    if not fn_ad:
                        raise PetekHatasi(f"C arka ucunda henüz desteklenmiyor: {dugum.islec}", satir=dugum.satir, sutun=dugum.sutun)
                    fn = ("p_bol_gercek32" if tur == "gercek32" else "p_bol_gercek64") if fn_ad == "bol" else f"p_{fn_ad}_{tur}"
                    kodlar.append(f"{girinti}    *_target = {fn}(*_target, _val, {h_sat}, {h_sut});")
                kodlar.append(f"{girinti}}}")
                return "\n".join(kodlar)

            elif isinstance(dugum.hedef, NitelikErisimDugumu):
                tur_str = getattr(dugum.hedef, "statik_tur", "tam64")
                k_tur_hedef = kanonik_tur(tur_str)
                tur = tur_etiketi(tur_str)
                if dugum.islec == "/=" and (tur in SISTEM_TAMSAYI_TURLERI or tur in ("tam8", "tam16", "tam32", "tam64", "dogal8", "dogal16", "dogal32", "dogal64", "boyut")):
                    raise PetekHatasi("Tamsayı türünde '/=' işleci desteklenmez; '//=' kullanın.", satir=h_sat, sutun=h_sut)
                c_target_tur = tur_c_karsiligi(tur_str, dugum.hedef)
                val_kodu = self._ifade_uret(dugum.deger)

                mu = self._modul_uye_bilgisi(dugum.hedef)
                if mu is not None:
                    c_mod_ad = self._sembol_c_adi(mu[1], mu[0].kimlik)
                    if dugum.islec == "=":
                        return f"{yorum}{girinti}{c_mod_ad} = {val_kodu};"
                    if dugum.islec == "+=" and k_tur_hedef == "metin":
                        return f"{yorum}{girinti}{c_mod_ad} = p_metin_birlestir({c_mod_ad}, {val_kodu});"
                    fn_ad = op_map.get(dugum.islec)
                    if not fn_ad:
                        raise PetekHatasi(f"C arka ucunda henüz desteklenmiyor: {dugum.islec}", satir=dugum.satir, sutun=dugum.sutun)
                    fn = ("p_bol_gercek32" if tur == "gercek32" else "p_bol_gercek64") if fn_ad == "bol" else f"p_{fn_ad}_{tur}"
                    return f"{yorum}{girinti}{c_mod_ad} = {fn}({c_mod_ad}, {val_kodu}, {h_sat}, {h_sut});"

                if self._sikisik_kalip_erisim_mi(dugum.hedef):
                    zincir = []
                    cur = dugum.hedef
                    while isinstance(cur, NitelikErisimDugumu) and self._sikisik_kalip_erisim_mi(cur):
                        zincir.append(c_ad_donustur(cur.nitelik))
                        cur = cur.hedef
                    zincir.reverse()
                    kok_tur = kanonik_tur(getattr(cur, "statik_tur", ""))
                    c_kok_tur = tur_c_karsiligi(kok_tur, cur)
                    kok_ref = self._ref_uret(cur, is_write=True)
                    eri = "_base->" + ".".join(zincir)
                    kodlar = [
                        f"{yorum}{girinti}{{",
                        f"{girinti}    /* Sıkışık kalıp alan yazımı: packed işaretçi almadan güvenli erişim */",
                        f"{girinti}    {c_kok_tur} *_base = ({c_kok_tur}*)({kok_ref});",
                        f"{girinti}    {c_target_tur} _val = ({val_kodu});",
                    ]
                    if dugum.islec == "=":
                        kodlar.append(f"{girinti}    {eri} = _val;")
                    elif dugum.islec == "+=" and k_tur_hedef == "metin":
                        kodlar.append(f"{girinti}    {c_target_tur} _eski = {eri};")
                        kodlar.append(f"{girinti}    {eri} = p_metin_birlestir(_eski, _val);")
                    else:
                        fn_ad = op_map.get(dugum.islec)
                        if not fn_ad:
                            raise PetekHatasi(f"C arka ucunda henüz desteklenmiyor: {dugum.islec}", satir=dugum.satir, sutun=dugum.sutun)
                        fn = ("p_bol_gercek32" if tur == "gercek32" else "p_bol_gercek64") if fn_ad == "bol" else f"p_{fn_ad}_{tur}"
                        kodlar.append(f"{girinti}    {c_target_tur} _eski = {eri};")
                        kodlar.append(f"{girinti}    {eri} = {fn}(_eski, _val, {h_sat}, {h_sut});")
                    kodlar.append(f"{girinti}}}")
                    return "\n".join(kodlar)

                base_ref = self._ref_uret(dugum.hedef.hedef, is_write=True)
                c_nit = c_ad_donustur(dugum.hedef.nitelik)
                hedef_alici_tur = kanonik_tur(getattr(dugum.hedef.hedef, "statik_tur", ""))
                c_alici_tur = tur_c_karsiligi(hedef_alici_tur, dugum.hedef.hedef)

                kodlar = [
                    f"{yorum}{girinti}{{",
                    f"{girinti}    /* D4: soldan sağa değerlendirme sırası */",
                    f"{girinti}    {c_alici_tur} *_base = ({c_alici_tur}*)({base_ref});",
                    f"{girinti}    {c_target_tur} *_target = &(_base->{c_nit});",
                    f"{girinti}    {c_target_tur} _val = ({val_kodu});",
                ]
                if dugum.islec == "=":
                    kodlar.append(f"{girinti}    *_target = _val;")
                elif dugum.islec == "+=" and k_tur_hedef == "metin":
                    kodlar.append(f"{girinti}    *_target = p_metin_birlestir(*_target, _val);")
                else:
                    fn_ad = op_map.get(dugum.islec)
                    if not fn_ad:
                        raise PetekHatasi(f"C arka ucunda henüz desteklenmiyor: {dugum.islec}", satir=dugum.satir, sutun=dugum.sutun)
                    fn = ("p_bol_gercek32" if tur == "gercek32" else "p_bol_gercek64") if fn_ad == "bol" else f"p_{fn_ad}_{tur}"
                    kodlar.append(f"{girinti}    *_target = {fn}(*_target, _val, {h_sat}, {h_sut});")
                kodlar.append(f"{girinti}}}")
                return "\n".join(kodlar)

            elif isinstance(dugum.hedef, DegiskenDugumu):
                ad = dugum.hedef.ad
                is_bu = ad in ("bu", "kendisi") and ad in self.isaretsel_degiskenler
                c_ad = "p_bu" if is_bu else self._degisken_c_adi(ad)
                tur_str = getattr(dugum.hedef, "statik_tur", "tam64")
                k_tur_str = kanonik_tur(tur_str)
                tur = tur_etiketi(tur_str)
                if dugum.islec == "/=" and (tur in SISTEM_TAMSAYI_TURLERI or tur in ("tam8", "tam16", "tam32", "tam64", "dogal8", "dogal16", "dogal32", "dogal64", "boyut")):
                    raise PetekHatasi("Tamsayı türünde '/=' işleci desteklenmez; '//=' kullanın.", satir=h_sat, sutun=h_sut)
                deger_kodu = self._ifade_uret(dugum.deger)

                if dugum.islec == "=" and (k_tur_str == "Bölge" or self._kalip_yikici_adi(k_tur_str) is not None):
                    c_htur = tur_c_karsiligi(k_tur_str, dugum.hedef)
                    yeni_var = self._yeni_degisken("raii_yeni")
                    hedef_ptr = c_ad if (is_bu or ad in self.isaretsel_degiskenler) else f"&{c_ad}"
                    hedef_lval = f"*({c_ad})" if (is_bu or ad in self.isaretsel_degiskenler) else c_ad
                    if k_tur_str == "Bölge":
                        yik_cagri = f"p_bolge_kapat({hedef_ptr});"
                    else:
                        yk_kad, yk_mad = self._kalip_yikici_adi(k_tur_str)
                        yik_cagri = f"p_kalip_{c_ad_parcasi(yk_kad)}_{c_ad_parcasi(yk_mad)}({hedef_ptr});"
                    return (
                        f"{yorum}{girinti}{{\n"
                        f"{girinti}    {c_htur} {yeni_var} = ({deger_kodu});\n"
                        f"{girinti}    {yik_cagri}\n"
                        f"{girinti}    {hedef_lval} = {yeni_var};\n"
                        f"{girinti}}}"
                    )

                if is_bu or ad in self.isaretsel_degiskenler:
                    if dugum.islec == "=":
                        return f"{yorum}{girinti}*({c_ad}) = {deger_kodu};"
                    elif dugum.islec == "+=" and k_tur_str == "metin":
                        return f"{yorum}{girinti}*({c_ad}) = p_metin_birlestir(*({c_ad}), {deger_kodu});"
                    else:
                        fn_ad = op_map.get(dugum.islec)
                        if not fn_ad:
                            raise PetekHatasi(f"C arka ucunda henüz desteklenmiyor: {dugum.islec}", satir=dugum.satir, sutun=dugum.sutun)
                        fn = ("p_bol_gercek32" if tur == "gercek32" else "p_bol_gercek64") if fn_ad == "bol" else f"p_{fn_ad}_{tur}"
                        return f"{yorum}{girinti}*({c_ad}) = {fn}(*({c_ad}), {deger_kodu}, {h_sat}, {h_sut});"
                else:
                    if dugum.islec == "=":
                        return f"{yorum}{girinti}{c_ad} = {deger_kodu};"
                    elif dugum.islec == "+=" and k_tur_str == "metin":
                        return f"{yorum}{girinti}{c_ad} = p_metin_birlestir({c_ad}, {deger_kodu});"
                    else:
                        fn_ad = op_map.get(dugum.islec)
                        if not fn_ad:
                            raise PetekHatasi(f"C arka ucunda henüz desteklenmiyor: {dugum.islec}", satir=dugum.satir, sutun=dugum.sutun)
                        fn = ("p_bol_gercek32" if tur == "gercek32" else "p_bol_gercek64") if fn_ad == "bol" else f"p_{fn_ad}_{tur}"
                        return f"{yorum}{girinti}{c_ad} = {fn}({c_ad}, {deger_kodu}, {h_sat}, {h_sut});"
            else:
                raise PetekHatasi(f"C arka ucunda henüz desteklenmiyor: geçersiz sol taraf ({type(dugum.hedef).__name__})", satir=h_sat, sutun=h_sut)

        if isinstance(dugum, IfadeDeyimiDugumu):
            if isinstance(dugum.ifade, IslevCagrisiDugumu) and isinstance(dugum.ifade.hedef, DegiskenDugumu) and dugum.ifade.hedef.ad in ("yazdır", "yazdir"):
                return self._yazdir_uret(dugum.ifade, girinti, yorum)
            ifide_kodu = self._ifade_uret(dugum.ifade)
            return f"{yorum}{girinti}{ifide_kodu};"

        if isinstance(dugum, HerDugumu):
            kol_tur = kanonik_tur(getattr(dugum.dizi_ifadesi, "statik_tur", ""))
            c_kol_tur = tur_c_karsiligi(kol_tur, dugum.dizi_ifadesi)
            kol_ref = self._dbt_arg_gecir(dugum.dizi_ifadesi, kol_tur)

            if sozluk_p := sozluk_turlerini_ayir(kol_tur):
                k_tur, v_tur = sozluk_p
                c_k_tur = tur_c_karsiligi(k_tur)
                c_v_tur = tur_c_karsiligi(v_tur)
                v_dbt = dbt_mi_tur(v_tur, self.kaliplar)

                iter_var = self._yeni_degisken("i")
                cont_lbl = self._yeni_etiket("cont")
                self.dongu_yigiti.append({"tur": "her", "cont": cont_lbl, "cont_used": False})

                kodlar = [
                    f"{yorum}{girinti}{{",
                    f"{girinti}    const {c_kol_tur} *_k_ptr = {kol_ref};",
                    f"{girinti}    for (int64_t {iter_var} = 0; {iter_var} < _k_ptr->girdi_uzunluk; {iter_var}++) {{",
                    f"{girinti}        if (_k_ptr->girdiler[{iter_var}].durum != 1) continue;",
                ]

                added_dbt_vars = set()
                yerel_ek = set()
                k_name = dugum.degisken_adi
                c_k_name = c_ad_donustur(k_name)
                kodlar.append(f"{girinti}        {c_k_tur} {c_k_name} = _k_ptr->girdiler[{iter_var}].anahtar;")
                kodlar.append(f"{girinti}        (void){c_k_name};")
                yerel_ek.add(k_name)

                if dugum.degisken_adi2 is not None:
                    v_name = dugum.degisken_adi2
                    c_v_name = c_ad_donustur(v_name)
                    yerel_ek.add(v_name)
                    if v_dbt:
                        kodlar.append(f"{girinti}        const {c_v_tur} *{c_v_name} = &(_k_ptr->girdiler[{iter_var}].deger);")
                        self.isaretsel_degiskenler.add(v_name)
                        added_dbt_vars.add(v_name)
                    else:
                        kodlar.append(f"{girinti}        {c_v_tur} {c_v_name} = _k_ptr->girdiler[{iter_var}].deger;")
                    kodlar.append(f"{girinti}        (void){c_v_name};")

                self._yerel_kapsam_yigini.append(yerel_ek)
                self._raii_kapsamlar.append({"tur": "dongu", "ogeler": []})
                for sub_d in dugum.govde:
                    kodlar.append(self._deyim_uret(sub_d, girinti + "        ", kuresel_mi))
                dongu_c = self._raii_kapsamlar.pop()
                self._yerel_kapsam_yigini.pop()
                if not dugum.govde or not isinstance(dugum.govde[-1], (DondurDugumu, HataDondurDugumu, KirDugumu, DevamDugumu)):
                    kodlar.extend(self._raii_temizlik_satirlari(dongu_c["ogeler"], girinti + "        "))

                dongu_bilgi = self.dongu_yigiti.pop()
                if dongu_bilgi["cont_used"]:
                    kodlar.append(f"{girinti}    {cont_lbl}:;")
                kodlar.append(f"{girinti}    }}")
                kodlar.append(f"{girinti}}}")

                for v_name in added_dbt_vars:
                    self.isaretsel_degiskenler.discard(v_name)
                return "\n".join(kodlar)

            m_sabit = re.match(r"^(\d+)\s+(.+)$", kol_tur)
            if m_sabit:
                N = m_sabit.group(1)
                elem_tur = m_sabit.group(2).strip()
                len_expr = f"(int64_t){N}"
                elem_access_tmpl = f"({kol_ref})->e[{{_i}}]"
            elif kol_tur.startswith("kesit "):
                elem_tur = kol_tur[6:].strip()
                len_expr = f"({kol_ref})->uzunluk"
                elem_access_tmpl = f"({kol_ref})->veri[{{_i}}]"
            elif kol_tur.endswith(" dizisi"):
                elem_tur = kol_tur[:-7].strip()
                len_expr = f"({kol_ref})->uzunluk"
                elem_access_tmpl = f"({kol_ref})->veri[{{_i}}]"
            else:
                elem_tur = "tam64"
                len_expr = f"({kol_ref})->uzunluk"
                elem_access_tmpl = f"({kol_ref})->veri[{{_i}}]"

            c_elem_tur = tur_c_karsiligi(elem_tur)
            elem_dbt = dbt_mi_tur(elem_tur, self.kaliplar)

            iter_var = self._yeni_degisken("i")
            cont_lbl = self._yeni_etiket("cont")
            self.dongu_yigiti.append({"tur": "her", "cont": cont_lbl, "cont_used": False})

            kodlar = [
                f"{yorum}{girinti}{{",
                f"{girinti}    const {c_kol_tur} *_k_ptr = {kol_ref};",
                f"{girinti}    for (int64_t {iter_var} = 0; {iter_var} < {len_expr.replace(kol_ref, '_k_ptr')}; {iter_var}++) {{"
            ]

            added_dbt_vars = set()
            yerel_ek = set()
            elem_access = elem_access_tmpl.replace(kol_ref, "_k_ptr").format(_i=iter_var)

            if dugum.degisken_adi2 is not None:
                i_name = dugum.degisken_adi
                x_name = dugum.degisken_adi2
                c_i_name = c_ad_donustur(i_name)
                c_x_name = c_ad_donustur(x_name)
                yerel_ek.add(i_name)
                yerel_ek.add(x_name)
                kodlar.append(f"{girinti}        int64_t {c_i_name} = {iter_var};")
                if elem_dbt:
                    kodlar.append(f"{girinti}        const {c_elem_tur} *{c_x_name} = &({elem_access});")
                    self.isaretsel_degiskenler.add(x_name)
                    added_dbt_vars.add(x_name)
                else:
                    kodlar.append(f"{girinti}        {c_elem_tur} {c_x_name} = {elem_access};")
            else:
                x_name = dugum.degisken_adi
                c_x_name = c_ad_donustur(x_name)
                yerel_ek.add(x_name)
                if elem_dbt:
                    kodlar.append(f"{girinti}        const {c_elem_tur} *{c_x_name} = &({elem_access});")
                    self.isaretsel_degiskenler.add(x_name)
                    added_dbt_vars.add(x_name)
                else:
                    kodlar.append(f"{girinti}        {c_elem_tur} {c_x_name} = {elem_access};")

            self._yerel_kapsam_yigini.append(yerel_ek)
            self._raii_kapsamlar.append({"tur": "dongu", "ogeler": []})
            for sub_d in dugum.govde:
                kodlar.append(self._deyim_uret(sub_d, girinti + "        ", kuresel_mi))
            dongu_c = self._raii_kapsamlar.pop()
            self._yerel_kapsam_yigini.pop()
            if not dugum.govde or not isinstance(dugum.govde[-1], (DondurDugumu, HataDondurDugumu, KirDugumu, DevamDugumu)):
                kodlar.extend(self._raii_temizlik_satirlari(dongu_c["ogeler"], girinti + "        "))

            dongu_bilgi = self.dongu_yigiti.pop()
            if dongu_bilgi["cont_used"]:
                kodlar.append(f"{girinti}    {cont_lbl}:;")
            kodlar.append(f"{girinti}    }}")
            kodlar.append(f"{girinti}}}")

            for v_name in added_dbt_vars:
                self.isaretsel_degiskenler.discard(v_name)

            return "\n".join(kodlar)

        if isinstance(dugum, EgerDugumu):
            kodlar = []
            kosul_kodu = self._ifade_uret(dugum.kosul)
            kodlar.append(f"{yorum}{girinti}if ({kosul_kodu}) {{")
            self._raii_kapsamlar.append({"tur": "blok", "ogeler": []})
            for sub_d in dugum.govde:
                kodlar.append(self._deyim_uret(sub_d, girinti + "    ", kuresel_mi))
            c_ana = self._raii_kapsamlar.pop()
            if not dugum.govde or not isinstance(dugum.govde[-1], (DondurDugumu, HataDondurDugumu, KirDugumu, DevamDugumu)):
                kodlar.extend(self._raii_temizlik_satirlari(c_ana["ogeler"], girinti + "    "))

            for ek_kosul, ek_govde in dugum.degilse_egerler:
                ek_kosul_kodu = self._ifade_uret(ek_kosul)
                kodlar.append(f"{girinti}}} else if ({ek_kosul_kodu}) {{")
                self._raii_kapsamlar.append({"tur": "blok", "ogeler": []})
                for sub_d in ek_govde:
                    kodlar.append(self._deyim_uret(sub_d, girinti + "    ", kuresel_mi))
                c_ek = self._raii_kapsamlar.pop()
                if not ek_govde or not isinstance(ek_govde[-1], (DondurDugumu, HataDondurDugumu, KirDugumu, DevamDugumu)):
                    kodlar.extend(self._raii_temizlik_satirlari(c_ek["ogeler"], girinti + "    "))

            if dugum.degilse_govde:
                kodlar.append(f"{girinti}}} else {{")
                self._raii_kapsamlar.append({"tur": "blok", "ogeler": []})
                for sub_d in dugum.degilse_govde:
                    kodlar.append(self._deyim_uret(sub_d, girinti + "    ", kuresel_mi))
                c_deg = self._raii_kapsamlar.pop()
                if not dugum.degilse_govde or not isinstance(dugum.degilse_govde[-1], (DondurDugumu, HataDondurDugumu, KirDugumu, DevamDugumu)):
                    kodlar.extend(self._raii_temizlik_satirlari(c_deg["ogeler"], girinti + "    "))

            kodlar.append(f"{girinti}}}")
            return "\n".join(kodlar)

        if isinstance(dugum, IkenDugumu):
            cont_lbl = self._yeni_etiket("cont")
            self.dongu_yigiti.append({"tur": "while", "cont": cont_lbl, "cont_used": False})
            kosul_kodu = self._ifade_uret(dugum.kosul)
            kodlar = [f"{yorum}{girinti}while ({kosul_kodu}) {{"]
            self._raii_kapsamlar.append({"tur": "dongu", "ogeler": []})
            for sub_d in dugum.govde:
                kodlar.append(self._deyim_uret(sub_d, girinti + "    ", kuresel_mi))
            dongu_c = self._raii_kapsamlar.pop()
            if not dugum.govde or not isinstance(dugum.govde[-1], (DondurDugumu, HataDondurDugumu, KirDugumu, DevamDugumu)):
                kodlar.extend(self._raii_temizlik_satirlari(dongu_c["ogeler"], girinti + "    "))
            dongu_bilgi = self.dongu_yigiti.pop()
            if dongu_bilgi["cont_used"]:
                kodlar.append(f"{girinti}{cont_lbl}:;")
            kodlar.append(f"{girinti}}}")
            return "\n".join(kodlar)

        if isinstance(dugum, OlanaKadarDugumu):
            cont_lbl = self._yeni_etiket("cont")
            self.dongu_yigiti.append({"tur": "while", "cont": cont_lbl, "cont_used": False})
            kosul_kodu = self._ifade_uret(dugum.kosul)
            kodlar = [f"{yorum}{girinti}while (!({kosul_kodu})) {{"]
            self._raii_kapsamlar.append({"tur": "dongu", "ogeler": []})
            for sub_d in dugum.govde:
                kodlar.append(self._deyim_uret(sub_d, girinti + "    ", kuresel_mi))
            dongu_c = self._raii_kapsamlar.pop()
            if not dugum.govde or not isinstance(dugum.govde[-1], (DondurDugumu, HataDondurDugumu, KirDugumu, DevamDugumu)):
                kodlar.extend(self._raii_temizlik_satirlari(dongu_c["ogeler"], girinti + "    "))
            dongu_bilgi = self.dongu_yigiti.pop()
            if dongu_bilgi["cont_used"]:
                kodlar.append(f"{girinti}{cont_lbl}:;")
            kodlar.append(f"{girinti}}}")
            return "\n".join(kodlar)

        if isinstance(dugum, SurekliTekrarlaDugumu):
            cont_lbl = self._yeni_etiket("cont")
            self.dongu_yigiti.append({"tur": "while", "cont": cont_lbl, "cont_used": False})
            kodlar = [f"{yorum}{girinti}while (1) {{"]
            self._raii_kapsamlar.append({"tur": "dongu", "ogeler": []})
            for sub_d in dugum.govde:
                kodlar.append(self._deyim_uret(sub_d, girinti + "    ", kuresel_mi))
            dongu_c = self._raii_kapsamlar.pop()
            if not dugum.govde or not isinstance(dugum.govde[-1], (DondurDugumu, HataDondurDugumu, KirDugumu, DevamDugumu)):
                kodlar.extend(self._raii_temizlik_satirlari(dongu_c["ogeler"], girinti + "    "))
            dongu_bilgi = self.dongu_yigiti.pop()
            if dongu_bilgi["cont_used"]:
                kodlar.append(f"{girinti}{cont_lbl}:;")
            kodlar.append(f"{girinti}}}")
            return "\n".join(kodlar)

        if isinstance(dugum, KezTekrarlaDugumu):
            count_var = self._yeni_degisken("count")
            iter_var = self._yeni_degisken("iter")
            cont_lbl = self._yeni_etiket("cont")
            self.dongu_yigiti.append({"tur": "for", "cont": cont_lbl, "cont_used": False})
            adet_kodu = self._ifade_uret(dugum.adet)
            kodlar = [
                f"{yorum}{girinti}{{",
                f"{girinti}    int64_t {count_var} = {adet_kodu};",
                f"{girinti}    for (int64_t {iter_var} = 0; {iter_var} < {count_var}; {iter_var}++) {{"
            ]
            self._raii_kapsamlar.append({"tur": "dongu", "ogeler": []})
            for sub_d in dugum.govde:
                kodlar.append(self._deyim_uret(sub_d, girinti + "        ", kuresel_mi))
            dongu_c = self._raii_kapsamlar.pop()
            if not dugum.govde or not isinstance(dugum.govde[-1], (DondurDugumu, HataDondurDugumu, KirDugumu, DevamDugumu)):
                kodlar.extend(self._raii_temizlik_satirlari(dongu_c["ogeler"], girinti + "        "))
            dongu_bilgi = self.dongu_yigiti.pop()
            if dongu_bilgi["cont_used"]:
                kodlar.append(f"{girinti}    {cont_lbl}:;")
            kodlar.append(f"{girinti}    }}")
            kodlar.append(f"{girinti}}}")
            return "\n".join(kodlar)

        if isinstance(dugum, IcinDugumu):
            if dugum.adim is not None:
                raise PetekHatasi("C arka ucunda henüz desteklenmiyor: adımlı aralık döngüsü", satir=dugum.satir, sutun=dugum.sutun)

            bas_tur = getattr(dugum.baslangic, "statik_tur", "tam64")
            loop_tur = tur_adi_norm(bas_tur)
            c_loop_tur = tur_c_karsiligi(loop_tur, dugum)

            start_var = self._yeni_degisken("start")
            end_var = self._yeni_degisken("end")
            loop_var = c_ad_donustur(dugum.degisken_adi)
            cont_lbl = self._yeni_etiket("cont")

            self.dongu_yigiti.append({"tur": "icin", "cont": cont_lbl, "cont_used": False})
            bas_kodu = self._ifade_uret(dugum.baslangic)
            bit_kodu = self._ifade_uret(dugum.bitis)

            kodlar = [
                f"{yorum}{girinti}{{",
                f"{girinti}    {c_loop_tur} {start_var} = {bas_kodu};",
                f"{girinti}    {c_loop_tur} {end_var} = {bit_kodu};",
                f"{girinti}    if ({start_var} <= {end_var}) {{",
                f"{girinti}        {c_loop_tur} {loop_var} = {start_var};",
                f"{girinti}        while (1) {{"
            ]
            self._yerel_kapsam_yigini.append({dugum.degisken_adi})
            self._raii_kapsamlar.append({"tur": "dongu", "ogeler": []})
            for sub_d in dugum.govde:
                kodlar.append(self._deyim_uret(sub_d, girinti + "            ", kuresel_mi))
            dongu_c = self._raii_kapsamlar.pop()
            self._yerel_kapsam_yigini.pop()
            if not dugum.govde or not isinstance(dugum.govde[-1], (DondurDugumu, HataDondurDugumu, KirDugumu, DevamDugumu)):
                kodlar.extend(self._raii_temizlik_satirlari(dongu_c["ogeler"], girinti + "            "))

            dongu_bilgi = self.dongu_yigiti.pop()
            if dongu_bilgi["cont_used"]:
                kodlar.append(f"{girinti}        {cont_lbl}:")
            kodlar.append(f"{girinti}            if ({loop_var} == {end_var}) break;")
            kodlar.append(f"{girinti}            {loop_var}++;")
            kodlar.append(f"{girinti}        }}")
            kodlar.append(f"{girinti}    }}")
            kodlar.append(f"{girinti}}}")
            return "\n".join(kodlar)

        if isinstance(dugum, KirDugumu):
            temizlik = self._raii_temizlik_tumu(girinti, dur_turu="dongu")
            if temizlik:
                return "\n".join([yorum.rstrip()] + temizlik + [f"{girinti}break;"])
            return f"{yorum}{girinti}break;"

        if isinstance(dugum, DevamDugumu):
            if not self.dongu_yigiti:
                raise PetekHatasi("'devam' deyimi bir döngü içinde olmalı.", satir=dugum.satir, sutun=dugum.sutun)
            self.dongu_yigiti[-1]["cont_used"] = True
            cont_lbl = self.dongu_yigiti[-1]["cont"]
            temizlik = self._raii_temizlik_tumu(girinti, dur_turu="dongu")
            if temizlik:
                return "\n".join([yorum.rstrip()] + temizlik + [f"{girinti}goto {cont_lbl};"])
            return f"{yorum}{girinti}goto {cont_lbl};"

        if isinstance(dugum, DondurDugumu):
            if dugum.deger is None:
                temizlik = self._raii_temizlik_tumu(girinti, dur_turu="islev")
                ret_s = (
                    f"{girinti}return ({self._aktif_islev_donus}){{ .var_mi = false }};"
                    if (self._aktif_islev_donus and self._aktif_islev_donus.startswith("p_belki_"))
                    else f"{girinti}return;"
                )
                if temizlik:
                    return "\n".join([yorum.rstrip()] + temizlik + [ret_s])
                return f"{yorum}{ret_s}"
            tasinan_ad = dugum.deger.ad if isinstance(dugum.deger, DegiskenDugumu) else None
            temizlik = self._raii_temizlik_tumu(girinti + "    ", dur_turu="islev", haric_petek_ad=tasinan_ad)
            ret_kodu = self._ifade_uret(dugum.deger)
            if not temizlik:
                return f"{yorum}{girinti}return {ret_kodu};"
            ret_var = self._yeni_degisken("ret")
            kodlar = [
                f"{yorum}{girinti}{{",
                f"{girinti}    {self._aktif_islev_donus} {ret_var} = ({ret_kodu});",
            ]
            kodlar.extend(temizlik)
            kodlar.append(f"{girinti}    return {ret_var};")
            kodlar.append(f"{girinti}}}")
            return "\n".join(kodlar)

        if isinstance(dugum, HataDondurDugumu):
            sonuc_tur = getattr(dugum, "sonuc_turu", None) or self._aktif_islev_donus_petek
            sonuc_p = sonuc_turlerini_ayir(sonuc_tur) if sonuc_tur else None
            if not sonuc_p:
                raise PetekHatasi(
                    "'hata döndür' yalnızca 'Sonuç[T, H]' dönen işlevlerde kullanılabilir.",
                    satir=dugum.satir,
                    sutun=dugum.sutun,
                )
            _t_tur, h_tur = sonuc_p
            s_tag = tur_etiketi(sonuc_tur)
            val_kodu = self._ifade_uret(dugum.deger)
            src_tur = kanonik_tur(getattr(dugum.deger, "ortuk_donusum", None) or getattr(dugum.deger, "statik_tur", ""))
            if src_tur and src_tur != h_tur and not dbt_mi_tur(h_tur, self.kaliplar):
                c_h = tur_c_karsiligi(h_tur, dugum.deger)
                val_kodu = f"(({c_h})({val_kodu}))"
            val_kodu = self._c_kopya_ifadesi(val_kodu, h_tur)
            temizlik = self._raii_temizlik_tumu(girinti + "    ", dur_turu="islev")
            if not temizlik:
                return f"{yorum}{girinti}return p_hata_{s_tag}({val_kodu});"
            ret_var = self._yeni_degisken("hret")
            kodlar = [
                f"{yorum}{girinti}{{",
                f"{girinti}    {self._aktif_islev_donus} {ret_var} = p_hata_{s_tag}({val_kodu});",
            ]
            kodlar.extend(temizlik)
            kodlar.append(f"{girinti}    return {ret_var};")
            kodlar.append(f"{girinti}}}")
            return "\n".join(kodlar)

        if isinstance(dugum, SozlesmeDugumu):
            if self.sozlesmesiz:
                return f"{yorum}{girinti}/* sözleşme (--sözleşmesiz ile çıkarıldı) */"
            kosul_kodu = self._ifade_uret(dugum.kosul)
            if dugum.mesaj is not None:
                mesaj_kodu = self._ifade_uret(dugum.mesaj)
            else:
                mesaj_kodu = '"Sözleşme sağlanmadı."'
            return (
                f"{yorum}{girinti}if (!({kosul_kodu})) {{\n"
                f'{girinti}    p_tuzak_blok("Sözleşme Hatası", {mesaj_kodu}, {dugum.satir}, {dugum.sutun}, "Sözleşme (\\"olmalı\\") ihlali programcı hatasını gösterir.");\n'
                f"{girinti}}}"
            )

        raise PetekHatasi(f"C arka ucunda henüz desteklenmiyor: {type(dugum).__name__}", satir=dugum.satir, sutun=dugum.sutun)

    def _yazdir_uret(self, cagri_dugumu, girinti, yorum):
        kodlar = [yorum.rstrip()]
        argumanlar = cagri_dugumu.argumanlar
        n_args = len(argumanlar)

        for i, arg in enumerate(argumanlar):
            if isinstance(arg, BicimliMetinDugumu):
                for parca in arg.parcalar:
                    if isinstance(parca, str):
                        escaped = self._c_dizgi_kacis(parca)
                        kodlar.append(f'{girinti}fputs("{escaped}", stdout);')
                    else:
                        p_tur = tur_etiketi(getattr(parca, "ortuk_donusum", None) or getattr(parca, "statik_tur", "tam64"))
                        val = self._ifade_uret(parca)
                        kodlar.append(f"{girinti}p_yazdir_{p_tur}({val});")
            else:
                arg_tur = tur_etiketi(getattr(arg, "ortuk_donusum", None) or getattr(arg, "statik_tur", "tam64"))
                val = self._ifade_uret(arg)
                kodlar.append(f"{girinti}p_yazdir_{arg_tur}({val});")

            if i < n_args - 1:
                kodlar.append(f"{girinti}putchar(' ');")

        kodlar.append(f"{girinti}putchar('\\n');")
        return "\n".join(kodlar)

    def _ifade_uret(self, dugum):
        if dugum is None:
            return "0"
        if isinstance(dugum, AdliArgumanDugumu):
            dugum = dugum.deger

        ortuk = getattr(dugum, "ortuk_donusum", None)
        if ortuk:
            k_ortuk = kanonik_tur(ortuk)
            if k_ortuk.startswith("belki "):
                alt = k_ortuk[6:].strip()
                alt_tag = tur_etiketi(alt)
                if isinstance(dugum, BosDugumu):
                    return f"((p_belki_{alt_tag}){{ .var_mi = false }})"
                ham = self._ifade_uret_ham(dugum)
                return f"((p_belki_{alt_tag}){{ .var_mi = true, .deger = ({ham}) }})"
            elif sonuc_p := sonuc_turlerini_ayir(k_ortuk):
                ht, hh = sonuc_p
                s_tag = tur_etiketi(k_ortuk)
                src_tur = kanonik_tur(getattr(dugum, "statik_tur", ""))
                ham = self._ifade_uret_ham(dugum)
                if src_sonuc := sonuc_turlerini_ayir(src_tur):
                    st, sh = src_sonuc
                    if st == ht and sh == hh:
                        return ham
                    c_src = tur_c_karsiligi(src_tur, dugum)
                    c_ht = tur_c_karsiligi(ht, dugum)
                    c_hh = tur_c_karsiligi(hh, dugum)
                    tmp = self._yeni_degisken("sconv")
                    deger_e = f"(({c_ht})({tmp}.deger))" if (st != ht and not dbt_mi_tur(ht, self.kaliplar)) else f"{tmp}.deger"
                    hata_e = f"(({c_hh})({tmp}.hata))" if (sh != hh and not dbt_mi_tur(hh, self.kaliplar)) else f"{tmp}.hata"
                    return f"({{ {c_src} {tmp} = ({ham}); {tmp}.basarili ? p_tamam_{s_tag}({deger_e}) : p_hata_{s_tag}({hata_e}); }})"
                if src_tur and src_tur != ht and not dbt_mi_tur(ht, self.kaliplar):
                    if ht.startswith("belki "):
                        alt_tag = tur_etiketi(ht[6:].strip())
                        ham = f"((p_belki_{alt_tag}){{ .var_mi = false }})" if isinstance(dugum, BosDugumu) else f"((p_belki_{alt_tag}){{ .var_mi = true, .deger = ({ham}) }})"
                    elif ht.startswith("kesit "):
                        elem_tag = tur_etiketi(ht[6:].strip())
                        if src_tur.endswith(" dizisi"):
                            ham = f"p_dizi_to_kesit_{elem_tag}({ham})"
                        elif m_arr := re.match(r"^(\d+)\s+(.+)$", src_tur):
                            ham = f"p_arr_to_kesit_{m_arr.group(1)}_{elem_tag}({ham})"
                    else:
                        c_ht = tur_c_karsiligi(ht, dugum)
                        ham = f"(({c_ht})({ham}))"
                return f"p_tamam_{s_tag}({self._c_kopya_ifadesi(ham, ht)})"
            elif k_ortuk.startswith("kesit "):
                elem_tur = k_ortuk[6:].strip()
                tag = tur_etiketi(elem_tur)
                src_tur = kanonik_tur(getattr(dugum, "statik_tur", ""))
                ham = self._ifade_uret_ham(dugum)
                if src_tur.endswith(" dizisi"):
                    return f"p_dizi_to_kesit_{tag}({ham})"
                elif m := re.match(r"^(\d+)\s+(.+)$", src_tur):
                    N = m.group(1)
                    return f"p_arr_to_kesit_{N}_{tag}({ham})"
                elif src_tur.startswith("kesit "):
                    return ham
                else:
                    return f"p_dizi_to_kesit_{tag}({ham})"
            else:
                c_target = tur_c_karsiligi(ortuk, dugum)
                ham = self._ifade_uret_ham(dugum)
                return f"(({c_target})({ham}))"

        return self._ifade_uret_ham(dugum)

    def _ifade_uret_ham(self, dugum):
        if isinstance(dugum, SayiDugumu):
            tur = tur_adi_norm(getattr(dugum, "statik_tur", "tam64"))
            s_val = str(dugum.deger)
            if tur in ("gerçek32", "gercek32"):
                if "." not in s_val and "e" not in s_val.lower():
                    return f"{s_val}.0f"
                return f"{s_val}f"
            elif tur in SISTEM_GERCEK_TURLERI:
                if "." not in s_val and "e" not in s_val.lower():
                    return f"{s_val}.0"
                return s_val
            else:
                v = int(dugum.deger)
                if v < 0:
                    if v == -9223372036854775808:
                        return "(-9223372036854775807LL - 1LL)"
                    if v == -2147483648:
                        return "(-2147483647 - 1)"
                    if v == -32768:
                        return "(-32767 - 1)"
                    if v == -128:
                        return "(-127 - 1)"
                    return f"({v}LL)" if tur in ("tam64", "tam") else f"({v})"
                else:
                    if tur in ("tam64", "tam"):
                        return f"{v}LL"
                    if tur in ("doğal64", "doğal", "boyut"):
                        return f"{v}ULL"
                    return f"{v}"

        if isinstance(dugum, MetinDugumu):
            tur = getattr(dugum, "statik_tur", "metin")
            if tur == "karakter":
                cp = ord(dugum.deger[0]) if dugum.deger else 0
                return f"((uint32_t){cp}U)"
            escaped = self._c_dizgi_kacis(dugum.deger)
            return f'"{escaped}"'

        if isinstance(dugum, MantikDugumu):
            return "true" if dugum.deger else "false"

        if isinstance(dugum, BosDugumu):
            tur = kanonik_tur(getattr(dugum, "statik_tur", ""))
            if tur.startswith("belki "):
                alt_tag = tur_etiketi(tur[6:].strip())
                return f"((p_belki_{alt_tag}){{ .var_mi = false }})"
            return "((void*)0)"

        if isinstance(dugum, DegiskenDugumu):
            if dugum.ad in ("bu", "kendisi") and dugum.ad in self.isaretsel_degiskenler:
                return "(*p_bu)"
            c_ad = self._degisken_c_adi(dugum.ad)
            if dugum.ad in self.isaretsel_degiskenler:
                return f"(*{c_ad})"
            return c_ad

        if isinstance(dugum, NitelikErisimDugumu):
            mu = self._modul_uye_bilgisi(dugum)
            if mu is not None:
                return self._sembol_c_adi(mu[1], mu[0].kimlik)
            if self._sikisik_kalip_erisim_mi(dugum) or not self._adreslenebilir_mi(dugum.hedef):
                return self._rval_nitelik_uret(dugum)
            ref = self._ref_uret(dugum, is_write=False)
            return f"(*{ref})"

        if isinstance(dugum, SozlukDugumu):
            st = kanonik_tur(getattr(dugum, "statik_tur", ""))
            sozluk_p = sozluk_turlerini_ayir(st)
            if not sozluk_p:
                raise PetekHatasi("Sözlük değişmezinin türü belirlenemedi.", satir=dugum.satir, sutun=dugum.sutun)
            k_tur, v_tur = sozluk_p
            soz_ek = f"{tur_etiketi(k_tur)}__{tur_etiketi(v_tur)}"
            if not dugum.ciftler:
                return f"p_sozluk_bos_{soz_ek}()"
            sv = self._yeni_degisken("soz")
            eklemeler = []
            for k_d, v_d in dugum.ciftler:
                kk = self._ifade_uret(k_d)
                vk = self._ifade_uret(v_d)
                eklemeler.append(f"p_sozluk_koy_{soz_ek}(&{sv}, ({kk}), ({vk}));")
            return f"({{ p_sozluk_{soz_ek} {sv} = p_sozluk_bos_{soz_ek}(); {' '.join(eklemeler)} {sv}; }})"

        if isinstance(dugum, ListeDugumu):
            st = kanonik_tur(getattr(dugum, "statik_tur", ""))
            if m := re.match(r"^(\d+)\s+(.+)$", st):
                N = m.group(1)
                elem_tur = m.group(2).strip()
                tag = tur_etiketi(elem_tur)
                elem_kodlar = [self._ifade_uret(e) for e in dugum.elemanlar]
                return f"((p_arr_{N}_{tag}){{ {{ {', '.join(elem_kodlar)} }} }})"
            else:
                elem_tur = st[:-7].strip() if st.endswith(" dizisi") else "tam64"
                tag = tur_etiketi(elem_tur)
                c_elem = tur_c_karsiligi(elem_tur)
                n = len(dugum.elemanlar)
                if n == 0:
                    return f"((p_dizi_{tag}){{ NULL, 0, 0 }})"
                else:
                    ap = self._yeni_degisken("arrp")
                    elem_kodlar = [self._ifade_uret(e) for e in dugum.elemanlar]
                    inits = []
                    for idx, ek in enumerate(elem_kodlar):
                        inits.append(f"{ap}[{idx}] = {ek};")
                    init_str = " ".join(inits)
                    return f"({{ {c_elem} *{ap} = ({c_elem}*)p_arena_alloc({n} * sizeof({c_elem})); {init_str} (p_dizi_{tag}){{ {ap}, {n}, {n} }}; }})"

        if isinstance(dugum, IndeksErisimDugumu):
            h_tur = kanonik_tur(getattr(dugum.hedef, "statik_tur", ""))
            idx_kodu = self._ifade_uret(dugum.indeks)
            sat = dugum.satir
            sut = dugum.sutun
            uzaklik_mi = bool(getattr(dugum, "uzaklik_mi", False))

            if sozluk_p := sozluk_turlerini_ayir(h_tur):
                k_tur, v_tur = sozluk_p
                soz_ek = f"{tur_etiketi(k_tur)}__{tur_etiketi(v_tur)}"
                s_kodu = self._ifade_uret(dugum.hedef)
                return f"p_sozluk_get_{soz_ek}({s_kodu}, ({idx_kodu}), {sat}, {sut})"
            elif m := re.match(r"^(\d+)\s+(.+)$", h_tur):
                N = m.group(1)
                elem_tag = tur_etiketi(m.group(2).strip())
                a_kodu = self._ifade_uret(dugum.hedef)
                if uzaklik_mi:
                    return f"p_arr_get_uzaklik_{N}_{elem_tag}({a_kodu}, (int64_t)({idx_kodu}), {sat}, {sut})"
                return f"p_arr_get_{N}_{elem_tag}({a_kodu}, (int64_t)({idx_kodu}), {sat}, {sut})"
            elif h_tur.endswith(" dizisi"):
                elem_tag = tur_etiketi(h_tur[:-7].strip())
                d_kodu = self._ifade_uret(dugum.hedef)
                if uzaklik_mi:
                    return f"p_dizi_get_uzaklik_{elem_tag}({d_kodu}, (int64_t)({idx_kodu}), {sat}, {sut})"
                return f"p_dizi_get_{elem_tag}({d_kodu}, (int64_t)({idx_kodu}), {sat}, {sut})"
            elif h_tur == "karakter dizisi":
                d_kodu = self._ifade_uret(dugum.hedef)
                if uzaklik_mi:
                    return f"p_dizi_get_uzaklik_karakter({d_kodu}, (int64_t)({idx_kodu}), {sat}, {sut})"
                return f"p_dizi_get_karakter({d_kodu}, (int64_t)({idx_kodu}), {sat}, {sut})"
            elif h_tur.startswith("kesit "):
                elem_tag = tur_etiketi(h_tur[6:].strip())
                k_kodu = self._ifade_uret(dugum.hedef)
                if uzaklik_mi:
                    return f"p_kesit_get_uzaklik_{elem_tag}({k_kodu}, (int64_t)({idx_kodu}), {sat}, {sut})"
                return f"p_kesit_get_{elem_tag}({k_kodu}, (int64_t)({idx_kodu}), {sat}, {sut})"
            elif h_tur == "metin":
                # Metinden karakter okuma
                s_kodu = self._ifade_uret(dugum.hedef)
                return f"p_metin_get_karakter({s_kodu}, (int64_t)({idx_kodu}), {sat}, {sut})"
            else:
                ref = self._ref_uret(dugum, is_write=False)
                return f"(*{ref})"

        if isinstance(dugum, DilimDugumu):
            h_tur = kanonik_tur(getattr(dugum.hedef, "statik_tur", ""))
            has_bas = 1 if dugum.baslangic is not None else 0
            bas_kodu = self._ifade_uret(dugum.baslangic) if has_bas else "0"
            has_bit = 1 if dugum.bitis is not None else 0
            bit_kodu = self._ifade_uret(dugum.bitis) if has_bit else "0"
            sat = dugum.satir
            sut = dugum.sutun

            if m := re.match(r"^(\d+)\s+(.+)$", h_tur):
                N = m.group(1)
                elem_tag = tur_etiketi(m.group(2).strip())
                ref = self._ref_uret(dugum.hedef, is_write=False)
                return f"p_arr_dilim_{N}_{elem_tag}({ref}, {has_bas}, (int64_t)({bas_kodu}), {has_bit}, (int64_t)({bit_kodu}), {sat}, {sut})"
            elif h_tur.endswith(" dizisi"):
                elem_tag = tur_etiketi(h_tur[:-7].strip())
                d_kodu = self._ifade_uret(dugum.hedef)
                return f"p_dizi_dilim_{elem_tag}({d_kodu}, {has_bas}, (int64_t)({bas_kodu}), {has_bit}, (int64_t)({bit_kodu}), {sat}, {sut})"
            elif h_tur.startswith("kesit "):
                elem_tag = tur_etiketi(h_tur[6:].strip())
                k_kodu = self._ifade_uret(dugum.hedef)
                return f"p_kesit_dilim_{elem_tag}({k_kodu}, {has_bas}, (int64_t)({bas_kodu}), {has_bit}, (int64_t)({bit_kodu}), {sat}, {sut})"
            elif h_tur == "metin":
                s_kodu = self._ifade_uret(dugum.hedef)
                return f"p_metin_dilim({s_kodu}, {has_bas}, (int64_t)({bas_kodu}), {has_bit}, (int64_t)({bit_kodu}), {sat}, {sut})"

        if isinstance(dugum, TekTerimliIslemDugumu):
            if dugum.islec == "değil":
                return f"(!({self._ifade_uret(dugum.ifade)}))"
            elif dugum.islec == "-":
                if isinstance(dugum.ifade, SayiDugumu):
                    tur = tur_adi_norm(getattr(dugum, "statik_tur", "tam64"))
                    if tur in ("gerçek32", "gercek32"):
                        neg_val = -float(dugum.ifade.deger)
                        s = f"{neg_val}"
                        if "." not in s and "e" not in s.lower():
                            return f"{s}.0f"
                        return f"{s}f"
                    elif tur in SISTEM_GERCEK_TURLERI or "." in str(dugum.ifade.deger):
                        neg_val = -float(dugum.ifade.deger)
                        s = f"{neg_val}"
                        if "." not in s and "e" not in s.lower():
                            return f"{s}.0"
                        return s
                    else:
                        v = -int(dugum.ifade.deger)
                        if v == -9223372036854775808:
                            return "(-9223372036854775807LL - 1LL)"
                        if v == -2147483648:
                            return "(-2147483647 - 1)"
                        if v == -32768:
                            return "(-32767 - 1)"
                        if v == -128:
                            return "(-127 - 1)"
                        return f"{v}LL" if tur == "tam64" else f"{v}"
                else:
                    tur = tur_etiketi(getattr(dugum, "statik_tur", "tam64"))
                    return f"p_eksi_{tur}({self._ifade_uret(dugum.ifade)}, {dugum.satir}, {dugum.sutun})"
            raise PetekHatasi(f"C arka ucunda henüz desteklenmiyor: tekli {dugum.islec}", satir=dugum.satir, sutun=dugum.sutun)

        if isinstance(dugum, IkiTerimliIslemDugumu):
            islec = dugum.islec

            if isinstance(dugum.sag, BosDugumu):
                sol_kodu = self._ifade_uret(dugum.sol)
                if islec == "==":
                    return f"(!(({sol_kodu}).var_mi))"
                if islec == "!=":
                    return f"((({sol_kodu}).var_mi))"
            if isinstance(dugum.sol, BosDugumu):
                sag_kodu = self._ifade_uret(dugum.sag)
                if islec == "==":
                    return f"(!(({sag_kodu}).var_mi))"
                if islec == "!=":
                    return f"((({sag_kodu}).var_mi))"

            if islec in ("ve", "veya"):
                c_op = "&&" if islec == "ve" else "||"
                return f"({self._ifade_uret(dugum.sol)} {c_op} {self._ifade_uret(dugum.sag)})"

            sol_tur = kanonik_tur(getattr(dugum.sol, "statik_tur", "tam64"))
            sag_tur = kanonik_tur(getattr(dugum.sag, "statik_tur", "tam64"))

            if sol_tur == "metin" or sag_tur == "metin":
                if islec == "+":
                    return f"p_metin_birlestir({self._ifade_uret(dugum.sol)}, {self._ifade_uret(dugum.sag)})"
                if islec in ("==", "!=", "<", "<=", ">", ">="):
                    sol_kodu = self._ifade_uret(dugum.sol)
                    sag_kodu = self._ifade_uret(dugum.sag)
                    return f"(strcmp({sol_kodu}, {sag_kodu}) {islec} 0)"
                raise PetekHatasi(f"C arka ucunda henüz desteklenmiyor: metin üzerinde '{islec}'", satir=dugum.satir, sutun=dugum.sutun)

            if islec in ("==", "!=", "<", "<=", ">", ">="):
                return f"({self._ifade_uret(dugum.sol)} {islec} {self._ifade_uret(dugum.sag)})"

            tur = tur_etiketi(getattr(dugum, "statik_tur", "tam64"))
            sol_kodu = self._ifade_uret(dugum.sol)
            sag_kodu = self._ifade_uret(dugum.sag)

            if islec == "/":
                fn = "p_bol_gercek32" if tur == "gercek32" else "p_bol_gercek64"
                return f"{fn}({sol_kodu}, {sag_kodu}, {dugum.satir}, {dugum.sutun})"

            op_map = {
                "+": "topla", "-": "cikar", "*": "carp",
                "//": "taban_bol", "%": "taban_kalan", "**": "us"
            }
            fn_base = op_map.get(islec)
            if not fn_base:
                raise PetekHatasi(f"C arka ucunda henüz desteklenmiyor: işleç '{islec}'", satir=dugum.satir, sutun=dugum.sutun)
            return f"p_{fn_base}_{tur}({sol_kodu}, {sag_kodu}, {dugum.satir}, {dugum.sutun})"

        if isinstance(dugum, YoksaDugumu):
            sol_tur = kanonik_tur(getattr(dugum.sol, "statik_tur", ""))
            if sol_tur.startswith("belki "):
                alt = sol_tur[6:].strip()
                alt_tag = tur_etiketi(alt)
                sol_kodu = self._ifade_uret(dugum.sol)
                sag_kodu = self._ifade_uret(dugum.sag)
                return f"({{ p_belki_{alt_tag} _b_tmp = ({sol_kodu}); _b_tmp.var_mi ? _b_tmp.deger : ({sag_kodu}); }})"
            raise PetekHatasi("C arka ucunda henüz desteklenmiyor: belki dışı boşsa", satir=dugum.satir, sutun=dugum.sutun)

        if isinstance(dugum, OlmazsaDugumu):
            sol_sonuc_tur = kanonik_tur(getattr(dugum, "sol_sonuc_turu", None) or getattr(dugum.sol, "ortuk_donusum", None) or getattr(dugum.sol, "statik_tur", ""))
            sonuc_p = sonuc_turlerini_ayir(sol_sonuc_tur)
            if not sonuc_p:
                raise PetekHatasi("'olmazsa' yalnızca 'Sonuç[T, H]' üzerinde kullanılabilir.", satir=dugum.satir, sutun=dugum.sutun)
            t_tur, h_tur = sonuc_p
            c_sol = tur_c_karsiligi(sol_sonuc_tur, dugum.sol)
            c_t = tur_c_karsiligi(t_tur, dugum)
            c_h = tur_c_karsiligi(h_tur, dugum)
            sol_kodu = self._ifade_uret(dugum.sol)
            s_var = self._yeni_degisken("olm_s")
            deger_kopya = self._c_kopya_ifadesi(f"{s_var}.deger", t_tur)

            if dugum.kip == "varsayilan":
                sag_kodu = self._ifade_uret(dugum.sag)
                sag_tur = kanonik_tur(getattr(dugum.sag, "ortuk_donusum", None) or getattr(dugum.sag, "statik_tur", ""))
                if sag_tur and sag_tur != t_tur and not dbt_mi_tur(t_tur, self.kaliplar):
                    sag_kodu = f"(({c_t})({sag_kodu}))"
                return f"({{ {c_sol} {s_var} = ({sol_kodu}); {s_var}.basarili ? ({deger_kopya}) : ({sag_kodu}); }})"

            if dugum.kip == "dondur":
                hedef_sonuc_tur = getattr(dugum, "hedef_sonuc_turu", None) or self._aktif_islev_donus_petek
                _ht2, h2_tur = sonuc_turlerini_ayir(hedef_sonuc_tur)
                ust_tag = tur_etiketi(hedef_sonuc_tur)
                hata_expr = self._c_kopya_ifadesi(f"{s_var}.hata", h_tur)
                if h_tur != h2_tur and not dbt_mi_tur(h2_tur, self.kaliplar):
                    c_h2 = tur_c_karsiligi(h2_tur, dugum)
                    hata_expr = f"(({c_h2})({hata_expr}))"
                temizlik = self._raii_temizlik_tumu("", dur_turu="islev")
                if temizlik:
                    hret_v = self._yeni_degisken("olm_hr")
                    c_hson = tur_c_karsiligi(hedef_sonuc_tur, dugum)
                    temiz_str = " ".join(temizlik)
                    return f"({{ {c_sol} {s_var} = ({sol_kodu}); if (!{s_var}.basarili) {{ {c_hson} {hret_v} = p_hata_{ust_tag}({hata_expr}); {temiz_str} return {hret_v}; }} {deger_kopya}; }})"
                return f"({{ {c_sol} {s_var} = ({sol_kodu}); if (!{s_var}.basarili) return p_hata_{ust_tag}({hata_expr}); {deger_kopya}; }})"

            if dugum.kip == "yakala":
                c_e = c_ad_donustur(dugum.hata_adi)
                hata_kopya = self._c_kopya_ifadesi(f"{s_var}.hata", h_tur)
                eski_ptr = dugum.hata_adi in self.isaretsel_degiskenler
                self.isaretsel_degiskenler.discard(dugum.hata_adi)
                self._yerel_kapsam_yigini.append({dugum.hata_adi})
                try:
                    if isinstance(dugum.sag, HataDondurDugumu):
                        hedef_sonuc_tur = getattr(dugum.sag, "sonuc_turu", None) or self._aktif_islev_donus_petek
                        _ht2, h2_tur = sonuc_turlerini_ayir(hedef_sonuc_tur)
                        ust_tag = tur_etiketi(hedef_sonuc_tur)
                        sag_val = self._ifade_uret(dugum.sag.deger)
                        sag_src = kanonik_tur(getattr(dugum.sag.deger, "ortuk_donusum", None) or getattr(dugum.sag.deger, "statik_tur", ""))
                        if sag_src and sag_src != h2_tur and not dbt_mi_tur(h2_tur, self.kaliplar):
                            c_h2 = tur_c_karsiligi(h2_tur, dugum.sag.deger)
                            sag_val = f"(({c_h2})({sag_val}))"
                        sag_val = self._c_kopya_ifadesi(sag_val, h2_tur)
                        temizlik = self._raii_temizlik_tumu("", dur_turu="islev")
                        if temizlik:
                            hret_v = self._yeni_degisken("olm_hr")
                            c_hson = tur_c_karsiligi(hedef_sonuc_tur, dugum)
                            temiz_str = " ".join(temizlik)
                            return f"({{ {c_sol} {s_var} = ({sol_kodu}); if (!{s_var}.basarili) {{ {c_h} {c_e} = {hata_kopya}; (void){c_e}; {c_hson} {hret_v} = p_hata_{ust_tag}({sag_val}); {temiz_str} return {hret_v}; }} {deger_kopya}; }})"
                        return f"({{ {c_sol} {s_var} = ({sol_kodu}); if (!{s_var}.basarili) {{ {c_h} {c_e} = {hata_kopya}; (void){c_e}; return p_hata_{ust_tag}({sag_val}); }} {deger_kopya}; }})"
                    sag_kodu = self._ifade_uret(dugum.sag)
                    sag_tur = kanonik_tur(getattr(dugum.sag, "ortuk_donusum", None) or getattr(dugum.sag, "statik_tur", ""))
                    if sag_tur and sag_tur != t_tur and not dbt_mi_tur(t_tur, self.kaliplar):
                        sag_kodu = f"(({c_t})({sag_kodu}))"
                    r_var = self._yeni_degisken("olm_r")
                    return f"({{ {c_sol} {s_var} = ({sol_kodu}); {c_t} {r_var}; if ({s_var}.basarili) {{ {r_var} = {deger_kopya}; }} else {{ {c_h} {c_e} = {hata_kopya}; (void){c_e}; {r_var} = ({sag_kodu}); }} {r_var}; }})"
                finally:
                    self._yerel_kapsam_yigini.pop()
                    if eski_ptr:
                        self.isaretsel_degiskenler.add(dugum.hata_adi)
            raise PetekHatasi(f"Desteklenmeyen 'olmazsa' kipi: {dugum.kip}", satir=dugum.satir, sutun=dugum.sutun)

        if isinstance(dugum, IcindeDugumu):
            kol_tur = kanonik_tur(getattr(dugum.koleksiyon, "statik_tur", ""))
            if kol_tur == "metin":
                elem_kodu = self._ifade_uret(dugum.eleman)
                kol_kodu = self._ifade_uret(dugum.koleksiyon)
                return f"(strstr({kol_kodu}, {elem_kodu}) != NULL)"
            elif sozluk_p := sozluk_turlerini_ayir(kol_tur):
                k_tur, v_tur = sozluk_p
                soz_ek = f"{tur_etiketi(k_tur)}__{tur_etiketi(v_tur)}"
                elem_kodu = self._ifade_uret(dugum.eleman)
                kol_kodu = self._ifade_uret(dugum.koleksiyon)
                return f"p_sozluk_icinde_{soz_ek}(({elem_kodu}), {kol_kodu})"
            elif m := re.match(r"^(\d+)\s+(.+)$", kol_tur):
                N = m.group(1)
                elem_tag = tur_etiketi(m.group(2).strip())
                elem_kodu = self._ifade_uret(dugum.eleman)
                kol_kodu = self._ifade_uret(dugum.koleksiyon)
                return f"p_icinde_arr_{N}_{elem_tag}({elem_kodu}, {kol_kodu})"
            elif kol_tur.endswith(" dizisi"):
                elem_tag = tur_etiketi(kol_tur[:-7].strip())
                elem_kodu = self._ifade_uret(dugum.eleman)
                kol_kodu = self._ifade_uret(dugum.koleksiyon)
                return f"p_icinde_dizi_{elem_tag}({elem_kodu}, {kol_kodu})"
            elif kol_tur.startswith("kesit "):
                elem_tag = tur_etiketi(kol_tur[6:].strip())
                elem_kodu = self._ifade_uret(dugum.eleman)
                kol_kodu = self._ifade_uret(dugum.koleksiyon)
                return f"p_icinde_kesit_{elem_tag}({elem_kodu}, {kol_kodu})"
            raise PetekHatasi("C arka ucunda henüz desteklenmiyor: bu tür üzerinde içinde", satir=dugum.satir, sutun=dugum.sutun)

        if isinstance(dugum, BicimliMetinDugumu):
            if not dugum.parcalar:
                return '""'
            parca_kodlari = []
            for p in dugum.parcalar:
                if isinstance(p, str):
                    escaped = self._c_dizgi_kacis(p)
                    parca_kodlari.append(f'"{escaped}"')
                else:
                    p_tur = tur_etiketi(getattr(p, "statik_tur", "metin"))
                    val_kodu = self._ifade_uret(p)
                    if p_tur == "metin":
                        parca_kodlari.append(val_kodu)
                    else:
                        parca_kodlari.append(f"p_metin_{p_tur}({val_kodu})")
            res = parca_kodlari[0]
            for pk in parca_kodlari[1:]:
                res = f"p_metin_birlestir({res}, {pk})"
            return res

        if isinstance(dugum, KosulIfadesiDugumu):
            if dugum.varsayilan is None:
                raise PetekHatasi("C arka ucunda henüz desteklenmiyor: 'yoksa' dalı olmayan koşul ifadesi", satir=dugum.satir, sutun=dugum.sutun)
            sonuc = self._ifade_uret(dugum.varsayilan)
            for kosul_dugumu, deger_dugumu in reversed(dugum.dallar):
                kosul = self._ifade_uret(kosul_dugumu)
                dogru = self._ifade_uret(deger_dugumu)
                sonuc = f"(({kosul}) ? ({dogru}) : ({sonuc}))"
            return sonuc

        if isinstance(dugum, IslevCagrisiDugumu):
            return self._cagri_uret(dugum)

        raise PetekHatasi(f"C arka ucunda henüz desteklenmiyor: {type(dugum).__name__}", satir=dugum.satir, sutun=dugum.sutun)

    def _kalip_yapici_uret(self, kalip_ad, dugum):
        """Hem yerel ('Vektor(...)') hem modül nitelikli ('m.Vektor(...)') kalıp kurucusunu C'ye çevirir."""
        kal = self.kaliplar[kalip_ad]
        c_kad = c_ad_parcasi(kalip_ad)
        islev_adi = kal.ad
        kur_m = next((m for m in kal.metotlar if m.ad == "kur"), None)

        if kur_m:
            kur_params = [p for p in kur_m.parametreler if p not in ("bu", "kendisi")]
            resolved_kur = [None] * len(kur_params)
            pos_idx = 0
            for arg in dugum.argumanlar:
                if isinstance(arg, AdliArgumanDugumu):
                    h_p, ipucu = arguman_adini_coz(arg.ad, kur_params, islev_adi=islev_adi)
                    if h_p is None:
                        raise PetekHatasi(f"'{islev_adi}' kalıp kurucusunda '{arg.ad}' adlı bir parametre yok. {ipucu or ''}", satir=arg.satir, sutun=arg.sutun)
                    idx = kur_params.index(h_p)
                    if resolved_kur[idx] is not None:
                        raise PetekHatasi(f"'{h_p}' parametresine birden fazla değer verildi.", satir=arg.satir, sutun=arg.sutun)
                    resolved_kur[idx] = arg.deger
                else:
                    while pos_idx < len(kur_params) and resolved_kur[pos_idx] is not None:
                        pos_idx += 1
                    if pos_idx < len(kur_params):
                        resolved_kur[pos_idx] = arg
                        pos_idx += 1

            kur_defaults = kur_m.varsayilanlar or {}
            kur_degisir = getattr(kur_m, "parametre_degisir", {}) or {}
            kur_arg_codes = []
            for idx, p_ad in enumerate(kur_params):
                val_arg = resolved_kur[idx] if resolved_kur[idx] is not None else kur_defaults.get(p_ad)
                if val_arg is None:
                    raise PetekHatasi(f"'{islev_adi}' kalıp kurucusunun '{p_ad}' parametresi için değer verilmedi.", satir=dugum.satir, sutun=dugum.sutun)
                p_tur_str = self._islev_param_tur_str(kur_m, p_ad)
                if kur_degisir.get(p_ad, False):
                    kur_arg_codes.append(self._ref_uret(val_arg, is_write=True))
                elif dbt_mi_tur(p_tur_str, self.kaliplar):
                    kur_arg_codes.append(self._dbt_arg_gecir(val_arg, p_tur_str))
                else:
                    kur_arg_codes.append(self._ifade_uret(val_arg))

            def_inits = []
            for alan in kal.alanlar:
                if alan.deger is not None:
                    def_val = self._ifade_uret(alan.deger)
                else:
                    c_at = tur_c_karsiligi(self._alan_tur_str(alan), alan)
                    if c_at.startswith("p_belki_"):
                        def_val = f"({c_at}){{ .var_mi = false }}"
                    elif c_at.startswith("p_"):
                        def_val = f"({c_at}){{ 0 }}"
                    else:
                        def_val = "0"
                def_inits.append(f".{c_ad_donustur(alan.ad)} = {def_val}")

            tmp = self._yeni_degisken("ktmp")
            kur_call = f"p_kalip_{c_kad}_kur(&{tmp}{', ' + ', '.join(kur_arg_codes) if kur_arg_codes else ''});"
            return f"({{ p_kalip_{c_kad} {tmp} = (p_kalip_{c_kad}){{ {', '.join(def_inits)} }}; {kur_call} {tmp}; }})"
        else:
            alan_adlari = [a.ad for a in kal.alanlar]
            resolved_alanlar = [None] * len(alan_adlari)
            pos_idx = 0
            for arg in dugum.argumanlar:
                if isinstance(arg, AdliArgumanDugumu):
                    h_p, ipucu = arguman_adini_coz(arg.ad, alan_adlari, islev_adi=islev_adi)
                    if h_p is None:
                        raise PetekHatasi(f"'{islev_adi}' kalıbında '{arg.ad}' adlı bir alan yok. {ipucu or ''}", satir=arg.satir, sutun=arg.sutun)
                    idx = alan_adlari.index(h_p)
                    if resolved_alanlar[idx] is not None:
                        raise PetekHatasi(f"'{h_p}' alanına birden fazla değer verildi.", satir=arg.satir, sutun=arg.sutun)
                    resolved_alanlar[idx] = arg.deger
                else:
                    while pos_idx < len(alan_adlari) and resolved_alanlar[pos_idx] is not None:
                        pos_idx += 1
                    if pos_idx < len(alan_adlari):
                        resolved_alanlar[pos_idx] = arg
                        pos_idx += 1

            field_inits = []
            for idx, alan in enumerate(kal.alanlar):
                val_dugum = resolved_alanlar[idx] if resolved_alanlar[idx] is not None else alan.deger
                if val_dugum is None:
                    raise PetekHatasi(f"'{islev_adi}' kalıbının '{alan.ad}' alanı için değer verilmedi.", satir=dugum.satir, sutun=dugum.sutun)
                val_kodu = self._ifade_uret(val_dugum)
                field_inits.append(f".{c_ad_donustur(alan.ad)} = {val_kodu}")

            return f"((p_kalip_{c_kad}){{ {', '.join(field_inits)} }})"

    def _kullanici_islev_cagrisi_uret(self, imza_key, raw_args, dugum):
        """Yerel veya modül işlevi çağrısını C fonksiyon çağrısına dönüştürür."""
        _mk, islev_adi = imza_key
        _c_donus, params, varsayilanlar, c_fn_ad = self.islev_imzalari[imza_key]
        param_adlari = [p[0] for p in params]
        resolved = [None] * len(params)
        pos_idx = 0

        for arg in raw_args:
            if isinstance(arg, AdliArgumanDugumu):
                hedef_p, ipucu = arguman_adini_coz(arg.ad, param_adlari, islev_adi=islev_adi)
                if hedef_p is None:
                    raise PetekHatasi(f"'{islev_adi}' işlevinde '{arg.ad}' adlı bir parametre yok. {ipucu or ''}", satir=arg.satir, sutun=arg.sutun)
                idx = param_adlari.index(hedef_p)
                if resolved[idx] is not None:
                    raise PetekHatasi(f"'{hedef_p}' parametresine birden fazla değer verildi.", satir=arg.satir, sutun=arg.sutun)
                resolved[idx] = arg.deger
            else:
                if pos_idx >= len(params):
                    raise PetekHatasi(f"'{islev_adi}' işlevi en fazla {len(params)} argüman alabilir.", satir=dugum.satir, sutun=dugum.sutun)
                while pos_idx < len(params) and resolved[pos_idx] is not None:
                    pos_idx += 1
                if pos_idx < len(params):
                    resolved[pos_idx] = arg
                    pos_idx += 1

        for idx, p_item in enumerate(params):
            p_ad = p_item[0]
            if resolved[idx] is None:
                if p_ad in varsayilanlar:
                    resolved[idx] = varsayilanlar[p_ad]
                else:
                    raise PetekHatasi(f"'{islev_adi}' işlevinin '{p_ad}' parametresi için değer verilmedi.", satir=dugum.satir, sutun=dugum.sutun)

        arg_kodlari = []
        for idx, a in enumerate(resolved):
            _, _, is_dbt, p_tur_str, is_deg = params[idx]
            if is_deg:
                arg_kodlari.append(self._ref_uret(a, is_write=True))
            elif is_dbt:
                arg_kodlari.append(self._dbt_arg_gecir(a, p_tur_str))
            else:
                arg_kodlari.append(self._ifade_uret(a))

        return f"{c_fn_ad}({', '.join(arg_kodlari)})"

    def _cagri_uret(self, dugum):
        # 0. Modül üye çağrısı (m.topla(...), m.Vektor(...))
        mc = getattr(dugum, "modul_cagrisi", None)
        if mc is not None:
            mod_obj, uye_ad, uye_sem = mc
            if isinstance(uye_sem, KalipSembolu):
                kalip_ad = uye_sem.ad if uye_sem.ad in self.kaliplar else f"{mod_obj.kimlik}.{uye_ad}"
                return self._kalip_yapici_uret(kalip_ad, dugum)
            if (mod_obj.kimlik, uye_ad) in self.islev_imzalari:
                return self._kullanici_islev_cagrisi_uret((mod_obj.kimlik, uye_ad), list(dugum.argumanlar), dugum)

        ufcs_alici = None
        if isinstance(dugum.hedef, NitelikErisimDugumu):
            ufcs_alici = dugum.hedef.hedef
            islev_adi = dugum.hedef.nitelik
        elif isinstance(dugum.hedef, DegiskenDugumu):
            islev_adi = dugum.hedef.ad
        else:
            raise PetekHatasi("C arka ucunda henüz desteklenmiyor: dinamik işlev çağrısı", satir=dugum.satir, sutun=dugum.sutun)

        mk = self._aktif_modul_kimlik()

        # 1. UFCS Bölge ve Kalıp Metot Çağrısı
        if ufcs_alici is not None:
            alici_tur = kanonik_tur(getattr(ufcs_alici, "statik_tur", ""))
            if alici_tur == "Bölge":
                m_norm = turkce_kucuk(islev_adi)
                if m_norm in ("sıfırla", "sifirla"):
                    return f"p_bolge_sifirla({self._ref_uret(ufcs_alici, is_write=True)})"
                if m_norm in ("kullanılan", "kullanilan"):
                    return f"p_bolge_kullanilan({self._ref_uret(ufcs_alici, is_write=False)})"
                if m_norm == "aktif_mi":
                    return f"p_bolge_aktif_mi({self._ref_uret(ufcs_alici, is_write=False)})"
            if alici_tur in self.kaliplar:
                kal = self.kaliplar[alici_tur]
                c_kad = c_ad_parcasi(alici_tur)
                if islev_adi == "kopya":
                    val = self._ifade_uret(ufcs_alici)
                    return f"p_kalip_kopya_{c_kad}({val})"

                # Kalıp metot çağrısı
                m_dugum = next((m for m in kal.metotlar if m.ad == islev_adi), None)
                if m_dugum:
                    is_mut = islev_adi in self.kalip_degistiren_metotlar.get(alici_tur, set())
                    if is_mut:
                        rec_code = self._ref_uret(ufcs_alici, is_write=True)
                    else:
                        rec_code = self._dbt_arg_gecir(ufcs_alici, alici_tur)

                    arg_codes = [rec_code]
                    m_params = [p for p in m_dugum.parametreler if p not in ("bu", "kendisi")]
                    resolved = [None] * len(m_params)
                    pos_idx = 0

                    for arg in dugum.argumanlar:
                        if isinstance(arg, AdliArgumanDugumu):
                            h_p, ipucu = arguman_adini_coz(arg.ad, m_params, islev_adi=islev_adi)
                            if h_p is None:
                                raise PetekHatasi(f"'{islev_adi}' metodunda '{arg.ad}' adlı bir parametre yok. {ipucu or ''}", satir=arg.satir, sutun=arg.sutun)
                            idx = m_params.index(h_p)
                            if resolved[idx] is not None:
                                raise PetekHatasi(f"'{h_p}' parametresine birden fazla değer verildi.", satir=arg.satir, sutun=arg.sutun)
                            resolved[idx] = arg.deger
                        else:
                            while pos_idx < len(m_params) and resolved[pos_idx] is not None:
                                pos_idx += 1
                            if pos_idx < len(m_params):
                                resolved[pos_idx] = arg
                                pos_idx += 1

                    m_defaults = m_dugum.varsayilanlar or {}
                    m_degisir = getattr(m_dugum, "parametre_degisir", {}) or {}
                    for idx, p_ad in enumerate(m_params):
                        val_arg = resolved[idx] if resolved[idx] is not None else m_defaults.get(p_ad)
                        if val_arg is None:
                            raise PetekHatasi(f"'{islev_adi}' metodunun '{p_ad}' parametresi için değer verilmedi.", satir=dugum.satir, sutun=dugum.sutun)
                        p_tur_str = self._islev_param_tur_str(m_dugum, p_ad)
                        if m_degisir.get(p_ad, False):
                            arg_codes.append(self._ref_uret(val_arg, is_write=True))
                        elif dbt_mi_tur(p_tur_str, self.kaliplar):
                            arg_codes.append(self._dbt_arg_gecir(val_arg, p_tur_str))
                        else:
                            arg_codes.append(self._ifade_uret(val_arg))

                    p_m_ad = c_ad_parcasi(islev_adi)
                    return f"p_kalip_{c_kad}_{p_m_ad}({', '.join(arg_codes)})"

        # 2. Kalıp Yapıcı (Constructor) Çağrısı (yerel veya aktif modül kalıbı)
        if ufcs_alici is None:
            yerel_kalip = f"{mk}.{islev_adi}" if (mk and f"{mk}.{islev_adi}" in self.kaliplar) else (islev_adi if islev_adi in self.kaliplar else None)
            if yerel_kalip is not None:
                return self._kalip_yapici_uret(yerel_kalip, dugum)

        # 3. Yerleşik İşlevler ve Metotlar
        raw_args = ([ufcs_alici] if ufcs_alici is not None else []) + list(dugum.argumanlar)

        if islev_adi in ("Bölge", "Bolge") and ufcs_alici is None:
            return "p_bolge_ac()"

        if islev_adi == "bayt_boyutu":
            boyut = int(getattr(dugum, "hesaplanan_bayt_boyutu", 8))
            if ufcs_alici is not None:
                val = self._ifade_uret(ufcs_alici)
                return f"({{ (void)({val}); (int64_t){boyut}LL; }})"
            if not getattr(dugum, "bayt_boyutu_tur_mu", False) and dugum.argumanlar:
                val = self._ifade_uret(dugum.argumanlar[0])
                return f"({{ (void)({val}); (int64_t){boyut}LL; }})"
            return f"((int64_t){boyut}LL)"

        if islev_adi == "uzunluk":
            arg = raw_args[0]
            a_tur = kanonik_tur(getattr(arg, "statik_tur", ""))
            if a_tur == "metin":
                return f"p_karakter_sayisi({self._ifade_uret(arg)})"
            if m := re.match(r"^(\d+)\s+", a_tur):
                val = self._ifade_uret(arg)
                return f"({{ (void)({val}); (int64_t){m.group(1)}; }})"
            if a_tur.endswith(" dizisi") or a_tur.startswith("kesit ") or sozluk_turlerini_ayir(a_tur) is not None:
                val = self._ifade_uret(arg)
                return f"({val}).uzunluk"

        if islev_adi == "al" and raw_args:
            s_node = raw_args[0]
            s_tur = kanonik_tur(getattr(s_node, "statik_tur", ""))
            if sozluk_p := sozluk_turlerini_ayir(s_tur):
                soz_ek = f"{tur_etiketi(sozluk_p[0])}__{tur_etiketi(sozluk_p[1])}"
                return f"p_sozluk_al_{soz_ek}({self._ifade_uret(s_node)}, ({self._ifade_uret(raw_args[1])}))"

        if islev_adi == "sil" and raw_args:
            s_node = raw_args[0]
            s_tur = kanonik_tur(getattr(s_node, "statik_tur", ""))
            if sozluk_p := sozluk_turlerini_ayir(s_tur):
                soz_ek = f"{tur_etiketi(sozluk_p[0])}__{tur_etiketi(sozluk_p[1])}"
                return f"p_sozluk_sil_{soz_ek}({self._ref_uret(s_node, is_write=True)}, ({self._ifade_uret(raw_args[1])}))"

        if islev_adi == "temizlen" and raw_args:
            s_node = raw_args[0]
            s_tur = kanonik_tur(getattr(s_node, "statik_tur", ""))
            if sozluk_p := sozluk_turlerini_ayir(s_tur):
                soz_ek = f"{tur_etiketi(sozluk_p[0])}__{tur_etiketi(sozluk_p[1])}"
                return f"p_sozluk_temizlen_{soz_ek}({self._ref_uret(s_node, is_write=True)})"
            if s_tur.endswith(" dizisi") or s_tur == "karakter dizisi":
                return f"((void)(({self._ref_uret(s_node, is_write=True)})->uzunluk = 0))"

        if islev_adi == "anahtarlar" and raw_args:
            s_node = raw_args[0]
            s_tur = kanonik_tur(getattr(s_node, "statik_tur", ""))
            if sozluk_p := sozluk_turlerini_ayir(s_tur):
                soz_ek = f"{tur_etiketi(sozluk_p[0])}__{tur_etiketi(sozluk_p[1])}"
                return f"p_sozluk_anahtarlar_{soz_ek}({self._ifade_uret(s_node)})"

        if islev_adi in ("değerler", "degerler") and raw_args:
            s_node = raw_args[0]
            s_tur = kanonik_tur(getattr(s_node, "statik_tur", ""))
            if sozluk_p := sozluk_turlerini_ayir(s_tur):
                soz_ek = f"{tur_etiketi(sozluk_p[0])}__{tur_etiketi(sozluk_p[1])}"
                return f"p_sozluk_degerler_{soz_ek}({self._ifade_uret(s_node)})"

        if islev_adi == "ekle":
            d_node = raw_args[0]
            x_node = raw_args[1]
            d_tur = kanonik_tur(getattr(d_node, "statik_tur", ""))
            elem_tur = d_tur[:-7].strip() if d_tur.endswith(" dizisi") else "tam64"
            tag = tur_etiketi(elem_tur)
            ref = self._ref_uret(d_node, is_write=True)
            x_val = self._ifade_uret(x_node)
            return f"p_dizi_ekle_{tag}({ref}, {x_val})"

        if islev_adi == "ekli":
            d_node = raw_args[0]
            x_node = raw_args[1]
            d_tur = kanonik_tur(getattr(d_node, "statik_tur", ""))
            elem_tur = d_tur[:-7].strip() if d_tur.endswith(" dizisi") else "tam64"
            tag = tur_etiketi(elem_tur)
            d_val = self._ifade_uret(d_node)
            x_val = self._ifade_uret(x_node)
            return f"p_dizi_ekli_{tag}({d_val}, {x_val})"

        if islev_adi in ("çıkar", "cikar"):
            d_node = raw_args[0]
            d_tur = kanonik_tur(getattr(d_node, "statik_tur", ""))
            elem_tur = d_tur[:-7].strip() if d_tur.endswith(" dizisi") else "tam64"
            tag = tur_etiketi(elem_tur)
            ref = self._ref_uret(d_node, is_write=True)
            idx_kodu = self._ifade_uret(raw_args[1]) if len(raw_args) > 1 else "-1"
            return f"p_dizi_cikar_{tag}({ref}, (int64_t)({idx_kodu}), {dugum.satir}, {dugum.sutun})"

        if islev_adi == "kopya":
            arg = raw_args[0]
            a_tur = kanonik_tur(getattr(arg, "ortuk_donusum", None) or getattr(arg, "statik_tur", ""))
            if sonuc_turlerini_ayir(a_tur) is not None:
                return f"p_kopya_{tur_etiketi(a_tur)}({self._ifade_uret(arg)})"
            if sozluk_p := sozluk_turlerini_ayir(a_tur):
                soz_ek = f"{tur_etiketi(sozluk_p[0])}__{tur_etiketi(sozluk_p[1])}"
                return f"p_sozluk_kopya_{soz_ek}({self._ifade_uret(arg)})"
            if a_tur in self.kaliplar:
                c_kad = c_ad_parcasi(a_tur)
                return f"p_kalip_kopya_{c_kad}({self._ifade_uret(arg)})"
            if a_tur.endswith(" dizisi"):
                tag = tur_etiketi(a_tur[:-7].strip())
                return f"p_dizi_kopya_{tag}({self._ifade_uret(arg)})"
            if m := re.match(r"^(\d+)\s+(.+)$", a_tur):
                N = m.group(1)
                tag = tur_etiketi(m.group(2).strip())
                return f"p_arr_kopya_{N}_{tag}({self._ifade_uret(arg)})"
            return self._c_kopya_ifadesi(self._ifade_uret(arg), a_tur)

        if islev_adi in ("hatalı_mı", "hatali_mi") and (mk, islev_adi) not in self.islev_imzalari:
            arg = raw_args[0]
            return f"(!(({self._ifade_uret(arg)}).basarili))"

        if islev_adi == "hata_al" and (mk, islev_adi) not in self.islev_imzalari:
            arg = raw_args[0]
            a_tur = kanonik_tur(getattr(arg, "ortuk_donusum", None) or getattr(arg, "statik_tur", ""))
            _t_tur, h_tur = sonuc_turlerini_ayir(a_tur)
            c_s = tur_c_karsiligi(a_tur, arg)
            tmp = self._yeni_degisken("hal")
            val_kodu = self._ifade_uret(arg)
            return f"({{ {c_s} {tmp} = ({val_kodu}); if ({tmp}.basarili) p_tuzak_hata_al_basarili({dugum.satir}, {dugum.sutun}); {self._c_kopya_ifadesi(f'{tmp}.hata', h_tur)}; }})"

        if islev_adi in ("değer_al", "deger_al") and (mk, islev_adi) not in self.islev_imzalari:
            arg = raw_args[0]
            a_tur = kanonik_tur(getattr(arg, "ortuk_donusum", None) or getattr(arg, "statik_tur", ""))
            val_kodu = self._ifade_uret(arg)
            if sonuc_p := sonuc_turlerini_ayir(a_tur):
                t_tur, _h_tur = sonuc_p
                c_s = tur_c_karsiligi(a_tur, arg)
                tmp = self._yeni_degisken("dal")
                return f"({{ {c_s} {tmp} = ({val_kodu}); if (!{tmp}.basarili) p_tuzak_deger_al_hatali({dugum.satir}, {dugum.sutun}); {self._c_kopya_ifadesi(f'{tmp}.deger', t_tur)}; }})"
            c_b = tur_c_karsiligi(a_tur, arg)
            tmp = self._yeni_degisken("bdal")
            return f"({{ {c_b} {tmp} = ({val_kodu}); if (!{tmp}.var_mi) p_tuzak_deger_al_bos({dugum.satir}, {dugum.sutun}); {tmp}.deger; }})"

        if islev_adi in ("boş_mu", "bos_mu") and (mk, islev_adi) not in self.islev_imzalari:
            arg = raw_args[0]
            a_tur = kanonik_tur(getattr(arg, "ortuk_donusum", None) or getattr(arg, "statik_tur", ""))
            if isinstance(arg, BosDugumu):
                return "true"
            val_kodu = self._ifade_uret(arg)
            if a_tur == "belki metin":
                tmp = self._yeni_degisken("bm")
                return f"({{ p_belki_metin {tmp} = ({val_kodu}); (!{tmp}.var_mi || {tmp}.deger[0] == '\\0'); }})"
            if a_tur.startswith("belki "):
                return f"(!(({val_kodu}).var_mi))"
            if a_tur == "metin":
                return f"(({val_kodu})[0] == '\\0')"
            if a_tur.endswith(" dizisi") or a_tur.startswith("kesit ") or sozluk_turlerini_ayir(a_tur) is not None:
                return f"(({val_kodu}).uzunluk == 0)"
            if m := re.match(r"^(\d+)\s+", a_tur):
                return f"({{ (void)({val_kodu}); {'true' if int(m.group(1)) == 0 else 'false'}; }})"
            return f"({{ (void)({val_kodu}); false; }})"

        if islev_adi == "baytlar":
            arg = raw_args[0]
            return f"p_metin_baytlar({self._ifade_uret(arg)})"

        if islev_adi == "karakterler":
            arg = raw_args[0]
            return f"p_metin_karakterler({self._ifade_uret(arg)})"

        if islev_adi in ("bayt_sayısı", "bayt_sayisi"):
            a = self._ifade_uret(raw_args[0])
            return f"((int64_t)strlen({a}))"

        if islev_adi in ("karakter_sayısı", "karakter_sayisi"):
            a = self._ifade_uret(raw_args[0])
            return f"p_karakter_sayisi({a})"

        if islev_adi == "girdi":
            istem = self._ifade_uret(raw_args[0]) if raw_args else '""'
            return f"p_girdi({istem})"

        if islev_adi in ("bit_ve", "bit_veya", "bit_özel_veya", "bit_ozel_veya"):
            fn_base = "bit_ozel_veya" if islev_adi in ("bit_özel_veya", "bit_ozel_veya") else islev_adi
            tur = tur_etiketi(getattr(dugum, "statik_tur", "tam64"))
            a = self._ifade_uret(raw_args[0])
            b = self._ifade_uret(raw_args[1])
            return f"p_{fn_base}_{tur}({a}, {b})"

        if islev_adi in ("bit_değil", "bit_degil"):
            tur = tur_etiketi(getattr(dugum, "statik_tur", "tam64"))
            a = self._ifade_uret(raw_args[0])
            return f"p_bit_degil_{tur}({a})"

        if islev_adi in ("sola_kaydır", "sola_kaydir"):
            tur = tur_etiketi(getattr(dugum, "statik_tur", "tam64"))
            a = self._ifade_uret(raw_args[0])
            n = self._ifade_uret(raw_args[1])
            return f"p_sola_kaydir_{tur}({a}, (int64_t)({n}), {dugum.satir}, {dugum.sutun})"

        if islev_adi in ("sağa_kaydır", "saga_kaydir"):
            tur = tur_etiketi(getattr(dugum, "statik_tur", "tam64"))
            a = self._ifade_uret(raw_args[0])
            n = self._ifade_uret(raw_args[1])
            return f"p_saga_kaydir_{tur}({a}, (int64_t)({n}), {dugum.satir}, {dugum.sutun})"

        if islev_adi in ("tür", "tur"):
            if raw_args:
                a0 = raw_args[0]
                if isinstance(a0, AdliArgumanDugumu):
                    a0 = a0.deger
                val = self._ifade_uret(a0)
                tur = getattr(a0, "statik_tur", "bilinmeyen")
                return f'({{ (void)({val}); "{tur}"; }})'
            return '"yok"'

        sar_doy_map = {
            "sarmal_topla": "sarmal_topla",
            "sarmal_çıkar": "sarmal_cikar", "sarmal_cikar": "sarmal_cikar",
            "sarmal_çarp": "sarmal_carp", "sarmal_carp": "sarmal_carp",
            "doygun_topla": "doygun_topla",
            "doygun_çıkar": "doygun_cikar", "doygun_cikar": "doygun_cikar",
            "doygun_çarp": "doygun_carp", "doygun_carp": "doygun_carp",
        }
        if islev_adi in sar_doy_map:
            fn_base = sar_doy_map[islev_adi]
            tur = tur_etiketi(getattr(dugum, "statik_tur", "tam64"))
            a = self._ifade_uret(raw_args[0])
            b = self._ifade_uret(raw_args[1])
            return f"p_{fn_base}_{tur}({a}, {b})"

        if islev_adi in ("kes_böl", "kes_bol"):
            tur = tur_etiketi(getattr(dugum, "statik_tur", "tam64"))
            a = self._ifade_uret(raw_args[0])
            b = self._ifade_uret(raw_args[1])
            return f"p_kes_bol_{tur}({a}, {b}, {dugum.satir}, {dugum.sutun})"

        if islev_adi == "kes_kalan":
            tur = tur_etiketi(getattr(dugum, "statik_tur", "tam64"))
            a = self._ifade_uret(raw_args[0])
            b = self._ifade_uret(raw_args[1])
            return f"p_kes_kalan_{tur}({a}, {b}, {dugum.satir}, {dugum.sutun})"

        if islev_adi == "mutlak":
            tur = tur_etiketi(getattr(dugum, "statik_tur", "tam64"))
            x = self._ifade_uret(raw_args[0])
            return f"p_mutlak_{tur}({x}, {dugum.satir}, {dugum.sutun})"

        if islev_adi in ("karekök", "karekok"):
            x = self._ifade_uret(raw_args[0])
            return f"p_karekok((double)({x}), {dugum.satir}, {dugum.sutun})"

        if islev_adi in ("en_büyük", "en_buyuk"):
            tur = tur_etiketi(getattr(dugum, "statik_tur", "tam64"))
            a = self._ifade_uret(raw_args[0])
            b = self._ifade_uret(raw_args[1])
            return f"p_en_buyuk_{tur}({a}, {b})"

        if islev_adi in ("en_küçük", "en_kucuk"):
            tur = tur_etiketi(getattr(dugum, "statik_tur", "tam64"))
            a = self._ifade_uret(raw_args[0])
            b = self._ifade_uret(raw_args[1])
            return f"p_en_kucuk_{tur}({a}, {b})"

        if islev_adi in ("yakın_mı", "yakin_mi"):
            a = self._ifade_uret(raw_args[0])
            b = self._ifade_uret(raw_args[1])
            tol = self._ifade_uret(raw_args[2]) if len(raw_args) > 2 else "1e-9"
            return f"p_yakin_mi((double)({a}), (double)({b}), (double)({tol}))"

        if islev_adi in ("doğrula", "dogrula"):
            kosul = self._ifade_uret(raw_args[0])
            msg = self._ifade_uret(raw_args[1]) if len(raw_args) > 1 else '""'
            return f"p_dogrula({kosul}, {msg}, {dugum.satir}, {dugum.sutun})"

        if islev_adi == "metin":
            arg = raw_args[0]
            arg_tur = tur_etiketi(getattr(arg, "ortuk_donusum", None) or getattr(arg, "statik_tur", "metin"))
            if arg_tur == "metin":
                return self._ifade_uret(arg)
            return f"p_metin_{arg_tur}({self._ifade_uret(arg)})"

        hedef_tur_norm = tur_adi_norm(islev_adi)
        if hedef_tur_norm in SISTEM_TAMSAYI_TURLERI or hedef_tur_norm in SISTEM_GERCEK_TURLERI or hedef_tur_norm == "karakter":
            arg = raw_args[0]
            if isinstance(arg, AdliArgumanDugumu):
                arg = arg.deger
            arg_tur = tur_adi_norm(getattr(arg, "statik_tur", "tam64"))
            arg_kodu = self._ifade_uret(arg)
            hedef_tag = tur_etiketi(hedef_tur_norm)

            if arg_tur == "metin":
                if hedef_tur_norm == "karakter":
                    return f"p_donustur_karakter_metin({arg_kodu}, {dugum.satir}, {dugum.sutun})"
                return f"p_donustur_{hedef_tag}_metin({arg_kodu}, {dugum.satir}, {dugum.sutun})"

            if hedef_tur_norm in SISTEM_TAMSAYI_TURLERI:
                if arg_tur in SISTEM_GERCEK_TURLERI:
                    return f"p_donustur_{hedef_tag}_float((double)({arg_kodu}), {dugum.satir}, {dugum.sutun})"
                elif arg_tur in ("doğal64", "doğal", "boyut", "karakter"):
                    return f"p_donustur_{hedef_tag}_uint((uint64_t)({arg_kodu}), {dugum.satir}, {dugum.sutun})"
                else:
                    return f"p_donustur_{hedef_tag}_int((int64_t)({arg_kodu}), {dugum.satir}, {dugum.sutun})"
            elif hedef_tur_norm in ("gerçek32", "gercek32"):
                return f"p_donustur_gercek32((float)({arg_kodu}))"
            elif hedef_tur_norm in ("gerçek64", "gerçek", "gercek64", "gercek"):
                return f"p_donustur_gercek64((double)({arg_kodu}))"
            elif hedef_tur_norm == "karakter":
                return f"p_donustur_karakter((uint64_t)({arg_kodu}), {dugum.satir}, {dugum.sutun})"

        # Kullanıcı İşlevi Çağrısı (aktif modül veya ana program)
        if (mk, islev_adi) in self.islev_imzalari:
            return self._kullanici_islev_cagrisi_uret((mk, islev_adi), raw_args, dugum)

        raise PetekHatasi(f"Tanımlanmamış işlev: '{islev_adi}'", satir=dugum.satir, sutun=dugum.sutun)



def c_uret(kaynak_kod, dosya_adi="<kod>", sozlesmesiz=False):
    """
    Petek kaynak kodunu tek bir C11 metnine çevirir.
    - Yalnızca '# kip: sistem' dosyalarını kabul eder.
    - Önce denetle_kaynak(..., ast_dondur=True) ile statik denetimden geçirir.
    - Hata varsa PetekHatasi fırlatır.
    """
    kip, _ = kip_belirle(kaynak_kod, dosya_adi=dosya_adi)
    if kip != "sistem":
        raise PetekHatasi("C arka ucu yalnızca '# kip: sistem' dosyalarını derler.", dosya_adi=dosya_adi, kaynak_kod=kaynak_kod)

    hatalar, notlar, ast = denetle_kaynak(kaynak_kod, dosya_adi=dosya_adi, ast_dondur=True)
    if hatalar:
        if len(hatalar) == 1:
            raise hatalar[0]
        ph = PetekHatasi(hatalar[0].mesaj, satir=hatalar[0].satir, sutun=hatalar[0].sutun, dosya_adi=dosya_adi, kaynak_kod=kaynak_kod)
        ph.bicimlendir = lambda renkli=True: "\n".join(h.bicimlendir(renkli) for h in hatalar)
        raise ph

    ureteci = CUretici(dosya_adi=dosya_adi, kaynak_kod=kaynak_kod, sozlesmesiz=sozlesmesiz)
    return ureteci.uret(ast)


def c_derleyici_bul():
    """PATH üzerinde cc, gcc veya clang derleyicilerinden ilk bulunanı döner."""
    for aday in ("cc", "gcc", "clang"):
        p = shutil.which(aday)
        if p:
            return aday
    return None


_GC_DURUMU = {}  # derleyici -> libgc kullanılabilir mi (süreç başına bir kez denenir)


def gc_kullanilabilir_mi(derleyici):
    """Eğitim programı Boehm çöp toplayıcısıyla (libgc) derlenebilir mi? Başlık ve kitaplık küçük bir deneme
    derlemesiyle sınanır. PETEK_GC=0 çöp toplayıcıyı kapatır (bellek o zaman arenadan, program sonunda geri verilir)."""
    if os.environ.get("PETEK_GC", "").strip() == "0":
        return False
    if derleyici not in _GC_DURUMU:
        import tempfile
        sonuc = False
        try:
            with tempfile.TemporaryDirectory(prefix="petek_gc_") as dizin:
                c_yolu = os.path.join(dizin, "gc_dene.c")
                with open(c_yolu, "w", encoding="utf-8") as f:
                    f.write("#include <gc.h>\nint main(void) { GC_INIT(); return GC_MALLOC(8) == 0; }\n")
                p = subprocess.run([derleyici, "-std=c11", c_yolu, "-o", os.path.join(dizin, "gc_dene"), "-lgc"],
                                   capture_output=True, timeout=30, stdin=subprocess.DEVNULL)
                sonuc = p.returncode == 0
        except (OSError, subprocess.SubprocessError):
            sonuc = False
        _GC_DURUMU[derleyici] = sonuc
    return _GC_DURUMU[derleyici]


def derle_cli(dosya_yolu, cikti=None, yalnizca_c=False, sozlesmesiz=False):
    """
    'petek derle' alt komutunu yürütür.
    Çıkış kodu: 0 (başarı), 1 (hata).
    """
    if not os.path.exists(dosya_yolu):
        print(f"{boya('[Hata]', '1;31', renkli_mi())} '{dosya_yolu}' dosyası bulunamadı.", file=sys.stderr)
        return 1

    try:
        with open(dosya_yolu, "r", encoding="utf-8") as f:
            kaynak_kod = f.read()
    except Exception as e:
        print(f"{boya('[Dosya Okuma Hatası]', '1;31', renkli_mi())} {dosya_hatasi_satiri('dosyası okunamadı', dosya_yolu, e, renkli_mi())}", file=sys.stderr)
        return 1

    try:
        c_kod = c_uret(kaynak_kod, dosya_adi=dosya_yolu, sozlesmesiz=sozlesmesiz)
    except PetekHatasi as ph:
        if ph.dosya_adi in (None, "", "<kod>"):
            ph.dosya_adi = dosya_yolu
        if not ph.kaynak_kod:
            ph.kaynak_kod = kaynak_kod
        print(ph.bicimlendir(renkli_mi()), file=sys.stderr)
        return 1
    except Exception as e:
        print(f"{boya('[Üretim Hatası]', '1;31', renkli_mi())} {uretim_hatasi_iletisi(e)}", file=sys.stderr)
        return 1

    kok = dosya_yolu[:-4] if dosya_yolu.endswith(".bal") else dosya_yolu
    c_yolu = kok + ".c"

    try:
        with open(c_yolu, "w", encoding="utf-8") as f:
            f.write(c_kod)
    except Exception as e:
        print(f"{boya('[C Dosyası Yazma Hatası]', '1;31', renkli_mi())} {dosya_hatasi_satiri('dosyasına yazılamadı', c_yolu, e, renkli_mi())}", file=sys.stderr)
        return 1

    if yalnizca_c:
        print(f"C dosyası üretildi: {c_yolu}")
        return 0

    derleyici = c_derleyici_bul()
    if not derleyici:
        print(f"PATH'te C derleyicisi (cc, gcc, clang) bulunamadı. Yalnızca .c dosyası üretildi: {c_yolu}")
        return 0

    ikili_yolu = cikti if cikti else kok
    cmd = [derleyici, "-std=c11", "-O2", "-ffp-contract=off", "-fno-fast-math", c_yolu, "-o", ikili_yolu, "-lm"]
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL)
        if p.returncode != 0:
            print(f"{boya('[C Derleme Hatası]', '1;31', renkli_mi())} Derleyici '{derleyici}' hata verdi:", file=sys.stderr)
            print(p.stderr or p.stdout, file=sys.stderr)
            return 1
    except subprocess.TimeoutExpired:
        print(f"{boya('[Zaman Aşımı]', '1;31', renkli_mi())} C derleme işlemi 60 saniyeyi aştı.", file=sys.stderr)
        return 1
    except Exception as e:
        print(f"{boya('[Derleme Çağrı Hatası]', '1;31', renkli_mi())} {istisna_turkce(e)}", file=sys.stderr)
        return 1

    return 0


# =============================================================================
# EĞİTİM KİPİ TÜR ÇIKARIMLI C ARKA UCU (Aşama 1)
# =============================================================================

from petek.tur_cikarimi import (
    TurCikarici,
    TurCikarimHatasi,
    TamTur,
    GercekTur,
    KesirTur,
    DegerTur,
    MantikTur,
    MetinTur,
    ListeTur,
    KumeTur,
    KumeListesiDugumu,
    SozlukTur,
    KayitSozlukTur,
    DOSYA_BILGISI_TUR,
    KOMUT_SONUCU_TUR,
    KalipTur,
    BosTur,
    BosDegerTur,
    BosDondurTur,
    BelkiTur,
    IslevTur,
    KisaIslevOrnegi,
    TuzakDugumu,
    OrtaklikGeciciDugumu,
    ModulBlokDugumu,
    belkisiz,
    yan_etkili_mi,
    sira_serbest_mi,
    yakala_atamasi,
)


def c_egitim_metin_kacir(s):
    if not isinstance(s, str):
        s = str(s)
    return (
        s.replace("\\", "\\\\")
        .replace('"', '\\"')
        .replace("\n", "\\n")
        .replace("\t", "\\t")
        .replace("\r", "\\r")
    )


C_EGITIM_ON = r"""/* Petek Eğitim Kipi C Çalışma Zamanı Yardımcıları */
#if !defined(_POSIX_C_SOURCE)
#define _POSIX_C_SOURCE 200809L
#endif
#include <stdio.h>
#include <setjmp.h>
#include <stdint.h>
#include <inttypes.h>
#include <stdbool.h>
#include <math.h>
#include <string.h>
#include <stdlib.h>
#if defined(__unix__) || defined(__APPLE__)
#include <sys/resource.h>
#endif

static int p_egitim_argc = 0;
static char **p_egitim_argv = NULL;

#if defined(__GNUC__) || defined(__clang__)
#define P_NORETURN __attribute__((noreturn))
#else
#define P_NORETURN
#endif

/* Bellek: libgc (Boehm-Demers-Weiser çöp toplayıcısı) bulunursa 'petek derle' -DP_GC -lgc ile derler; erişilemez
   olan bellek program çalışırken geri kazanılır (döngüde geçici liste ya da metin kuran program büyümez). libgc
   yoksa arena: ayrılan bellek program bitene kadar geri verilmez. Çöp toplayıcı yığını, statik değişkenleri ve
   kendi ayırdığı belleği tarar; malloc belleğine ya da gizlenmiş göstericiye (XOR, kaydırma) program verisi
   konmamalıdır. Gösterici içermeyen bellek (metin baytları, sayı dizileri) _atomik ile ayrılır, taranmaz. */
#ifdef P_GC
#define GC_IGNORE_WARN  /* libgc'nin İngilizce uyarıları ("Repeated allocation of very large block") çıktıya karışmasın */
#include <gc.h>

static void p_bellek_baslat(void) { GC_INIT(); }

static void* p_egitim_arena_alloc(size_t size) {
    void *ptr = GC_MALLOC(size ? size : 1);
    if (!ptr) {
        fprintf(stderr, "Bellek yetersiz!\n");
        exit(1);
    }
    return ptr;
}

static void* p_egitim_arena_alloc_atomik(size_t size) {
    void *ptr = GC_MALLOC_ATOMIC(size ? size : 1);
    if (!ptr) {
        fprintf(stderr, "Bellek yetersiz!\n");
        exit(1);
    }
    return ptr;
}

static void p_egitim_arena_free_all(void) {}
#else
static void p_bellek_baslat(void) {}

/* Arena Bellek Ayırıcı */
typedef struct p_egitim_arena_chunk {
    struct p_egitim_arena_chunk *next;
    size_t capacity;
    size_t used;
    char data[];
} p_egitim_arena_chunk;

static p_egitim_arena_chunk *p_egitim_arena_head = NULL;

static void* p_egitim_arena_alloc(size_t size) {
    size = (size + 7) & ~7;
    if (p_egitim_arena_head == NULL || p_egitim_arena_head->used + size > p_egitim_arena_head->capacity) {
        size_t cap = 65536;
        if (size > cap) cap = size;
        p_egitim_arena_chunk *chunk = (p_egitim_arena_chunk*)malloc(sizeof(p_egitim_arena_chunk) + cap);
        if (!chunk) {
            fprintf(stderr, "Bellek yetersiz!\n");
            exit(1);
        }
        chunk->capacity = cap;
        chunk->used = 0;
        chunk->next = p_egitim_arena_head;
        p_egitim_arena_head = chunk;
    }
    void *ptr = p_egitim_arena_head->data + p_egitim_arena_head->used;
    p_egitim_arena_head->used += size;
    return ptr;
}

static void* p_egitim_arena_alloc_atomik(size_t size) { return p_egitim_arena_alloc(size); }

static void p_egitim_arena_free_all(void) {
    p_egitim_arena_chunk *c = p_egitim_arena_head;
    while (c) {
        p_egitim_arena_chunk *next = c->next;
        free(c);
        c = next;
    }
    p_egitim_arena_head = NULL;
}
#endif

/* Hata ve Tuzak Raporlama */
extern const char *p_egitim_dosya_adi;
extern const char **p_egitim_kaynak_satirlari;
extern int p_egitim_kaynak_satir_sayisi;

typedef struct p_kaynak_baglam {
    const char *dosya_adi;
    const char **satirlar;
    int satir_sayisi;
} p_kaynak_baglam;

static inline p_kaynak_baglam p_kaynak_degistir(const p_kaynak_baglam *yeni) {
    p_kaynak_baglam eski = { p_egitim_dosya_adi, p_egitim_kaynak_satirlari, p_egitim_kaynak_satir_sayisi };
    p_egitim_dosya_adi = yeni->dosya_adi;
    p_egitim_kaynak_satirlari = yeni->satirlar;
    p_egitim_kaynak_satir_sayisi = yeni->satir_sayisi;
    return eski;
}

static inline void p_kaynak_geri_yukle(p_kaynak_baglam eski) {
    p_egitim_dosya_adi = eski.dosya_adi;
    p_egitim_kaynak_satirlari = eski.satirlar;
    p_egitim_kaynak_satir_sayisi = eski.satir_sayisi;
}

/* dene/yakala: açık dene gövdelerinin çerçeve yığını (en içteki en üstte). Yorumlayıcı denetim akışı ve zaman aşımı
   dışındaki her hatayı yakalar; yakala değişkenine hatanın iletisi bağlanır (calisma.hata_metni). Bilinen fark
   tuzakları yakalanmaz (yorumlayıcı orada hata vermezdi): "Taşma Hatası" türü ve iletisinde "derlenmiş program"
   geçenler. Kural: derlenmiş programa özgü her tuzak iletisi bu ibarelerden birini taşımalıdır. */
typedef struct p_dene_cerceve {
    jmp_buf nokta;
    struct p_dene_cerceve *onceki;
    const char *dosya_adi;
    const char **kaynak_satirlari;
    int kaynak_satir_sayisi;
} p_dene_cerceve;
static p_dene_cerceve *p_dene_ust = NULL;
/* Yakalanan hatanın iletisi statik bellekte: çerçeve yereli setjmp ile longjmp arasında değişmesin (C11 7.13.2.1);
   yakala gövdesinin ilk deyimi onu değişkene alır. */
static const char *p_dene_ileti = "";

static P_NORETURN void p_egitim_tuzak(const char *tur_adi, const char *mesaj, int satir, int sutun, const char *ipucu) {
    if (p_dene_ust != NULL && strcmp(tur_adi, "Taşma Hatası") != 0 && strstr(mesaj, "erlenmiş program") == NULL) {
        p_dene_cerceve *c = p_dene_ust;
        size_t n = strlen(mesaj);
        char *kopya = (char*)p_egitim_arena_alloc_atomik(n + 1);  /* ileti yığın tamponunda olabilir */
        memcpy(kopya, mesaj, n + 1);
        p_dene_ileti = kopya;
        p_egitim_dosya_adi = c->dosya_adi;
        p_egitim_kaynak_satirlari = c->kaynak_satirlari;
        p_egitim_kaynak_satir_sayisi = c->kaynak_satir_sayisi;
        p_dene_ust = c->onceki;
        longjmp(c->nokta, 1);
    }
    fflush(stdout);
    int r = p_renkli();
    const char *sari = r ? "\033[1;33m" : "", *kalin = r ? "\033[1m" : "", *mavi = r ? "\033[36m" : "";
    const char *yesil = r ? "\033[1;32m" : "", *sifir = r ? "\033[0m" : "";
    fprintf(stderr, "%s\xf0\x9f\x90\x9d [Petek %s] %s", sari, tur_adi, p_egitim_dosya_adi);
    if (satir > 0) {
        fprintf(stderr, " - Satır %d", satir);
        if (sutun > 0) fprintf(stderr, ", Sütun %d", sutun);
    }
    fprintf(stderr, "%s\n  %s%s%s\n", sifir, kalin, mesaj, sifir);
    if (satir > 0 && satir <= p_egitim_kaynak_satir_sayisi) {
        const char *kod_satiri = p_egitim_kaynak_satirlari[satir - 1];
        char satir_no[32];
        snprintf(satir_no, sizeof(satir_no), "%d | ", satir);
        fprintf(stderr, "  %s%s%s%s\n", mavi, satir_no, sifir, kod_satiri);
        if (sutun > 0) {
            int no_len = (int)strlen(satir_no);
            int bosluk_adet = no_len + sutun - 1;
            fprintf(stderr, "  ");
            for (int i = 0; i < bosluk_adet; i++) fputc(' ', stderr);
            fprintf(stderr, "%s^%s\n", sari, sifir);
        }
    }
    if (ipucu && ipucu[0]) {
        fprintf(stderr, "  %s\xf0\x9f\x8d\xaf Petek İpucu:%s %s\n", yesil, sifir, ipucu);
    }
    fflush(stderr);
    exit(1);
}

/* Çoklu atamada çözme (a, b = liste): uzunluk hedef sayısını tutmazsa yorumlayıcının iletisiyle tuzak. */
static inline void p_egitim_coz_denetle(int64_t uzunluk, int64_t hedef, int metin_mi, int satir, int sutun) {
    if (uzunluk == hedef) return;
    char msg[192], ip[160];
    if (metin_mi) {
        snprintf(msg, sizeof(msg), "Çözülecek metinde %" PRId64 " karakter var, ancak %" PRId64 " hedef verildi.", uzunluk, hedef);
        snprintf(ip, sizeof(ip), "Sol tarafta tam %" PRId64 " hedef yaz veya metin uzunluğunu denetle.", uzunluk);
    } else {
        snprintf(msg, sizeof(msg), "Çözülecek listede %" PRId64 " öğe var, ancak %" PRId64 " hedef verildi.", uzunluk, hedef);
        snprintf(ip, sizeof(ip), "Sol tarafta tam %" PRId64 " hedef yaz veya liste uzunluğunu denetle.", uzunluk);
    }
    p_egitim_tuzak("Çalışma Zamanı Hatası", msg, satir, sutun, ip);
}

/* Yığın koruması: çok derin ya da sonsuz özyineleme yığını taşırıp programı iletisiz çökertmez, açık iletiyle durur.
   Her işlev girişinde çerçevenin main'e uzaklığı yığın sınırının 3/4'üyle karşılaştırılır (kalan pay ortam değişkenleri
   ve tuzak yolu için; sınırsız yığında 6 MB). Sınır yorumlayıcınınkinden
   (yaklaşık 2.000 iç içe çağrı) farklı olduğundan bilinen farktır ve dene ile yakalanmaz. Kuyruk çağrısı döngüye
   çevrilip program sonsuza dek dönmesin diye derleme -fno-optimize-sibling-calls ile yapılır. */
#if defined(__has_builtin)
#if __has_builtin(__builtin_stack_address)
#define P_YIGIN_ADRESI() ((uintptr_t)__builtin_stack_address())  /* çerçeve göstericisi gerektirmez: ~%2 ek yük */
#endif
#endif
#if !defined(P_YIGIN_ADRESI) && (defined(__GNUC__) || defined(__clang__))
#define P_YIGIN_ADRESI() ((uintptr_t)__builtin_frame_address(0))
#endif
#ifndef P_YIGIN_ADRESI
#define P_YIGIN_ADRESI() ((uintptr_t)0)
#endif
/* Yığın aşağı doğru büyür: bu adresin altına inen işlev tuzağa düşer (0: koruma kapalı). */
static uintptr_t p_yigin_alt = 0;

static void p_yigin_baslat(uintptr_t taban) {
    uintptr_t sinir = (uintptr_t)6 * 1024 * 1024;
#if defined(__unix__) || defined(__APPLE__)
    struct rlimit r;
    if (getrlimit(RLIMIT_STACK, &r) == 0 && r.rlim_cur != RLIM_INFINITY) sinir = (uintptr_t)(r.rlim_cur / 4 * 3);
#endif
    p_yigin_alt = taban > sinir ? taban - sinir : 0;
}

static P_NORETURN void p_yigin_tasti(const char *islev_adi, int satir, int sutun) {
    size_t n = strlen(islev_adi) + 128;
    char *ileti = (char*)p_egitim_arena_alloc_atomik(n);
    snprintf(ileti, n, "'%s' işlevi kendini çok fazla çağırdı; derlenmiş programın yığın sınırı aşıldı.", islev_adi);
    p_egitim_tuzak("Çalışma Zamanı Hatası", ileti, satir, sutun,
                   "Durma koşulu eksik olabilir mi? Özyinelemeli işlev, kendini yeniden çağırmadan önce "
                   "'eğer n <= 1 ise döndür 1' gibi bir bitiş durumunu denetlemelidir.");
}

#define P_YIGIN_DENETLE(ad, satir, sutun) do { \
        if (P_YIGIN_ADRESI() < p_yigin_alt) p_yigin_tasti((ad), (satir), (sutun)); \
    } while (0)

/* 64-bit Taşma Korumalı Tamsayı Aritmetiği */
static inline int64_t p_egitim_topla_tam(int64_t a, int64_t b, int satir, int sutun) {
    int64_t res;
    if (__builtin_add_overflow(a, b, &res)) {
        char msg[128];
        snprintf(msg, sizeof(msg), "Tam sayı 64 bit sınırını aştı: %" PRId64 " + %" PRId64, a, b);
        p_egitim_tuzak("Taşma Hatası", msg, satir, sutun, "Bu programı yorumlayıcıda çalıştırabilirsin: petek program.bal (orada tam sayılar sınırsızdır)");
    }
    return res;
}

static inline int64_t p_egitim_cikar_tam(int64_t a, int64_t b, int satir, int sutun) {
    int64_t res;
    if (__builtin_sub_overflow(a, b, &res)) {
        char msg[128];
        snprintf(msg, sizeof(msg), "Tam sayı 64 bit sınırını aştı: %" PRId64 " - %" PRId64, a, b);
        p_egitim_tuzak("Taşma Hatası", msg, satir, sutun, "Bu programı yorumlayıcıda çalıştırabilirsin: petek program.bal (orada tam sayılar sınırsızdır)");
    }
    return res;
}

static inline int64_t p_egitim_carp_tam(int64_t a, int64_t b, int satir, int sutun) {
    int64_t res;
    if (__builtin_mul_overflow(a, b, &res)) {
        char msg[128];
        snprintf(msg, sizeof(msg), "Tam sayı 64 bit sınırını aştı: %" PRId64 " * %" PRId64, a, b);
        p_egitim_tuzak("Taşma Hatası", msg, satir, sutun, "Bu programı yorumlayıcıda çalıştırabilirsin: petek program.bal (orada tam sayılar sınırsızdır)");
    }
    return res;
}

static inline int64_t p_egitim_eksi_tam(int64_t a, int satir, int sutun) {
    if (a == INT64_MIN) {
        p_egitim_tuzak("Taşma Hatası", "Tam sayı 64 bit sınırını aştı: -a", satir, sutun, "Bu programı yorumlayıcıda çalıştırabilirsin: petek program.bal (orada tam sayılar sınırsızdır)");
    }
    return -a;
}


static inline int64_t p_egitim_en_buyuk_tam(int64_t a, int64_t b) { return a > b ? a : b; }
static inline int64_t p_egitim_en_kucuk_tam(int64_t a, int64_t b) { return a < b ? a : b; }

static inline int64_t p_egitim_tam_bol_tam(int64_t a, int64_t b, int satir, int sutun) {
    if (b == 0) {
        p_egitim_tuzak("Çalışma Zamanı Hatası", "Sıfıra bölme hatası.", satir, sutun, NULL);
    }
    if (a == INT64_MIN && b == -1) {
        p_egitim_tuzak("Taşma Hatası", "Tam sayı 64 bit sınırını aştı: //", satir, sutun, "Bu programı yorumlayıcıda çalıştırabilirsin: petek program.bal (orada tam sayılar sınırsızdır)");
    }
    int64_t q = a / b;
    int64_t r = a % b;
    if ((r != 0) && ((a < 0) ^ (b < 0))) {
        q--;
    }
    return q;
}


static inline int64_t p_egitim_mod_tam(int64_t a, int64_t b, int satir, int sutun) {
    if (b == 0) {
        p_egitim_tuzak("Çalışma Zamanı Hatası", "Sıfıra göre mod alınamaz.", satir, sutun, NULL);
    }
    if (b == -1) return 0;  /* INT64_MIN % -1 C'de tanımsız; sonuç her zaman 0 */
    int64_t r = a % b;
    if ((r != 0) && ((a < 0) ^ (b < 0))) {
        r += b;
    }
    return r;
}


static P_NORETURN __attribute__((unused)) void p_egitim_us_tasti(int64_t taban, int64_t us, int satir, int sutun) {
    char msg[128];
    snprintf(msg, sizeof(msg), "Tam sayı 64 bit sınırını aştı: %" PRId64 " ** %" PRId64, taban, us);
    p_egitim_tuzak("Taşma Hatası", msg, satir, sutun, "Bu programı yorumlayıcıda çalıştırabilirsin: petek program.bal (orada tam sayılar sınırsızdır)");
}

static inline int64_t p_egitim_us_tam(int64_t taban, int64_t us, int satir, int sutun) {
    if (us < 0) {
        /* Eğitim kipinde 2 ** -1 = 0.5 olur; tam sayı sonucunda sessizce 0 vermek yerine tuzak */
        p_egitim_tuzak("Çalışma Zamanı Hatası", "Negatif üs derlenmiş programda tam sayı sonucu veremez.", satir, sutun, "Üssü gerçek sayı yap (ör. 2 ** -1.0) ya da yorumlayıcıda çalıştır: petek program.bal");
    }
    int64_t r = 1;
    int64_t b = taban;
    int64_t e = us;
    while (e > 0) {
        if (e & 1) {
            if (__builtin_mul_overflow(r, b, &r)) p_egitim_us_tasti(taban, us, satir, sutun);
        }
        e >>= 1;
        if (e > 0) {
            if (__builtin_mul_overflow(b, b, &b)) p_egitim_us_tasti(taban, us, satir, sutun);
        }
    }
    return r;
}


/* Sayı Metinleştirme (calisma.sayi_metinlestir ile birebir: 15 basamak, sondaki sıfırlar atılır, bilimsel gösterim yok) */


/* sayı(metin) için ortak ön işlem (yerlesik_sayi): kırpma, tek virgül ondalık ayırıcıdır. Sonuç arenada;
   *noktali: '.' içeriyor mu. Geçersiz tamsayı yazımı ya da boş metin -> NULL. */
static char* p_sayi_metni_hazirla(const char *ham, bool *noktali) {
    const char *s = ham ? ham : "";
    const char *bas = s;
    while (*bas && strchr(" \t\n\r\v\f", *bas)) bas++;
    const char *son = bas + strlen(bas);
    while (son > bas && strchr(" \t\n\r\v\f", son[-1])) son--;
    size_t n = (size_t)(son - bas);
    char *t = (char*)p_egitim_arena_alloc_atomik(n + 1);
    memcpy(t, bas, n);
    t[n] = '\0';
    size_t virgul = 0, nokta = 0;
    for (size_t i = 0; i < n; i++) { if (t[i] == ',') virgul++; else if (t[i] == '.') nokta++; }
    if (virgul == 1 && nokta == 0) { for (size_t i = 0; i < n; i++) if (t[i] == ',') t[i] = '.'; nokta = 1; }
    *noktali = nokta > 0;
    return t;
}

static P_NORETURN void p_sayi_metni_gecersiz(const char *ham, int satir, int sutun) {
    const char *s = ham ? ham : "";
    size_t ml = strlen(s) + 64;
    char *msg = (char*)p_egitim_arena_alloc_atomik(ml);
    snprintf(msg, ml, "'%s' bir sayıya dönüştürülemedi.", s);
    p_egitim_tuzak("Çalışma Zamanı Hatası", msg, satir, sutun, "Metnin yalnızca rakamlardan oluştuğundan emin ol.");
}

static inline P_NORETURN void p_yazidan_sayi_gecersiz(const char *ham, int satir, int sutun) {
    const char *s = ham ? ham : "";
    size_t ml = strlen(s) + 80;
    char *msg = (char*)p_egitim_arena_alloc_atomik(ml);
    snprintf(msg, ml, "'%s' geçerli bir Türkçe sayı okunuşu değil.", s);
    p_egitim_tuzak("Çalışma Zamanı Hatası", msg, satir, sutun, NULL);
}

/* "[+-]rakamlar" -> int64 (int(metin)); taşmada 64 bit tuzağı, geçersizde NULL dönüşü yerine yanlış */
static bool p_tam_metni_coz(const char *t, int64_t *sonuc, int satir, int sutun) {
    size_t i = 0;
    bool negatif = false;
    if (t[i] == '+' || t[i] == '-') { negatif = (t[i] == '-'); i++; }
    if (!(t[i] >= '0' && t[i] <= '9')) return false;
    const uint64_t sinir = negatif ? (uint64_t)INT64_MAX + 1u : (uint64_t)INT64_MAX;
    uint64_t deger = 0;
    for (; t[i]; i++) {
        if (!(t[i] >= '0' && t[i] <= '9')) return false;
        uint64_t r = (uint64_t)(t[i] - '0');
        if (deger > (sinir - r) / 10u) {
            p_egitim_tuzak("Taşma Hatası", "Tam sayı 64 bit sınırını aştı: sayı()", satir, sutun, "Bu programı yorumlayıcıda çalıştırabilirsin: petek program.bal (orada tam sayılar sınırsızdır)");
        }
        deger = deger * 10u + r;
    }
    if (!negatif) *sonuc = (int64_t)deger;
    else if (deger == (uint64_t)INT64_MAX + 1u) *sonuc = INT64_MIN;
    else *sonuc = -(int64_t)deger;
    return true;
}

static inline int64_t p_egitim_mutlak_tam(int64_t v, int satir, int sutun) {
    if (v == INT64_MIN) {
        p_egitim_tuzak("Taşma Hatası", "Tam sayı 64 bit sınırını aştı: mutlak", satir, sutun, "Bu programı yorumlayıcıda çalıştırabilirsin: petek program.bal");
    }
    return v < 0 ? -v : v;
}

/* UTF-8 kod noktası okuyucu (ön kısım için; son kısımdaki p_utf8_sonraki_cp ile aynı) */
static uint32_t p_utf8_sonraki_cp_on(const char **ps) {
    const unsigned char *s = (const unsigned char*)*ps;
    uint32_t cp;
    if (*s < 0x80) cp = *s++;
    else if ((*s & 0xE0) == 0xC0) { cp = (uint32_t)(*s++ & 0x1F) << 6; if (*s) cp |= (*s++ & 0x3F); }
    else if ((*s & 0xF0) == 0xE0) { cp = (uint32_t)(*s++ & 0x0F) << 12; if (*s) cp |= (uint32_t)(*s++ & 0x3F) << 6; if (*s) cp |= (*s++ & 0x3F); }
    else if ((*s & 0xF8) == 0xF0) { cp = (uint32_t)(*s++ & 0x07) << 18; if (*s) cp |= (uint32_t)(*s++ & 0x3F) << 12; if (*s) cp |= (uint32_t)(*s++ & 0x3F) << 6; if (*s) cp |= (*s++ & 0x3F); }
    else cp = *s++;
    *ps = (const char*)s;
    return cp;
}

/* Yazıyla sayı (calisma.yazidan_sayiya_cevir ile birebir): "kırk iki", "eksi üç tam onda beş",
   "üç virgül sıfır beş", "yüzde yirmi beş". Çözümleyici yalnız parçaları bulur; sayıya arka uç çevirir. */
typedef struct {
    int bicim;               /* 0: tam, 1: tam + pay/10^basamak ("tam"), 2: ondalık yazı (virgül/nokta), 3: pay/10^basamak */
    bool negatif;
    unsigned __int128 tam, pay;
    int basamak;
    char *ondalik;           /* biçim 2: "TAM.KESİR" ya da "TAM" */
} p_yazi_sayisi;

static const char *P_YAZI_BIRLER[] = {"bir", "iki", "uc", "dort", "bes", "alti", "yedi", "sekiz", "dokuz"};
static const char *P_YAZI_ONLAR[] = {"on", "yirmi", "otuz", "kirk", "elli", "altmis", "yetmis", "seksen", "doksan"};
static const char *P_YAZI_OLCEKLER[] = {"bin", "milyon", "milyar", "trilyon", "katrilyon", "kentilyon"};
static const char *P_YAZI_KESIR_TEK[] = {"onda", "yuzde", "binde", "milyonda", "milyarda", "trilyonda", "katrilyonda"};
static const int P_YAZI_KESIR_TEK_B[] = {1, 2, 3, 6, 9, 12, 15};
static const char *P_YAZI_KESIR_IKILI[] = {"binde", "milyonda", "milyarda", "trilyonda"};
static const int P_YAZI_KESIR_ON_B[] = {4, 7, 10, 13};
static const int P_YAZI_KESIR_YUZ_B[] = {5, 8, 11, 14};

static int p_yazi_bul(const char *k, const char **tablo, int n) {
    for (int i = 0; i < n; i++) if (strcmp(k, tablo[i]) == 0) return i;
    return -1;
}

static unsigned __int128 p_on_uzeri(int n) {
    unsigned __int128 r = 1;
    while (n-- > 0) r *= 10u;
    return r;
}

static void p_u128_metin(unsigned __int128 v, char *out) {
    char t[48];
    int n = 0;
    do { t[n++] = (char)('0' + (int)(v % 10u)); v /= 10u; } while (v > 0);
    for (int i = 0; i < n; i++) out[i] = t[n - 1 - i];
    out[n] = '\0';
}

/* _kelimelerden_pozitif_tamsayi */
static bool p_yazi_pozitif(char **k, int n, unsigned __int128 *sonuc) {
    if (n == 0) return false;
    if (n == 1 && strcmp(k[0], "sifir") == 0) { *sonuc = 0; return true; }
    for (int i = 0; i < n; i++) if (strcmp(k[i], "sifir") == 0) return false;
    unsigned __int128 toplam = 0, son_olcek = 0 /* 0: sonsuz */, grup = 0;
    int asama = 0;      /* 0: grup başı, 1: yüzler sonrası, 2: onlar sonrası, 3: birler sonrası */
    int bekleyen = -1;  /* -1: yok */
    for (int i = 0; i < n; i++) {
        int b = p_yazi_bul(k[i], P_YAZI_BIRLER, 9);
        if (b >= 0) {
            if (asama == 0 && bekleyen < 0) bekleyen = b + 1;
            else if ((asama == 1 || asama == 2) && bekleyen < 0) { grup += (unsigned)(b + 1); asama = 3; }
            else return false;
            continue;
        }
        if (strcmp(k[i], "yuz") == 0) {
            if (asama != 0) return false;
            grup += (unsigned __int128)(bekleyen >= 0 ? bekleyen : 1) * 100u;
            bekleyen = -1;
            asama = 1;
            continue;
        }
        int o = p_yazi_bul(k[i], P_YAZI_ONLAR, 9);
        if (o >= 0) {
            if (bekleyen >= 0 || (asama != 0 && asama != 1)) return false;
            grup += (unsigned __int128)(o + 1) * 10u;
            asama = 2;
            continue;
        }
        int ol = p_yazi_bul(k[i], P_YAZI_OLCEKLER, 6);
        if (ol >= 0) {
            if (bekleyen >= 0) { grup += (unsigned)bekleyen; bekleyen = -1; asama = 3; }
            unsigned __int128 olcek = p_on_uzeri(3 * (ol + 1));
            if (son_olcek != 0 && olcek >= son_olcek) return false;
            if (grup == 0) {
                if (ol == 0) grup = 1;
                else return false;
            }
            toplam += grup * olcek;
            son_olcek = olcek;
            grup = 0;
            asama = 0;
            continue;
        }
        return false;
    }
    if (bekleyen >= 0) grup += (unsigned)bekleyen;
    *sonuc = toplam + grup;
    return true;
}

/* _kesir_olcegi_ayristir: kesir ölçeği ve pay kelimelerinin başı */
static bool p_yazi_kesir_olcegi_mi(char **k, int n, int *basamak, int *kalan_bas) {
    if (n >= 2 && (strcmp(k[0], "on") == 0 || strcmp(k[0], "yuz") == 0)) {
        int j = p_yazi_bul(k[1], P_YAZI_KESIR_IKILI, 4);
        if (j >= 0) {
            *basamak = strcmp(k[0], "on") == 0 ? P_YAZI_KESIR_ON_B[j] : P_YAZI_KESIR_YUZ_B[j];
            *kalan_bas = 2;
            return true;
        }
    }
    if (n >= 1) {
        int j = p_yazi_bul(k[0], P_YAZI_KESIR_TEK, 7);
        if (j >= 0) { *basamak = P_YAZI_KESIR_TEK_B[j]; *kalan_bas = 1; return true; }
    }
    return false;
}

static bool p_yazidan_sayi(const char *ham, p_yazi_sayisi *y) {
    memset(y, 0, sizeof(*y));
    /* ascii_katla(metin.strip()): Türkçe küçük harf + ç ğ ı ö ş ü katlaması; boşlukla kelimelere ayır */
    const char *s = ham ? ham : "";
    size_t n = strlen(s);
    char *t = (char*)p_egitim_arena_alloc_atomik(n + 1);
    size_t o = 0;
    for (size_t i = 0; i < n; ) {
        unsigned char c = (unsigned char)s[i];
        if (c < 0x80) { t[o++] = (char)((c >= 'A' && c <= 'Z') ? c + 32 : c); i++; continue; }
        const char *p = s + i;
        uint32_t cp = p_utf8_sonraki_cp_on(&p);
        size_t uz = (size_t)(p - (s + i));
        char k = 0;
        switch (cp) {
            case 0xC7: case 0xE7: k = 'c'; break;      /* Ç ç */
            case 0x11E: case 0x11F: k = 'g'; break;    /* Ğ ğ */
            case 0x130: case 0x131: k = 'i'; break;    /* İ ı */
            case 0xD6: case 0xF6: k = 'o'; break;      /* Ö ö */
            case 0x15E: case 0x15F: k = 's'; break;    /* Ş ş */
            case 0xDC: case 0xFC: k = 'u'; break;      /* Ü ü */
        }
        if (k) t[o++] = k;
        else { memcpy(t + o, s + i, uz); o += uz; }
        i += uz;
    }
    t[o] = '\0';
    char **kel = (char**)p_egitim_arena_alloc(sizeof(char*) * (o / 2 + 2));
    int nk = 0;
    char *q = t;
    while (*q) {
        while (*q && strchr(" \t\n\r\v\f", *q)) *q++ = '\0';
        if (!*q) break;
        kel[nk++] = q;
        while (*q && !strchr(" \t\n\r\v\f", *q)) q++;
    }
    if (nk == 0) return false;
    char **k = kel;
    y->negatif = false;
    if (strcmp(k[0], "eksi") == 0) { y->negatif = true; k++; nk--; }
    else if (strcmp(k[0], "arti") == 0) { k++; nk--; }
    if (nk == 0) return false;

    /* 1. '... tam <kesir ölçeği> ...' */
    int tam_sayisi = 0, tam_yeri = -1;
    for (int i = 0; i < nk; i++) if (strcmp(k[i], "tam") == 0) { if (tam_yeri < 0) tam_yeri = i; tam_sayisi++; }
    if (tam_sayisi > 0) {
        if (tam_sayisi > 1 || tam_yeri == 0 || tam_yeri == nk - 1) return false;
        if (!p_yazi_pozitif(k, tam_yeri, &y->tam)) return false;
        int basamak, kalan_bas;
        if (!p_yazi_kesir_olcegi_mi(k + tam_yeri + 1, nk - tam_yeri - 1, &basamak, &kalan_bas)) return false;
        int pay_bas = tam_yeri + 1 + kalan_bas;
        if (pay_bas >= nk || !p_yazi_pozitif(k + pay_bas, nk - pay_bas, &y->pay)) return false;
        if (y->pay >= p_on_uzeri(basamak)) return false;
        y->bicim = 1;
        y->basamak = basamak;
        return true;
    }

    /* 2. '... virgül ...' ya da '... nokta ...' */
    int virgul = 0, nokta = 0, ayirici_yeri = -1;
    for (int i = 0; i < nk; i++) {
        if (strcmp(k[i], "virgul") == 0) { virgul++; if (ayirici_yeri < 0) ayirici_yeri = i; }
        else if (strcmp(k[i], "nokta") == 0) { nokta++; if (ayirici_yeri < 0) ayirici_yeri = i; }
    }
    if (virgul && nokta) return false;
    if (virgul || nokta) {
        if (virgul > 1 || nokta > 1 || ayirici_yeri == 0 || ayirici_yeri == nk - 1) return false;
        if (!p_yazi_pozitif(k, ayirici_yeri, &y->tam)) return false;
        char **kesir = k + ayirici_yeri + 1;
        int nkes = nk - ayirici_yeri - 1;
        int sifir = 0;
        while (sifir < nkes && strcmp(kesir[sifir], "sifir") == 0) sifir++;
        char tb[48];
        p_u128_metin(y->tam, tb);
        y->ondalik = (char*)p_egitim_arena_alloc_atomik(strlen(tb) + (size_t)nkes + 64);
        if (sifir == nkes) {
            strcpy(y->ondalik, tb);
        } else {
            unsigned __int128 pay;
            char *kb = (char*)p_egitim_arena_alloc_atomik((size_t)nkes + 64);
            if (p_yazi_pozitif(kesir + sifir, nkes - sifir, &pay)) {
                char pb[48];
                p_u128_metin(pay, pb);
                int m = 0;
                for (int i = 0; i < sifir; i++) kb[m++] = '0';
                strcpy(kb + m, pb);
            } else {
                /* Tek tek rakam okunuşu ('üç virgül bir dört' -> 3.14) */
                int m = 0;
                for (int i = 0; i < nkes; i++) {
                    if (strcmp(kesir[i], "sifir") == 0) kb[m++] = '0';
                    else {
                        int b = p_yazi_bul(kesir[i], P_YAZI_BIRLER, 9);
                        if (b < 0) return false;
                        kb[m++] = (char)('1' + b);
                    }
                }
                kb[m] = '\0';
            }
            sprintf(y->ondalik, "%s.%s", tb, kb);
        }
        y->bicim = 2;
        return true;
    }

    /* 3. Doğrudan kesir ölçeği ('onda beş', 'yüzde yirmi beş') */
    int basamak, kalan_bas;
    if (p_yazi_kesir_olcegi_mi(k, nk, &basamak, &kalan_bas)) {
        if (kalan_bas >= nk || !p_yazi_pozitif(k + kalan_bas, nk - kalan_bas, &y->pay)) return false;
        if (y->pay >= p_on_uzeri(basamak)) return false;
        y->bicim = 3;
        y->basamak = basamak;
        return true;
    }

    /* 4. Tam sayı */
    if (!p_yazi_pozitif(k, nk, &y->tam)) return false;
    y->bicim = 0;
    return true;
}
"""
C_EGITIM_ON = C_EGITIM_ON.replace('static const char *p_dene_ileti = "";\n',
                                  C_RENK_KARARI + 'static const char *p_dene_ileti = "";\n', 1)

C_GERCEK_DOUBLE = r"""
/* ===== Gerçek sayı arka ucu: double (petek derle --hızlı-gerçek) =====
   Çok hızlı; yorumlayıcının 28 basamak ondalık hesabından son basamaklarda ayrılabilir (DERLEME.md). */
typedef double p_gercek;
#define P_G_SIFIR 0.0

static inline p_gercek p_g_tamdan(int64_t v) { return (double)v; }
static inline p_gercek p_g_topla(p_gercek a, p_gercek b, int satir, int sutun) { (void)satir; (void)sutun; return a + b; }
static inline p_gercek p_g_cikar(p_gercek a, p_gercek b, int satir, int sutun) { (void)satir; (void)sutun; return a - b; }
static inline p_gercek p_g_carp(p_gercek a, p_gercek b, int satir, int sutun) { (void)satir; (void)sutun; return a * b; }

static inline p_gercek p_g_bol(p_gercek a, p_gercek b, int satir, int sutun) {
    if (b == 0.0) p_egitim_tuzak("Çalışma Zamanı Hatası", "Sıfıra bölme hatası: Bir sayı 0'a bölünemez.", satir, sutun, NULL);
    return a / b;
}

static inline int64_t p_g_tam_bol(p_gercek a, p_gercek b, int satir, int sutun) {
    if (b == 0.0) p_egitim_tuzak("Çalışma Zamanı Hatası", "Sıfıra bölme hatası.", satir, sutun, NULL);
    double t = floor(a / b);
    if (!(t >= -9223372036854775808.0 && t < 9223372036854775808.0)) {
        p_egitim_tuzak("Taşma Hatası", "Tam sayı 64 bit sınırını aştı: //", satir, sutun, "Bu programı yorumlayıcıda çalıştırabilirsin: petek program.bal (orada tam sayılar sınırsızdır)");
    }
    return (int64_t)t;
}

static inline p_gercek p_g_mod(p_gercek a, p_gercek b, int satir, int sutun) {
    if (b == 0.0) p_egitim_tuzak("Çalışma Zamanı Hatası", "Sıfıra göre mod alınamaz.", satir, sutun, NULL);
    return a - floor(a / b) * b;
}

static inline p_gercek p_g_us(p_gercek a, p_gercek b, int satir, int sutun) {
    if (a == 0.0 && b < 0.0) p_egitim_tuzak("Çalışma Zamanı Hatası", "Sıfırın negatif kuvveti alınamaz.", satir, sutun, NULL);
    if (a < 0.0 && floor(b) != b) p_egitim_tuzak("Çalışma Zamanı Hatası", "Karmaşık sayı sonuçları desteklenmiyor.", satir, sutun, NULL);
    double r = pow(a, b);
    if (!isfinite(r)) p_egitim_tuzak("Çalışma Zamanı Hatası", "Sayı sınırı aşıldı (sonuç sonsuz veya tanımsız).", satir, sutun, NULL);
    return r;
}
static inline p_gercek p_g_eksi(p_gercek a, int satir, int sutun) { (void)satir; (void)sutun; return -a; }
static inline int p_g_karsilastir(p_gercek a, p_gercek b) { return a < b ? -1 : (a > b ? 1 : 0); }
static inline bool p_g_esit(p_gercek a, p_gercek b) { return a == b; }
static inline bool p_g_dogru(p_gercek a) { return a != 0.0; }
static inline p_gercek p_g_mutlak(p_gercek a, int satir, int sutun) { (void)satir; (void)sutun; return fabs(a); }

static inline p_gercek p_g_karekok(p_gercek v, int satir, int sutun) {
    if (v < 0.0) p_egitim_tuzak("Çalışma Zamanı Hatası", "Negatif sayıların karekökü alınamaz.", satir, sutun, NULL);
    return sqrt(v);
}

static inline bool p_g_cift_mi(p_gercek v) { return isfinite(v) && v == floor(v) && fmod(v, 2.0) == 0.0; }
static inline bool p_g_tek_mi(p_gercek v) { return isfinite(v) && v == floor(v) && fmod(v, 2.0) != 0.0; }

static inline int64_t p_g_tam_yap(p_gercek v, const char *mesaj, int satir, int sutun) {
    if (!(v >= -9223372036854775808.0 && v < 9223372036854775808.0) || v != floor(v)) {
        p_egitim_tuzak("Çalışma Zamanı Hatası", mesaj, satir, sutun, NULL);
    }
    return (int64_t)v;
}

/* Aşama 3.1a: yuvarla / taban / tavan / tam_mı (double: belgelenmiş küçük farklar olabilir) */
static inline p_gercek p_g_yuvarla(p_gercek a, int64_t basamak, int satir, int sutun) {
    (void)satir; (void)sutun;
    if (!isfinite(a)) return a;
    if (basamak > 308) return a;
    if (basamak < -308) return 0.0;
    double o = pow(10.0, (double)basamak);
    double s = fabs(a) * o;
    if (!isfinite(s)) return a;
    double r = floor(s + 0.5) / o;
    return a < 0 ? -r : r;
}
/* biçimle(sayı, basamak): yuvarla ile aynı yuvarlama, tam 'basamak' ondalık; eksi sıfır işaretsiz (double kipi) */
static const char* p_g_sabit_metin(p_gercek a, int64_t basamak, int satir, int sutun) {
    p_gercek y = p_g_yuvarla(a, basamak, satir, sutun);
    char buf[512];
    snprintf(buf, sizeof(buf), "%.*f", (int)basamak, y);
    const char *bas = buf;
    if (buf[0] == '-') {
        bool sifir = true;
        for (const char *p = buf + 1; *p; p++) if (*p != '0' && *p != '.') { sifir = false; break; }
        if (sifir) bas = buf + 1;
    }
    size_t n = strlen(bas) + 1;
    char *r = (char*)p_egitim_arena_alloc_atomik(n);
    memcpy(r, bas, n);
    return r;
}
static inline int64_t p_g_tama_sinirli(double t, int satir, int sutun) {
    if (!(t >= -9223372036854775808.0 && t < 9223372036854775808.0)) {
        p_egitim_tuzak("Taşma Hatası", "Tam sayı 64 bit sınırını aştı.", satir, sutun, "Bu programı yorumlayıcıda çalıştırabilirsin: petek program.bal (orada tam sayılar sınırsızdır)");
    }
    return (int64_t)t;
}
static inline int64_t p_g_taban(p_gercek a, int satir, int sutun) { return p_g_tama_sinirli(floor(a), satir, sutun); }
static inline int64_t p_g_tavan(p_gercek a, int satir, int sutun) { return p_g_tama_sinirli(ceil(a), satir, sutun); }
static inline bool p_g_tam_mi(p_gercek a) { return isfinite(a) && a == floor(a); }

static inline p_gercek p_g_en_buyuk(p_gercek a, p_gercek b) { return a > b ? a : b; }
static inline p_gercek p_g_en_kucuk(p_gercek a, p_gercek b) { return a < b ? a : b; }

static inline double p_g_double(p_gercek a) { return a; }

static inline p_gercek p_g_trig(p_gercek derece, int op, int satir, int sutun) {
    double rad = derece * (3.14159265358979323846 / 180.0);
    double r = (op == 0) ? sin(rad) : ((op == 1) ? cos(rad) : tan(rad));
    if (!isfinite(r)) p_egitim_tuzak("Çalışma Zamanı Hatası", "Sayı sınırı aşıldı (sonuç sonsuz veya tanımsız).", satir, sutun, NULL);
    return r;
}

static inline bool p_g_yakin_mi(p_gercek a, p_gercek b, p_gercek tol, int satir, int sutun) {
    (void)satir; (void)sutun;
    double aa = fabs(a), ab = fabs(b);
    double m = 1.0;
    if (aa > m) m = aa;
    if (ab > m) m = ab;
    return fabs(a - b) <= tol * m;
}

/* calisma.sayi_metinlestir gibi: en çok 15 anlamlı basamak, bilimsel gösterim yok, sondaki sıfırlar atılır.
   Sonuç buf'a sığarsa buf, sığmazsa arenada. */
static const char* p_g_metinlestir(p_gercek val, char *buf, size_t cap) {
    if (isnan(val)) return "nan";
    if (isinf(val)) return val < 0 ? "-sonsuz" : "sonsuz";
    if (val == 0.0) return "0";
    char tmp[64];
    snprintf(tmp, sizeof(tmp), "%.14e", val);   /* d.dddddddddddddde±XX: 15 anlamlı basamak */
    bool neg = (tmp[0] == '-');
    char *m = neg ? tmp + 1 : tmp;
    char *e_pos = strchr(m, 'e');
    int us = atoi(e_pos + 1);
    char rakam[32];
    int nd = 0;
    for (char *p = m; p < e_pos; p++) if (*p != '.') rakam[nd++] = *p;
    while (nd > 1 && rakam[nd - 1] == '0') nd--;     /* normalize */
    int nokta = 1 + us;                               /* rakam[0..nokta) tam kısım */
    size_t gerek = (size_t)nd + (size_t)(nokta > 0 ? nokta : -nokta) + 4;
    char *out = gerek <= cap ? buf : (char*)p_egitim_arena_alloc_atomik(gerek);
    int o = 0;
    if (neg) out[o++] = '-';
    if (nokta >= nd) {
        for (int i = 0; i < nd; i++) out[o++] = rakam[i];
        for (int i = 0; i < nokta - nd; i++) out[o++] = '0';
    } else if (nokta <= 0) {
        out[o++] = '0';
        out[o++] = '.';
        for (int i = 0; i < -nokta; i++) out[o++] = '0';
        for (int i = 0; i < nd; i++) out[o++] = rakam[i];
    } else {
        for (int i = 0; i < nokta; i++) out[o++] = rakam[i];
        out[o++] = '.';
        for (int i = nokta; i < nd; i++) out[o++] = rakam[i];
    }
    out[o] = '\0';
    return out;
}

/* sayı(metin): tamsa tam değer, değilse double */
/* Yazıyla sayı (yaklaşık: double) */
static bool p_double_yazidan(const char *ham, double *sonuc) {
    p_yazi_sayisi y;
    if (!p_yazidan_sayi(ham, &y)) return false;
    double v;
    if (y.bicim == 0) v = (double)y.tam;
    else if (y.bicim == 2) v = strtod(y.ondalik, NULL);
    else {
        v = (double)y.pay / pow(10.0, (double)y.basamak);
        if (y.bicim == 1) v += (double)y.tam;
    }
    *sonuc = (y.negatif && v != 0.0) ? -v : v;
    return true;
}

static inline p_gercek p_g_yazidan_sayi_coz(const char *ham, int satir, int sutun) {
    p_gercek v;
    if (!p_double_yazidan(ham, &v)) p_yazidan_sayi_gecersiz(ham, satir, sutun);
    return v;
}

static bool p_g_sayi_dene_duz(const char *ham, p_gercek *sonuc, int satir, int sutun);

static bool p_g_sayi_dene(const char *ham, p_gercek *sonuc, int satir, int sutun) {
    if (p_g_sayi_dene_duz(ham, sonuc, satir, sutun)) return true;
    return p_double_yazidan(ham, sonuc);
}

static bool p_g_sayi_dene_duz(const char *ham, p_gercek *sonuc, int satir, int sutun) {
    bool noktali = false;
    char *t = p_sayi_metni_hazirla(ham, &noktali);
    if (!noktali) {
        int64_t v;
        if (!p_tam_metni_coz(t, &v, satir, sutun)) return false;
        *sonuc = (double)v;
        return true;
    }
    /* Decimal yazımı: [+-](rakam+.rakam* | .rakam+)([eE][+-]rakam+)? */
    size_t i = 0, tamb = 0, kesb = 0;
    if (t[i] == '+' || t[i] == '-') i++;
    while (t[i] >= '0' && t[i] <= '9') { i++; tamb++; }
    if (t[i] != '.') return false;
    i++;
    while (t[i] >= '0' && t[i] <= '9') { i++; kesb++; }
    if (tamb + kesb == 0) return false;
    if (t[i] == 'e' || t[i] == 'E') {
        i++;
        if (t[i] == '+' || t[i] == '-') i++;
        if (!(t[i] >= '0' && t[i] <= '9')) return false;
        while (t[i] >= '0' && t[i] <= '9') i++;
    }
    if (t[i] != '\0') return false;
    *sonuc = strtod(t, NULL);
    return true;
}

static p_gercek p_g_sayi_coz(const char *ham, int satir, int sutun) {
    p_gercek v;
    if (!p_g_sayi_dene(ham, &v, satir, sutun)) p_sayi_metni_gecersiz(ham, satir, sutun);
    return v;
}
"""

C_GERCEK_ONDALIK = r"""
/* ===== Gerçek sayı arka ucu: ondalık (varsayılan) =====
   Yorumlayıcının sayısı Python int ya da Decimal'dir. p_sayi bunu etiketle taşır:
     tur 0: int64'e sığan tam (Python int)
     tur 1: ondalık (Python Decimal), katsayı + üs
     tur 2: int64'e sığmayan tam (Python int), en çok 38 basamak, üs 0
   Ondalık işlemler libmpdec ile Python decimal'in varsayılan bağlamında yapılır (prec 28, ROUND_HALF_EVEN,
   Emax 999999); Python'ın decimal modülü de aynı kütüphaneyi kullanır. Tam sayı işlemleri kesindir.
   Her işlem calisma.islem'deki dalı izler (ör. '/' sonucu tamsa tam olur). */
#include <mpdecimal.h>

typedef struct {
    int64_t t;          /* tur 0: değer */
    uint64_t k[2];      /* tur 1/2: katsayı, 10^19 tabanında (k[0] düşük basamak) */
    int32_t us;         /* tur 1: 10'un üssü (tur 2'de 0) */
    uint8_t tur;
    uint8_t isaret;     /* tur 1/2: 1 ise negatif */
} p_sayi;
typedef p_sayi p_gercek;
#define P_G_SIFIR ((p_sayi){0})

static mpd_context_t p_mpd_bag;   /* decimal.DefaultContext */
static mpd_context_t p_mpd_yazi;  /* sayi_metinlestir: Context(prec=15, rounding=ROUND_HALF_UP) */
static mpd_context_t p_mpd_tam;   /* kesin işlemler (Python int, kesin dönüşüm) */
static bool p_mpd_hazir = false;

static void p_mpd_hazirla(void) {
    if (p_mpd_hazir) return;
    mpd_maxcontext(&p_mpd_tam);
    p_mpd_tam.traps = 0;
    p_mpd_bag = p_mpd_tam;
    p_mpd_bag.prec = 28;
    p_mpd_bag.emax = 999999;
    p_mpd_bag.emin = -999999;
    p_mpd_bag.round = MPD_ROUND_HALF_EVEN;
    p_mpd_bag.clamp = 0;
    p_mpd_bag.allcr = 1;
    p_mpd_yazi = p_mpd_bag;
    p_mpd_yazi.prec = 15;
    p_mpd_yazi.round = MPD_ROUND_HALF_UP;
    p_mpd_hazir = true;
}

#define P_MPD(ad) mpd_uint_t ad##_v[8]; mpd_t ad = {MPD_STATIC | MPD_STATIC_DATA, 0, 0, 0, 8, ad##_v}
#define P_MPD_HATA_MASKESI (MPD_IEEE_Invalid_operation | MPD_Division_by_zero | MPD_Overflow)
#define P_BUYUK_IPUCU "Bu programı yorumlayıcıda çalıştırabilirsin: petek program.bal (orada tam sayılar sınırsızdır)"

static inline p_sayi p_g_tamdan(int64_t v) { p_sayi s = {0}; s.t = v; return s; }
static inline bool p_tamsi(p_sayi a) { return a.tur != 1; }

static void p_sayi_mpd(const p_sayi *s, mpd_t *m) {
    if (s->tur == 0) {
        uint32_t st = 0;
        mpd_qset_i64_exact(m, s->t, &st);
        return;
    }
    m->data[0] = s->k[0];
    m->data[1] = s->k[1];
    m->len = s->k[1] ? 2 : 1;
    m->exp = s->us;
    m->flags = (uint8_t)((m->flags & MPD_DATAFLAGS) | MPD_STATIC | (s->isaret ? MPD_NEG : 0));
    mpd_setdigits(m);
}

static void p_mpd_birak(mpd_t *m) {
    if (!(m->flags & MPD_STATIC_DATA)) {
        mpd_free(m->data);
        m->data = NULL;
        m->flags |= MPD_STATIC_DATA;
    }
}

static P_NORETURN void p_mpd_hata(uint32_t st, const char *ileti, int satir, int sutun) {
    if (ileti) p_egitim_tuzak("Çalışma Zamanı Hatası", ileti, satir, sutun, NULL);
    if (st & MPD_Division_by_zero) p_egitim_tuzak("Çalışma Zamanı Hatası", "Sıfıra bölme hatası.", satir, sutun, NULL);
    if (st & MPD_Overflow) p_egitim_tuzak("Çalışma Zamanı Hatası", "Sayı sınırı aşıldı (sonuç sonsuz veya tanımsız).", satir, sutun, NULL);
    p_egitim_tuzak("Çalışma Zamanı Hatası", "Derlenmiş programda geçersiz ondalık işlem.", satir, sutun, NULL);
}

/* Ondalık sonuç (tur 1) */
static p_sayi p_sayi_mpdden(mpd_t *m, int satir, int sutun) {
    if (mpd_isspecial(m) || m->len > 2) {
        p_mpd_birak(m);
        p_egitim_tuzak("Çalışma Zamanı Hatası", "Ondalık sayı derlenmiş programın sınırını aştı (en çok 38 basamak).", satir, sutun, "Bu programı yorumlayıcıda çalıştırabilirsin: petek program.bal");
    }
    p_sayi s = {0};
    s.tur = 1;
    s.k[0] = m->data[0];
    s.k[1] = m->len > 1 ? m->data[1] : 0;
    s.us = (int32_t)m->exp;
    s.isaret = mpd_isnegative(m) ? 1 : 0;
    p_mpd_birak(m);
    return s;
}

/* Kesin tam değer (Python int): int64'e sığarsa tur 0, sığmazsa tur 2 (üs 0'a getirilir) */
static p_sayi p_sayi_tam_mpdden(mpd_t *m, int satir, int sutun) {
    uint32_t st = 0;
    int64_t v = mpd_qget_i64(m, &st);
    if (!(st & MPD_Invalid_operation)) {
        p_mpd_birak(m);
        return p_g_tamdan(v);
    }
    P_MPD(r);
    st = 0;
    mpd_qrescale(&r, m, 0, &p_mpd_tam, &st);
    p_mpd_birak(m);
    if ((st & P_MPD_HATA_MASKESI) || r.len > 2) {
        p_mpd_birak(&r);
        p_egitim_tuzak("Taşma Hatası", "Tam sayı derlenmiş programın sınırını aştı (en çok 38 basamak).", satir, sutun, P_BUYUK_IPUCU);
    }
    p_sayi s = {0};
    s.tur = 2;
    s.k[0] = r.data[0];
    s.k[1] = r.len > 1 ? r.data[1] : 0;
    s.isaret = mpd_isnegative(&r) ? 1 : 0;
    p_mpd_birak(&r);
    return s;
}

/* calisma: "if sonuc == int(sonuc): return int(sonuc)" */
static p_sayi p_sayi_tamsa_tam(mpd_t *m, int satir, int sutun) {
    if (!mpd_isspecial(m) && mpd_isinteger(m)) return p_sayi_tam_mpdden(m, satir, sutun);
    return p_sayi_mpdden(m, satir, sutun);
}

typedef void (*p_mpd_islemi)(mpd_t*, const mpd_t*, const mpd_t*, const mpd_context_t*, uint32_t*);
typedef void (*p_mpd_tekli_islem)(mpd_t*, const mpd_t*, const mpd_context_t*, uint32_t*);

/* Decimal(a) <işlem> Decimal(b), 28 basamak */
static p_sayi p_sayi_ondalik_islem(p_mpd_islemi f, p_sayi a, p_sayi b, int satir, int sutun, bool tamsa_tam) {
    p_mpd_hazirla();
    P_MPD(x); P_MPD(y); P_MPD(r);
    uint32_t st = 0;
    p_sayi_mpd(&a, &x);
    p_sayi_mpd(&b, &y);
    f(&r, &x, &y, &p_mpd_bag, &st);
    if (st & P_MPD_HATA_MASKESI) { p_mpd_birak(&r); p_mpd_hata(st, NULL, satir, sutun); }
    return tamsa_tam ? p_sayi_tamsa_tam(&r, satir, sutun) : p_sayi_mpdden(&r, satir, sutun);
}

/* int <işlem> int, kesin (Python int) */
static p_sayi p_sayi_tam_islem(p_mpd_islemi f, p_sayi a, p_sayi b, int satir, int sutun) {
    p_mpd_hazirla();
    P_MPD(x); P_MPD(y); P_MPD(r);
    uint32_t st = 0;
    p_sayi_mpd(&a, &x);
    p_sayi_mpd(&b, &y);
    f(&r, &x, &y, &p_mpd_tam, &st);
    if (st & P_MPD_HATA_MASKESI) { p_mpd_birak(&r); p_mpd_hata(st, NULL, satir, sutun); }
    return p_sayi_tam_mpdden(&r, satir, sutun);
}

static p_sayi p_sayi_tam_tekli(p_mpd_tekli_islem f, p_sayi a, int satir, int sutun) {
    p_mpd_hazirla();
    P_MPD(x); P_MPD(r);
    uint32_t st = 0;
    p_sayi_mpd(&a, &x);
    f(&r, &x, &p_mpd_tam, &st);
    if (st & P_MPD_HATA_MASKESI) { p_mpd_birak(&r); p_mpd_hata(st, NULL, satir, sutun); }
    return p_sayi_tam_mpdden(&r, satir, sutun);
}

static p_sayi p_sayi_ondalik_tekli(p_mpd_tekli_islem f, p_sayi a, int satir, int sutun) {
    p_mpd_hazirla();
    P_MPD(x); P_MPD(r);
    uint32_t st = 0;
    p_sayi_mpd(&a, &x);
    f(&r, &x, &p_mpd_bag, &st);
    if (st & P_MPD_HATA_MASKESI) { p_mpd_birak(&r); p_mpd_hata(st, NULL, satir, sutun); }
    return p_sayi_mpdden(&r, satir, sutun);
}

static inline bool p_sayi_sifir_mi(p_sayi a) { return a.tur == 0 ? a.t == 0 : (a.k[0] == 0 && a.k[1] == 0); }

static p_sayi p_g_topla(p_sayi a, p_sayi b, int satir, int sutun) {
    if (a.tur == 0 && b.tur == 0) {
        int64_t r;
        if (!__builtin_add_overflow(a.t, b.t, &r)) return p_g_tamdan(r);
    }
    if (p_tamsi(a) && p_tamsi(b)) return p_sayi_tam_islem(mpd_qadd, a, b, satir, sutun);
    return p_sayi_ondalik_islem(mpd_qadd, a, b, satir, sutun, false);
}

static p_sayi p_g_cikar(p_sayi a, p_sayi b, int satir, int sutun) {
    if (a.tur == 0 && b.tur == 0) {
        int64_t r;
        if (!__builtin_sub_overflow(a.t, b.t, &r)) return p_g_tamdan(r);
    }
    if (p_tamsi(a) && p_tamsi(b)) return p_sayi_tam_islem(mpd_qsub, a, b, satir, sutun);
    return p_sayi_ondalik_islem(mpd_qsub, a, b, satir, sutun, false);
}

static p_sayi p_g_carp(p_sayi a, p_sayi b, int satir, int sutun) {
    if (a.tur == 0 && b.tur == 0) {
        int64_t r;
        if (!__builtin_mul_overflow(a.t, b.t, &r)) return p_g_tamdan(r);
    }
    if (p_tamsi(a) && p_tamsi(b)) return p_sayi_tam_islem(mpd_qmul, a, b, satir, sutun);
    return p_sayi_ondalik_islem(mpd_qmul, a, b, satir, sutun, false);
}

static p_sayi p_g_bol(p_sayi a, p_sayi b, int satir, int sutun) {
    if (p_sayi_sifir_mi(b)) p_egitim_tuzak("Çalışma Zamanı Hatası", "Sıfıra bölme hatası: Bir sayı 0'a bölünemez.", satir, sutun, NULL);
    if (p_tamsi(a) && p_tamsi(b)) {
        /* int / int: tam bölünüyorsa int, değilse Decimal(a) / Decimal(b) (tamsa_tam yok) */
        if (a.tur == 0 && b.tur == 0 && b.t != -1) {
            if (a.t % b.t == 0) return p_g_tamdan(a.t / b.t);
            return p_sayi_ondalik_islem(mpd_qdiv, a, b, satir, sutun, false);
        }
        p_mpd_hazirla();
        P_MPD(x); P_MPD(y); P_MPD(k);
        uint32_t st = 0;
        p_sayi_mpd(&a, &x);
        p_sayi_mpd(&b, &y);
        mpd_qrem(&k, &x, &y, &p_mpd_tam, &st);
        bool tam_bolunur = mpd_iszero(&k);
        p_mpd_birak(&k);
        if (tam_bolunur) return p_sayi_tam_islem(mpd_qdivint, a, b, satir, sutun);
        return p_sayi_ondalik_islem(mpd_qdiv, a, b, satir, sutun, false);
    }
    return p_sayi_ondalik_islem(mpd_qdiv, a, b, satir, sutun, true);
}

/* Python int floor bölmesi ve kalanı (kesin): q = a // b, r = a % b */
static void p_sayi_tam_divmod(p_sayi a, p_sayi b, mpd_t *q, mpd_t *r, int satir, int sutun) {
    p_mpd_hazirla();
    P_MPD(x); P_MPD(y);
    uint32_t st = 0;
    p_sayi_mpd(&a, &x);
    p_sayi_mpd(&b, &y);
    mpd_qdivmod(q, r, &x, &y, &p_mpd_tam, &st);    /* kesik bölüm, bölünenin işaretli kalanı */
    if (st & P_MPD_HATA_MASKESI) { p_mpd_birak(q); p_mpd_birak(r); p_mpd_hata(st, NULL, satir, sutun); }
    if (!mpd_iszero(r) && (mpd_isnegative(r) != mpd_isnegative(&y))) {
        P_MPD(bir); P_MPD(q2); P_MPD(r2);
        mpd_qset_i64_exact(&bir, 1, &st);
        mpd_qsub(&q2, q, &bir, &p_mpd_tam, &st);
        mpd_qadd(&r2, r, &y, &p_mpd_tam, &st);
        mpd_qcopy(q, &q2, &st);
        mpd_qcopy(r, &r2, &st);
        p_mpd_birak(&q2); p_mpd_birak(&r2);
    }
}

/* floor(Decimal(a) / Decimal(b)) tam değer olarak (math.floor) */
static void p_sayi_taban_bolum(p_sayi a, p_sayi b, mpd_t *f, int satir, int sutun) {
    p_mpd_hazirla();
    P_MPD(x); P_MPD(y); P_MPD(q);
    uint32_t st = 0;
    p_sayi_mpd(&a, &x);
    p_sayi_mpd(&b, &y);
    mpd_qdiv(&q, &x, &y, &p_mpd_bag, &st);
    if (st & P_MPD_HATA_MASKESI) { p_mpd_birak(&q); p_mpd_hata(st, NULL, satir, sutun); }
    mpd_qfloor(f, &q, &p_mpd_tam, &st);
    p_mpd_birak(&q);
    if (st & P_MPD_HATA_MASKESI) { p_mpd_birak(f); p_mpd_hata(st, NULL, satir, sutun); }
}

static int64_t p_g_tam_bol(p_sayi a, p_sayi b, int satir, int sutun) {
    if (p_sayi_sifir_mi(b)) p_egitim_tuzak("Çalışma Zamanı Hatası", "Sıfıra bölme hatası.", satir, sutun, NULL);
    if (a.tur == 0 && b.tur == 0) return p_egitim_tam_bol_tam(a.t, b.t, satir, sutun);
    P_MPD(f);
    if (p_tamsi(a) && p_tamsi(b)) {
        P_MPD(r);
        p_sayi_tam_divmod(a, b, &f, &r, satir, sutun);
        p_mpd_birak(&r);
    } else {
        p_sayi_taban_bolum(a, b, &f, satir, sutun);
    }
    uint32_t st = 0;
    int64_t v = mpd_qget_i64(&f, &st);
    p_mpd_birak(&f);
    if (st & MPD_Invalid_operation) p_egitim_tuzak("Taşma Hatası", "Tam sayı 64 bit sınırını aştı: //", satir, sutun, P_BUYUK_IPUCU);
    return v;
}

static p_sayi p_g_mod(p_sayi a, p_sayi b, int satir, int sutun) {
    if (p_sayi_sifir_mi(b)) p_egitim_tuzak("Çalışma Zamanı Hatası", "Sıfıra göre mod alınamaz.", satir, sutun, NULL);
    if (a.tur == 0 && b.tur == 0) return p_g_tamdan(p_egitim_mod_tam(a.t, b.t, satir, sutun));
    if (p_tamsi(a) && p_tamsi(b)) {
        P_MPD(q); P_MPD(r);
        p_sayi_tam_divmod(a, b, &q, &r, satir, sutun);
        p_mpd_birak(&q);
        return p_sayi_tam_mpdden(&r, satir, sutun);
    }
    /* bolum = floor(a / b); kalan = a - (bolum * b); tamsa tam */
    P_MPD(f); P_MPD(x); P_MPD(y); P_MPD(c); P_MPD(r);
    p_sayi_taban_bolum(a, b, &f, satir, sutun);
    uint32_t st = 0;
    p_sayi_mpd(&a, &x);
    p_sayi_mpd(&b, &y);
    mpd_qmul(&c, &f, &y, &p_mpd_bag, &st);
    p_mpd_birak(&f);
    mpd_qsub(&r, &x, &c, &p_mpd_bag, &st);
    p_mpd_birak(&c);
    if (st & P_MPD_HATA_MASKESI) { p_mpd_birak(&r); p_mpd_hata(st, NULL, satir, sutun); }
    return p_sayi_tamsa_tam(&r, satir, sutun);
}

static p_sayi p_g_us(p_sayi a, p_sayi b, int satir, int sutun) {
    if (p_tamsi(a) && p_tamsi(b) && !(b.tur == 0 ? b.t < 0 : b.isaret)) {
        /* int ** int (üs >= 0): kesin */
        bool kucuk_taban = (a.tur == 0 && (a.t == 0 || a.t == 1 || a.t == -1));
        if (b.tur == 2 || (b.t > 130 && !kucuk_taban)) {
            p_egitim_tuzak("Taşma Hatası", "Tam sayı derlenmiş programın sınırını aştı (en çok 38 basamak).", satir, sutun, P_BUYUK_IPUCU);
        }
        if (a.tur == 0) {
            int64_t r = 1, taban = a.t, e = b.t;
            bool tasti = false;
            while (e > 0 && !tasti) {
                if ((e & 1) && __builtin_mul_overflow(r, taban, &r)) tasti = true;
                e >>= 1;
                if (e > 0 && __builtin_mul_overflow(taban, taban, &taban)) tasti = true;
            }
            if (!tasti) return p_g_tamdan(r);
        }
        return p_sayi_tam_islem(mpd_qpow, a, b, satir, sutun);
    }
    if (p_sayi_sifir_mi(a) && (b.tur == 0 ? b.t < 0 : (b.isaret && !p_sayi_sifir_mi(b)))) {
        p_egitim_tuzak("Çalışma Zamanı Hatası", "Sıfırın negatif kuvveti alınamaz.", satir, sutun, NULL);
    }
    p_mpd_hazirla();
    P_MPD(x); P_MPD(y); P_MPD(r);
    uint32_t st = 0;
    p_sayi_mpd(&a, &x);
    p_sayi_mpd(&b, &y);
    mpd_qpow(&r, &x, &y, &p_mpd_bag, &st);
    if (st & MPD_Division_by_zero) { p_mpd_birak(&r); p_egitim_tuzak("Çalışma Zamanı Hatası", "Sıfırın negatif kuvveti alınamaz.", satir, sutun, NULL); }
    if (st & MPD_Overflow) { p_mpd_birak(&r); p_mpd_hata(st, NULL, satir, sutun); }
    if (st & MPD_IEEE_Invalid_operation) { p_mpd_birak(&r); p_mpd_hata(st, "Karmaşık sayı sonuçları desteklenmiyor.", satir, sutun); }
    return p_sayi_tamsa_tam(&r, satir, sutun);
}

static p_sayi p_g_eksi(p_sayi a, int satir, int sutun) {
    if (a.tur == 0 && a.t != INT64_MIN) return p_g_tamdan(-a.t);
    if (p_tamsi(a)) return p_sayi_tam_tekli(mpd_qminus, a, satir, sutun);
    return p_sayi_ondalik_tekli(mpd_qminus, a, satir, sutun);
}

static p_sayi p_g_mutlak(p_sayi a, int satir, int sutun) {
    if (a.tur == 0 && a.t != INT64_MIN) return p_g_tamdan(a.t < 0 ? -a.t : a.t);
    if (p_tamsi(a)) return p_sayi_tam_tekli(mpd_qabs, a, satir, sutun);
    return p_sayi_ondalik_tekli(mpd_qabs, a, satir, sutun);
}

static int p_g_karsilastir(p_sayi a, p_sayi b) {
    if (a.tur == 0 && b.tur == 0) return a.t < b.t ? -1 : (a.t > b.t ? 1 : 0);
    p_mpd_hazirla();
    P_MPD(x); P_MPD(y);
    uint32_t st = 0;
    p_sayi_mpd(&a, &x);
    p_sayi_mpd(&b, &y);
    return mpd_qcmp(&x, &y, &st);
}

static inline bool p_g_esit(p_sayi a, p_sayi b) { return p_g_karsilastir(a, b) == 0; }
static inline bool p_g_dogru(p_sayi a) { return !p_sayi_sifir_mi(a); }

static p_sayi p_g_karekok(p_sayi a, int satir, int sutun) {
    if (p_g_karsilastir(a, p_g_tamdan(0)) < 0) p_egitim_tuzak("Çalışma Zamanı Hatası", "Negatif sayıların karekökü alınamaz.", satir, sutun, NULL);
    p_mpd_hazirla();
    P_MPD(x); P_MPD(r);
    uint32_t st = 0;
    p_sayi_mpd(&a, &x);
    mpd_qsqrt(&r, &x, &p_mpd_bag, &st);
    if (st & P_MPD_HATA_MASKESI) { p_mpd_birak(&r); p_mpd_hata(st, NULL, satir, sutun); }
    return p_sayi_tamsa_tam(&r, satir, sutun);
}

/* tamsayiya_donustur: tam değerli değilse yok; int64'e sığmayan tamda *buyuk */
static bool p_sayi_tam_degeri(p_sayi a, int64_t *v, bool *buyuk) {
    *buyuk = false;
    if (a.tur == 0) { *v = a.t; return true; }
    if (a.tur == 2) { *buyuk = true; *v = 0; return true; }
    P_MPD(x);
    p_sayi_mpd(&a, &x);
    if (!mpd_isinteger(&x)) return false;
    uint32_t st = 0;
    *v = mpd_qget_i64(&x, &st);
    if (st & MPD_Invalid_operation) *buyuk = true;
    return true;
}

static int64_t p_g_tam_yap(p_sayi a, const char *mesaj, int satir, int sutun) {
    int64_t v;
    bool buyuk;
    if (!p_sayi_tam_degeri(a, &v, &buyuk)) p_egitim_tuzak("Çalışma Zamanı Hatası", mesaj, satir, sutun, NULL);
    if (buyuk) p_egitim_tuzak("Taşma Hatası", "Tam sayı 64 bit sınırını aştı.", satir, sutun, P_BUYUK_IPUCU);
    return v;
}

/* Aşama 3.1a: yuvarla(sayı, basamak): Decimal(sayı).quantize(Decimal("1e{-basamak}"), ROUND_HALF_UP);
   28 basamağa sığmazsa yorumlayıcıdaki gibi "'yuvarla' sonucu gerçek sayı duyarlığına (28 basamak) sığmıyor." */
static p_sayi p_g_yuvarla(p_sayi a, int64_t basamak, int satir, int sutun) {
    p_mpd_hazirla();
    P_MPD(x); P_MPD(q); P_MPD(r);
    uint32_t st = 0;
    p_sayi_mpd(&a, &x);
    char hedef[32];
    snprintf(hedef, sizeof(hedef), "1e%lld", (long long)-basamak);
    mpd_qset_string(&q, hedef, &p_mpd_bag, &st);
    mpd_context_t bag = p_mpd_bag;
    bag.round = MPD_ROUND_HALF_UP;
    st = 0;
    mpd_qquantize(&r, &x, &q, &bag, &st);
    p_mpd_birak(&x);
    p_mpd_birak(&q);
    if (st & P_MPD_HATA_MASKESI) {
        p_mpd_birak(&r);
        p_egitim_tuzak("Çalışma Zamanı Hatası", "'yuvarla' sonucu gerçek sayı duyarlığına (28 basamak) sığmıyor.", satir, sutun, NULL);
    }
    return p_sayi_mpdden(&r, satir, sutun);
}

/* biçimle(sayı, basamak): format(Decimal(sayı).quantize(Decimal("1e{-basamak}"), ROUND_HALF_UP), "f");
   eksi sıfır işaretsiz; 28 basamağa sığmazsa yorumlayıcıdaki ileti */
static const char* p_g_sabit_metin(p_sayi a, int64_t basamak, int satir, int sutun) {
    p_mpd_hazirla();
    P_MPD(x); P_MPD(q); P_MPD(r);
    uint32_t st = 0;
    p_sayi_mpd(&a, &x);
    char hedef[32];
    snprintf(hedef, sizeof(hedef), "1e%lld", (long long)-basamak);
    mpd_qset_string(&q, hedef, &p_mpd_bag, &st);
    mpd_context_t bag = p_mpd_bag;
    bag.round = MPD_ROUND_HALF_UP;
    st = 0;
    mpd_qquantize(&r, &x, &q, &bag, &st);
    p_mpd_birak(&x);
    p_mpd_birak(&q);
    if (st & P_MPD_HATA_MASKESI) {
        p_mpd_birak(&r);
        p_egitim_tuzak("Çalışma Zamanı Hatası", "'biçimle' sonucu gerçek sayı duyarlığına (28 basamak) sığmıyor.", satir, sutun, NULL);
    }
    st = 0;
    char *s = mpd_qformat(&r, "f", &p_mpd_bag, &st);
    bool sifir = mpd_iszero(&r);
    p_mpd_birak(&r);
    if (!s) p_egitim_tuzak("Çalışma Zamanı Hatası", "Bellek yetersiz: program kullanılabilir belleği tüketti.", satir, sutun, NULL);
    const char *bas = (sifir && s[0] == '-') ? s + 1 : s;
    size_t n = strlen(bas) + 1;
    char *sonuc = (char*)p_egitim_arena_alloc_atomik(n);
    memcpy(sonuc, bas, n);
    mpd_free(s);
    return sonuc;
}

/* taban / tavan: int(math.floor(x)) / int(math.ceil(x)) */
static int64_t p_g_taban_tavan(p_sayi a, bool tavan, int satir, int sutun) {
    if (a.tur == 0) return a.t;
    if (a.tur != 2) {
        p_mpd_hazirla();
        P_MPD(x); P_MPD(r);
        uint32_t st = 0;
        p_sayi_mpd(&a, &x);
        if (tavan) mpd_qceil(&r, &x, &p_mpd_bag, &st);
        else mpd_qfloor(&r, &x, &p_mpd_bag, &st);
        p_mpd_birak(&x);
        uint32_t st2 = 0;
        int64_t v = mpd_qget_i64(&r, &st2);
        p_mpd_birak(&r);
        if (!(st & P_MPD_HATA_MASKESI) && !(st2 & MPD_Invalid_operation)) return v;
    }
    p_egitim_tuzak("Taşma Hatası", "Tam sayı 64 bit sınırını aştı.", satir, sutun, P_BUYUK_IPUCU);
    return 0;
}
static inline int64_t p_g_taban(p_sayi a, int satir, int sutun) { return p_g_taban_tavan(a, false, satir, sutun); }
static inline int64_t p_g_tavan(p_sayi a, int satir, int sutun) { return p_g_taban_tavan(a, true, satir, sutun); }
static inline bool p_g_tam_mi(p_sayi a) { int64_t v; bool b; return p_sayi_tam_degeri(a, &v, &b); }

/* çift_mi/tek_mi: tam değerli değilse yanlış; tam değerliyse birler basamağının paritesi */
static int p_sayi_parite(p_sayi a) {   /* -1: tam değerli değil, 0: çift, 1: tek */
    if (a.tur == 0) return (int)(a.t % 2 != 0);
    P_MPD(x);
    p_sayi_mpd(&a, &x);
    if (!mpd_isinteger(&x)) return -1;
    if (mpd_iszero(&x) || x.exp > 0) return 0;
    uint64_t k0 = a.k[0], k1 = a.k[1];
    for (mpd_ssize_t i = 0; i < -x.exp; i++) {   /* sondaki -us basamak sıfır: birler basamağına kaydır */
        uint64_t kalan = k1 % 10u;
        k1 /= 10u;
        k0 = k0 / 10u + kalan * 1000000000000000000ull;
    }
    return (int)(k0 % 2u);
}

static inline bool p_g_cift_mi(p_sayi a) { return p_sayi_parite(a) == 0; }
static inline bool p_g_tek_mi(p_sayi a) { return p_sayi_parite(a) == 1; }

static inline p_sayi p_g_en_buyuk(p_sayi a, p_sayi b) { return p_g_karsilastir(a, b) > 0 ? a : b; }
static inline p_sayi p_g_en_kucuk(p_sayi a, p_sayi b) { return p_g_karsilastir(a, b) < 0 ? a : b; }

static double p_g_double(p_sayi a) {
    if (a.tur == 0) return (double)a.t;
    p_mpd_hazirla();
    P_MPD(x);
    p_sayi_mpd(&a, &x);
    char *s = mpd_to_sci(&x, 1);
    double d = strtod(s, NULL);
    mpd_free(s);
    p_mpd_birak(&x);
    return d;
}

static p_sayi p_g_doubledan(double v, int satir, int sutun) {
    if (!isfinite(v)) p_egitim_tuzak("Çalışma Zamanı Hatası", "Sayı sınırı aşıldı (sonuç sonsuz veya tanımsız).", satir, sutun, NULL);
    char buf[64];
    if (v == 0.0) {
        snprintf(buf, sizeof(buf), "%s", signbit(v) ? "-0.0" : "0.0");
    } else {
        bool tamam = false;
        for (int prec = 1; prec <= 17; prec++) {
            snprintf(buf, sizeof(buf), "%.*g", prec, v);
            char *end = NULL;
            if (strtod(buf, &end) == v) { tamam = true; break; }
        }
        if (!tamam) snprintf(buf, sizeof(buf), "%.17g", v);
    }
    p_mpd_hazirla();
    P_MPD(x);
    uint32_t st = 0;
    mpd_qset_string_exact(&x, buf, &st);
    if ((st & P_MPD_HATA_MASKESI) || mpd_isspecial(&x)) {
        p_mpd_birak(&x);
        p_mpd_hata(st, NULL, satir, sutun);
    }
    return p_sayi_mpdden(&x, satir, sutun);
}

static p_sayi p_g_trig(p_sayi derece, int op, int satir, int sutun) {
    double d = p_g_double(derece);
    double rad = d * (3.14159265358979323846 / 180.0);
    double r = (op == 0) ? sin(rad) : ((op == 1) ? cos(rad) : tan(rad));
    return p_g_doubledan(r, satir, sutun);
}

static bool p_g_yakin_mi(p_sayi a, p_sayi b, p_sayi tol, int satir, int sutun) {
    p_mpd_hazirla();
    P_MPD(da); P_MPD(db); P_MPD(dt); P_MPD(dif); P_MPD(fark); P_MPD(aa); P_MPD(ab); P_MPD(bir); P_MPD(esik);
    uint32_t st = 0;
    p_sayi_mpd(&a, &da);
    p_sayi_mpd(&b, &db);
    p_sayi_mpd(&tol, &dt);
    mpd_qsub(&dif, &da, &db, &p_mpd_bag, &st);
    if (!(st & P_MPD_HATA_MASKESI)) mpd_qabs(&fark, &dif, &p_mpd_bag, &st);
    if (!(st & P_MPD_HATA_MASKESI)) mpd_qabs(&aa, &da, &p_mpd_bag, &st);
    if (!(st & P_MPD_HATA_MASKESI)) mpd_qabs(&ab, &db, &p_mpd_bag, &st);
    mpd_qset_i64_exact(&bir, 1, &st);
    const mpd_t *m = &bir;
    if (!(st & P_MPD_HATA_MASKESI)) {
        if (mpd_qcmp(&aa, m, &st) > 0) m = &aa;
        if (mpd_qcmp(&ab, m, &st) > 0) m = &ab;
        mpd_qmul(&esik, &dt, m, &p_mpd_bag, &st);
    }
    bool sonuc = false;
    if (!(st & P_MPD_HATA_MASKESI)) {
        sonuc = (mpd_qcmp(&fark, &esik, &st) <= 0);
    }
    p_mpd_birak(&da); p_mpd_birak(&db); p_mpd_birak(&dt);
    p_mpd_birak(&dif); p_mpd_birak(&fark); p_mpd_birak(&aa); p_mpd_birak(&ab);
    p_mpd_birak(&bir); p_mpd_birak(&esik);
    if (st & P_MPD_HATA_MASKESI) p_mpd_hata(st, NULL, satir, sutun);
    return sonuc;
}

/* calisma.sayi_metinlestir: int -> bütün basamaklar; Decimal -> 15 basamak ROUND_HALF_UP, normalize, düz yazım */
static const char* p_g_metinlestir(p_sayi a, char *buf, size_t cap) {
    if (a.tur == 0) {
        snprintf(buf, cap, "%" PRId64, a.t);
        return buf;
    }
    if (a.tur == 2) {
        if (a.k[1]) snprintf(buf, cap, "%s%" PRIu64 "%019" PRIu64, a.isaret ? "-" : "", a.k[1], a.k[0]);
        else snprintf(buf, cap, "%s%" PRIu64, a.isaret ? "-" : "", a.k[0]);
        return buf;
    }
    if (p_sayi_sifir_mi(a)) return "0";
    p_mpd_hazirla();
    P_MPD(x); P_MPD(n);
    uint32_t st = 0;
    p_sayi_mpd(&a, &x);
    mpd_qfinalize(&x, &p_mpd_yazi, &st);
    if (mpd_iszero(&x)) { p_mpd_birak(&x); return "0"; }
    mpd_qreduce(&n, &x, &p_mpd_yazi, &st);
    p_mpd_birak(&x);
    char rakam[32];
    snprintf(rakam, sizeof(rakam), "%" PRIu64, (uint64_t)n.data[0]);   /* 15 basamağa yuvarlandı: tek kelime */
    int nd = (int)strlen(rakam);
    long us = (long)n.exp;
    bool neg = mpd_isnegative(&n);
    p_mpd_birak(&n);
    size_t gerek = (size_t)nd + (size_t)(us < 0 ? -us : us) + 4;
    char *out = gerek <= cap ? buf : (char*)p_egitim_arena_alloc_atomik(gerek);
    int o = 0;
    if (neg) out[o++] = '-';
    if (us >= 0) {
        for (int i = 0; i < nd; i++) out[o++] = rakam[i];
        for (long i = 0; i < us; i++) out[o++] = '0';
    } else if (-us < nd) {
        long nokta = nd + us;
        for (long i = 0; i < nokta; i++) out[o++] = rakam[i];
        out[o++] = '.';
        for (long i = nokta; i < nd; i++) out[o++] = rakam[i];
    } else {
        out[o++] = '0';
        out[o++] = '.';
        for (long i = 0; i < -us - nd; i++) out[o++] = '0';
        for (int i = 0; i < nd; i++) out[o++] = rakam[i];
    }
    out[o] = '\0';
    return out;
}

/* Yazıyla sayıdan değer (yazidan_sayiya_cevir'in Decimal/int işlemleriyle aynı adımlar) */
static bool p_sayi_yazidan(const char *ham, p_sayi *sonuc, int satir, int sutun) {
    p_yazi_sayisi y;
    if (!p_yazidan_sayi(ham, &y)) return false;
    p_mpd_hazirla();
    char tb[48], pb[48], qb[48];
    p_u128_metin(y.tam, tb);
    if (y.bicim == 1 || y.bicim == 3) {
        p_u128_metin(y.pay, pb);
        qb[0] = '1';
        for (int i = 0; i < y.basamak && i < 40; i++) qb[1 + i] = '0';
        qb[1 + (y.basamak < 40 ? y.basamak : 40)] = '\0';
    }
    uint32_t st = 0;
    P_MPD(x); P_MPD(p); P_MPD(q); P_MPD(b); P_MPD(r);
    if (y.bicim == 0) {
        mpd_qset_string_exact(&x, tb, &st);
        if (y.negatif) { mpd_qminus(&r, &x, &p_mpd_tam, &st); p_mpd_birak(&x); *sonuc = p_sayi_tam_mpdden(&r, satir, sutun); }
        else *sonuc = p_sayi_tam_mpdden(&x, satir, sutun);
        return true;
    }
    if (y.bicim == 2) {
        mpd_qset_string_exact(&r, y.ondalik, &st);
    } else {
        mpd_qset_string_exact(&p, pb, &st);
        mpd_qset_string_exact(&q, qb, &st);
        mpd_qdiv(&b, &p, &q, &p_mpd_bag, &st);
        if (y.bicim == 1) {
            mpd_qset_string_exact(&x, tb, &st);
            mpd_qadd(&r, &x, &b, &p_mpd_bag, &st);
            p_mpd_birak(&b);
        } else {
            mpd_qcopy(&r, &b, &st);
            p_mpd_birak(&b);
        }
    }
    if (y.negatif) {
        P_MPD(n);
        mpd_qminus(&n, &r, &p_mpd_bag, &st);
        p_mpd_birak(&r);
        *sonuc = p_sayi_mpdden(&n, satir, sutun);
        return true;
    }
    *sonuc = p_sayi_mpdden(&r, satir, sutun);
    return true;
}

/* sayı(metin) / sayı_oku (yerlesik_sayi): '.' yoksa int(metin) (int64'e sığmazsa büyük tam), varsa
   Decimal(metin) (kesin). Geçersiz yazımda yanlış döner: sayı_oku yeniden sorar, sayı() durur. */
static bool p_g_sayi_dene(const char *ham, p_sayi *sonuc, int satir, int sutun) {
    bool noktali = false;
    char *t = p_sayi_metni_hazirla(ham, &noktali);
    p_mpd_hazirla();
    if (!noktali) {
        size_t i = (t[0] == '+' || t[0] == '-') ? 1 : 0;
        if (!(t[i] >= '0' && t[i] <= '9')) return p_sayi_yazidan(ham, sonuc, satir, sutun);
        for (size_t j = i; t[j]; j++) if (!(t[j] >= '0' && t[j] <= '9')) return p_sayi_yazidan(ham, sonuc, satir, sutun);
    }
    P_MPD(x);
    uint32_t st = 0;
    mpd_qset_string_exact(&x, t, &st);
    if ((st & MPD_Conversion_syntax) || mpd_isspecial(&x)) { p_mpd_birak(&x); return p_sayi_yazidan(ham, sonuc, satir, sutun); }
    *sonuc = noktali ? p_sayi_mpdden(&x, satir, sutun) : p_sayi_tam_mpdden(&x, satir, sutun);
    return true;
}

static p_sayi p_g_sayi_coz(const char *ham, int satir, int sutun) {
    p_sayi s;
    if (!p_g_sayi_dene(ham, &s, satir, sutun)) p_sayi_metni_gecersiz(ham, satir, sutun);
    return s;
}

static inline p_sayi p_g_yazidan_sayi_coz(const char *ham, int satir, int sutun) {
    p_sayi s;
    if (!p_sayi_yazidan(ham, &s, satir, sutun)) p_yazidan_sayi_gecersiz(ham, satir, sutun);
    return s;
}
"""

C_EGITIM_SON = r"""/* UTF-8 Metin İşlemleri */
/* Metin konum önbelleği: uzun metinde s[i], dilim ve harf harf gezme her erişimde metni baştan saymasın.
   Eğitim kipinde metinler değişmez; arena belleği program bitene kadar geri verilmez, çöp toplayıcılı derlemede de
   statik p_mko'daki gösterici girdinin metnini canlı tutar: aynı adres hep aynı metni gösterir (metni yerinde
   değiştiren bir işlem eklenirse girdisi buradan silinmeli). Yalnız ASCII metinde
   karakter = bayt; ötekilerde her 32 karakterde bir bayt konumu (durak) tutulur, erişim en çok 31 adım yürür.
   Kısa metinler önbelleğe girmez; girdiler en son kullanılan önde sıralanır. */
#define P_MKO_GIRDI 8
#define P_MKO_ARALIK 32
#define P_MKO_KISA 64
typedef struct {
    const char *metin;      /* NULL: boş girdi */
    int64_t uzunluk;        /* karakter sayısı (devam baytı olmayan baytlar) */
    size_t bayt;            /* bayt uzunluğu */
    const char **durak;     /* ASCII değilse durak[k] = (k * 32). karakterin adresi; ASCII ise NULL */
} p_mko_girdi;
static p_mko_girdi p_mko[P_MKO_GIRDI];

static p_mko_girdi p_mko_say(const char *s, bool duraklar) {
    p_mko_girdi g = { s, 0, 0, NULL };
    const char *p = s;
    for (; *p; p++) if ((*p & 0xC0) != 0x80) g.uzunluk++;
    g.bayt = (size_t)(p - s);
    if (duraklar && (size_t)g.uzunluk != g.bayt) {
        g.durak = (const char**)malloc((size_t)(g.uzunluk / P_MKO_ARALIK + 1) * sizeof(const char*));
        if (!g.durak) {
            fprintf(stderr, "Bellek yetersiz!\n");
            exit(1);
        }
        int64_t k = 0;
        for (p = s; *p; p++) {
            if ((*p & 0xC0) != 0x80) {
                if (k % P_MKO_ARALIK == 0) g.durak[k / P_MKO_ARALIK] = p;
                k++;
            }
        }
    }
    return g;
}

static p_mko_girdi* p_mko_ara(const char *s) {
    for (int j = 0; j < P_MKO_GIRDI; j++) {
        if (p_mko[j].metin == s) {
            if (j > 0) {
                p_mko_girdi g = p_mko[j];
                memmove(&p_mko[1], &p_mko[0], (size_t)j * sizeof(p_mko_girdi));
                p_mko[0] = g;
            }
            return &p_mko[0];
        }
    }
    return NULL;
}

/* s'nin girdisi; kısa metin önbelleğe girmez (*gecici doldurulur, duraksız) */
static const p_mko_girdi* p_mko_bul(const char *s, p_mko_girdi *gecici) {
    if (!s) s = "";
    p_mko_girdi *g = p_mko_ara(s);
    if (g) return g;
    if (strnlen(s, P_MKO_KISA) < P_MKO_KISA) {
        *gecici = p_mko_say(s, false);
        return gecici;
    }
    free((void*)p_mko[P_MKO_GIRDI - 1].durak);
    memmove(&p_mko[1], &p_mko[0], (P_MKO_GIRDI - 1) * sizeof(p_mko_girdi));
    p_mko[0] = p_mko_say(s, true);
    return &p_mko[0];
}

/* idx. karakterin adresi (0 <= idx <= uzunluk; idx == uzunluk metnin sonudur) */
static const char* p_mko_adres(const p_mko_girdi *g, int64_t idx) {
    if ((size_t)g->uzunluk == g->bayt) return g->metin + idx;
    if (idx >= g->uzunluk) return g->metin + g->bayt;
    const char *p;
    int64_t k;
    if (g->durak) { p = g->durak[idx / P_MKO_ARALIK]; k = idx % P_MKO_ARALIK; }
    else { p = g->metin; while ((*p & 0xC0) == 0x80) p++; k = idx; }
    for (; k > 0; k--) {
        p++;
        while ((*p & 0xC0) == 0x80) p++;
    }
    return p;
}

static int64_t p_egitim_metin_uzunluk(const char *s) {
    if (!s) return 0;
    for (int j = 0; j < P_MKO_GIRDI; j++) if (p_mko[j].metin == s) return p_mko[j].uzunluk;
    int64_t len = 0;
    while (*s) {
        if ((*s & 0xC0) != 0x80) len++;
        s++;
    }
    return len;
}

/* Tek harflik ASCII metinler: harf harf gezerken her harf için yeni bellek ayrılmasın */
#define P_AH1(c) {(char)(c), 0}
#define P_AH4(c) P_AH1(c), P_AH1((c) + 1), P_AH1((c) + 2), P_AH1((c) + 3)
#define P_AH16(c) P_AH4(c), P_AH4((c) + 4), P_AH4((c) + 8), P_AH4((c) + 12)
#define P_AH64(c) P_AH16(c), P_AH16((c) + 16), P_AH16((c) + 32), P_AH16((c) + 48)
static const char P_ASCII_HARFLER[128][2] = { P_AH64(0), P_AH64(64) };

static const char* p_egitim_metin_indeks(const char *s, int64_t idx, int satir, int sutun) {
    if (!s) s = "";
    p_mko_girdi gecici;
    const p_mko_girdi *g = p_mko_bul(s, &gecici);
    int64_t toplam = g->uzunluk;
    /* idx 0 tabanlı (negatifse sondan) */
    int64_t konum = idx >= 0 ? idx : toplam + idx;
    if (konum < 0 || konum >= toplam) {
        char msg[256], ipucu[256];
        snprintf(msg, sizeof(msg), "İndeks sınırların dışında: %" PRId64, idx);
        if (toplam == 0) {
            snprintf(ipucu, sizeof(ipucu), "Metin boş");
        } else {
            snprintf(ipucu, sizeof(ipucu), "Uzunluk %" PRId64 "; geçerli indeksler 0 ile %" PRId64 " arası (sondan: -1 ile -%" PRId64 ").", toplam, toplam - 1, toplam);
        }
        p_egitim_tuzak("Çalışma Zamanı Hatası", msg, satir, sutun, ipucu);
    }
    const char *start = p_mko_adres(g, konum);
    unsigned char b0 = (unsigned char)*start;
    if (b0 < 0x80) return P_ASCII_HARFLER[b0];
    size_t char_bytes = 1;
    while ((start[char_bytes] & 0xC0) == 0x80) char_bytes++;
    char *buf = (char*)p_egitim_arena_alloc_atomik(char_bytes + 1);
    memcpy(buf, start, char_bytes);
    buf[char_bytes] = '\0';
    return buf;
}

static const char* p_egitim_metin_birlestir(const char *a, const char *b) {
    if (!a) a = "";
    if (!b) b = "";
    size_t la = strlen(a);
    size_t lb = strlen(b);
    char *res = (char*)p_egitim_arena_alloc_atomik(la + lb + 1);
    memcpy(res, a, la);
    memcpy(res + la, b, lb);
    res[la + lb] = '\0';
    return res;
}

static const char* p_egitim_metin_tekrarla(const char *s, int64_t n, int satir, int sutun) {
    if (!s || n <= 0) return "";
    size_t ls = strlen(s);
    if (ls == 0) return "";
    size_t top = 0;
    if (__builtin_mul_overflow((size_t)n, ls, &top) || top > (size_t)(256 * 1024 * 1024)) {
        p_egitim_tuzak("Çalışma Zamanı Hatası", "Metin tekrarı derlenmiş programın sınırını aştı (en çok 256 MB).", satir, sutun, NULL);
    }
    char *res = (char*)p_egitim_arena_alloc_atomik(top + 1);
    for (int64_t i = 0; i < n; i++) {
        memcpy(res + (size_t)i * ls, s, ls);
    }
    res[top] = '\0';
    return res;
}

static inline bool p_egitim_metin_icinde(const char *parca, const char *butun) {
    if (!parca || !butun) return false;
    return strstr(butun, parca) != NULL;
}

/* Türkçe Alfabe Sırası (calisma.turkce_sira_anahtari ile birebir) */
static int p_turkce_alfabe_sirasi(uint32_t k) {
    switch (k) {
        case 'a': return 0;   case 'b': return 1;   case 'c': return 2;   case 0x00E7: return 3;
        case 'd': return 4;   case 'e': return 5;   case 'f': return 6;   case 'g': return 7;
        case 0x011F: return 8; case 'h': return 9;  case 0x0131: return 10; case 'i': return 11;
        case 'j': return 12;  case 'k': return 13;  case 'l': return 14;  case 'm': return 15;
        case 'n': return 16;  case 'o': return 17;  case 0x00F6: return 18; case 'p': return 19;
        case 'q': return 20;  case 'r': return 21;  case 's': return 22;  case 0x015F: return 23;
        case 't': return 24;  case 'u': return 25;  case 0x00FC: return 26; case 'v': return 27;
        case 'w': return 28;  case 'x': return 29;  case 'y': return 30;  case 'z': return 31;
        default: return -1;
    }
}

/* Büyük/küçük harf ve harf olma bilgisi kesin bilinen simge aralıkları (harf değil, küçük hâli kendisi) */
static bool p_harf_olmayan_aralik(uint32_t cp) {
    return (cp >= 0x2000 && cp <= 0x206F) || (cp >= 0x20A0 && cp <= 0x20CF) || (cp >= 0x2190 && cp <= 0x23FF)
        || (cp >= 0x2500 && cp <= 0x27BF) || (cp >= 0xFE00 && cp <= 0xFE0F) || (cp >= 0x1F000 && cp <= 0x1FAFF);
}

static bool p_harf_mi(uint32_t k) {
    if (k < 0x80) return (k >= 'a' && k <= 'z') || (k >= 'A' && k <= 'Z');
    if (k < 0x100) return k == 0xAA || k == 0xB5 || k == 0xBA || (k >= 0xC0 && k != 0xD7 && k != 0xF7);
    if (k < 0x180) return true;
    return false;
}

/* Bir kod noktasının sıralama öğesi: turkce_kucuk + şapkalı harf katlaması, sonra
   (1, alfabe sırası) | (2, harf) | (0, harf olmayan). Desteklenmeyen kod noktasında -1. */
static int p_turkce_sira_ogesi(uint32_t cp, int *grup, uint32_t *deger) {
    uint32_t k = cp;
    if (cp < 0x80) {
        if (cp == 'I') k = 0x0131;
        else if (cp >= 'A' && cp <= 'Z') k = cp + 32;
    } else if (cp < 0x100) {
        if (cp >= 0xC0 && cp <= 0xDE && cp != 0xD7) k = cp + 0x20;
    } else if (cp < 0x180) {
        if (cp == 0x0130) k = 'i';
        else if (cp == 0x0131 || cp == 0x0138 || cp == 0x0149 || cp == 0x017F) k = cp;
        else if (cp == 0x0178) k = 0xFF;
        else if ((cp >= 0x0139 && cp <= 0x0148) || (cp >= 0x0179 && cp <= 0x017E)) k = (cp % 2 == 1) ? cp + 1 : cp;
        else k = (cp % 2 == 0) ? cp + 1 : cp;
    } else if (!p_harf_olmayan_aralik(cp)) {
        return -1;
    }
    if (k == 0xE2) k = 'a';
    else if (k == 0xEE) k = 'i';
    else if (k == 0xFB) k = 'u';
    int sira = p_turkce_alfabe_sirasi(k);
    if (sira >= 0) { *grup = 1; *deger = (uint32_t)sira; return 0; }
    *grup = p_harf_mi(k) ? 2 : 0;
    *deger = k;
    return 0;
}

static uint32_t p_utf8_sonraki_cp(const char **ps) {
    const unsigned char *s = (const unsigned char*)*ps;
    if (!*s) return 0;
    uint32_t cp = 0;
    if (*s < 0x80) {
        cp = *s++;
    } else if ((*s & 0xE0) == 0xC0) {
        cp = (*s++ & 0x1F) << 6;
        if (*s) cp |= (*s++ & 0x3F);
    } else if ((*s & 0xF0) == 0xE0) {
        cp = (*s++ & 0x0F) << 12;
        if (*s) cp |= (*s++ & 0x3F) << 6;
        if (*s) cp |= (*s++ & 0x3F);
    } else if ((*s & 0xF8) == 0xF0) {
        cp = (*s++ & 0x07) << 18;
        if (*s) cp |= (*s++ & 0x3F) << 12;
        if (*s) cp |= (*s++ & 0x3F) << 6;
        if (*s) cp |= (*s++ & 0x3F);
    } else {
        cp = *s++;
    }
    *ps = (const char*)s;
    return cp;
}

/* Metin sıralaması (<, <=, >, >=): önce Türkçe birincil anahtar, eşitse özgün metin kod noktası
   sırasıyla (UTF-8 bayt sırası aynıdır). Eşitlik (==, !=) bu işlevi değil strcmp'yi kullanır. */
static int p_egitim_metin_karsilastir(const char *a, const char *b, int satir, int sutun) {
    if (!a) a = "";
    if (!b) b = "";
    const char *pa = a;
    const char *pb = b;
    while (*pa && *pb) {
        uint32_t ca = p_utf8_sonraki_cp(&pa);
        uint32_t cb = p_utf8_sonraki_cp(&pb);
        if (ca == cb) continue;
        int ga, gb;
        uint32_t da, db;
        if (p_turkce_sira_ogesi(ca, &ga, &da) < 0 || p_turkce_sira_ogesi(cb, &gb, &db) < 0) {
            p_egitim_tuzak("Çalışma Zamanı Hatası", "Bu metin karşılaştırması derlenmiş programda desteklenmiyor (Latin alfabesi dışında harf).", satir, sutun, "Bu programı yorumlayıcıda çalıştırabilirsin: petek program.bal");
        }
        if (ga != gb) return ga < gb ? -1 : 1;
        if (da != db) return da < db ? -1 : 1;
    }
    if (*pa) return 1;
    if (*pb) return -1;
    int c = strcmp(a, b);
    return c < 0 ? -1 : (c > 0 ? 1 : 0);
}

/* Dinamik Liste Yapıları (Öbekte arena ile tahsis edilir, referans taşır) */

typedef struct p_liste_tam {
    int64_t kapasite;
    int64_t uzunluk;
    int64_t *elemanlar;
} p_liste_tam;

static inline p_liste_tam* p_liste_tam_yeni(int64_t ilk_kapasite) {
    p_liste_tam *l = (p_liste_tam*)p_egitim_arena_alloc(sizeof(p_liste_tam));
    l->kapasite = ilk_kapasite > 0 ? ilk_kapasite : 8;
    l->uzunluk = 0;
    l->elemanlar = (int64_t*)p_egitim_arena_alloc_atomik((size_t)l->kapasite * sizeof(int64_t));
    return l;
}

static inline p_liste_tam* p_liste_tam_ekle(p_liste_tam *l, int64_t val) {
    if (!l) l = p_liste_tam_yeni(8);
    if (l->uzunluk >= l->kapasite) {
        int64_t yeni_kap = l->kapasite == 0 ? 8 : l->kapasite * 2;
        int64_t *yeni_elemanlar = (int64_t*)p_egitim_arena_alloc_atomik((size_t)yeni_kap * sizeof(int64_t));
        if (l->uzunluk > 0) memcpy(yeni_elemanlar, l->elemanlar, (size_t)l->uzunluk * sizeof(int64_t));
        l->elemanlar = yeni_elemanlar;
        l->kapasite = yeni_kap;
    }
    l->elemanlar[l->uzunluk++] = val;
    return l;
}

static inline int64_t p_liste_tam_indeks_oku(p_liste_tam *l, int64_t idx, int satir, int sutun) {
    int64_t pos = idx >= 0 ? idx : (l->uzunluk + idx);
    if (pos < 0 || pos >= l->uzunluk) {
        char msg[256], ipucu[256];
        snprintf(msg, sizeof(msg), "İndeks sınırların dışında: %" PRId64, idx);
        if (l->uzunluk == 0) snprintf(ipucu, sizeof(ipucu), "Dizi boş, hiç eleman yok.");
        else snprintf(ipucu, sizeof(ipucu), "Uzunluk %" PRId64 "; geçerli indeksler 0 ile %" PRId64 " arası (sondan: -1 ile -%" PRId64 ").", l->uzunluk, l->uzunluk - 1, l->uzunluk);
        p_egitim_tuzak("Çalışma Zamanı Hatası", msg, satir, sutun, ipucu);
    }
    return l->elemanlar[pos];
}

static inline void p_liste_tam_indeks_yaz(p_liste_tam *l, int64_t idx, int64_t val, int satir, int sutun) {
    int64_t pos = idx >= 0 ? idx : (l->uzunluk + idx);
    if (pos < 0 || pos >= l->uzunluk) {
        char msg[256], ipucu[256];
        snprintf(msg, sizeof(msg), "Liste boyutu aşıldı: indeks %" PRId64, idx);
        if (l->uzunluk == 0) snprintf(ipucu, sizeof(ipucu), "Dizi boş, hiç eleman yok.");
        else snprintf(ipucu, sizeof(ipucu), "Uzunluk %" PRId64 "; geçerli indeksler 0 ile %" PRId64 " arası (sondan: -1 ile -%" PRId64 ").", l->uzunluk, l->uzunluk - 1, l->uzunluk);
        p_egitim_tuzak("Çalışma Zamanı Hatası", msg, satir, sutun, ipucu);
    }
    l->elemanlar[pos] = val;
}

/* çıkar(l, sıra): yerlesik_cikar ile aynı denetim sırası ve iletiler (list.pop) */
static int64_t p_egitim_cikar_konumu(int64_t uzunluk, int64_t idx, int satir, int sutun) {
    int64_t pos = idx >= 0 ? idx : (uzunluk + idx);
    if (pos < 0 || pos >= uzunluk) {
        char msg[96], ipucu[192];
        snprintf(msg, sizeof(msg), "Geçersiz dizi indeksi: %" PRId64, idx);
        if (uzunluk == 0) snprintf(ipucu, sizeof(ipucu), "Dizi boş, hiç eleman yok.");
        else snprintf(ipucu, sizeof(ipucu), "Uzunluk %" PRId64 "; geçerli indeksler 0 ile %" PRId64 " arası (sondan: -1 ile -%" PRId64 ").", uzunluk, uzunluk - 1, uzunluk);
        p_egitim_tuzak("Çalışma Zamanı Hatası", msg, satir, sutun, ipucu);
    }
    return pos;
}

static inline int64_t p_liste_tam_cikar(p_liste_tam *l, int64_t idx, int satir, int sutun) {
    int64_t pos = p_egitim_cikar_konumu(l ? l->uzunluk : 0, idx, satir, sutun);
    int64_t val = l->elemanlar[pos];
    for (int64_t i = pos; i < l->uzunluk - 1; i++) l->elemanlar[i] = l->elemanlar[i + 1];
    l->uzunluk--;
    return val;
}

static inline int64_t p_liste_tam_toplam(p_liste_tam *l, int satir, int sutun) {
    if (!l) return 0;
    int64_t sum = 0;
    for (int64_t i = 0; i < l->uzunluk; i++) sum = p_egitim_topla_tam(sum, l->elemanlar[i], satir, sutun);
    return sum;
}

static inline int64_t p_liste_tam_en_buyuk(p_liste_tam *l, int satir, int sutun) {
    if (!l || l->uzunluk == 0) p_egitim_tuzak("Çalışma Zamanı Hatası", "Boş dizide 'en_büyük' eleman bulunamaz.", satir, sutun, NULL);
    int64_t m = l->elemanlar[0];
    for (int64_t i = 1; i < l->uzunluk; i++) if (l->elemanlar[i] > m) m = l->elemanlar[i];
    return m;
}

static inline int64_t p_liste_tam_en_kucuk(p_liste_tam *l, int satir, int sutun) {
    if (!l || l->uzunluk == 0) p_egitim_tuzak("Çalışma Zamanı Hatası", "Boş dizide 'en_küçük' eleman bulunamaz.", satir, sutun, NULL);
    int64_t m = l->elemanlar[0];
    for (int64_t i = 1; i < l->uzunluk; i++) if (l->elemanlar[i] < m) m = l->elemanlar[i];
    return m;
}

/* p_liste_gercek: öğe türü p_gercek (arka uca göre double ya da p_sayi) */
typedef struct p_liste_gercek {
    int64_t kapasite;
    int64_t uzunluk;
    p_gercek *elemanlar;
} p_liste_gercek;

static inline p_liste_gercek* p_liste_gercek_yeni(int64_t ilk_kapasite) {
    p_liste_gercek *l = (p_liste_gercek*)p_egitim_arena_alloc(sizeof(p_liste_gercek));
    l->kapasite = ilk_kapasite > 0 ? ilk_kapasite : 8;
    l->uzunluk = 0;
    l->elemanlar = (p_gercek*)p_egitim_arena_alloc_atomik((size_t)l->kapasite * sizeof(p_gercek));
    return l;
}

static inline p_liste_gercek* p_liste_gercek_ekle(p_liste_gercek *l, p_gercek val) {
    if (!l) l = p_liste_gercek_yeni(8);
    if (l->uzunluk >= l->kapasite) {
        int64_t yeni_kap = l->kapasite == 0 ? 8 : l->kapasite * 2;
        p_gercek *yeni_elemanlar = (p_gercek*)p_egitim_arena_alloc_atomik((size_t)yeni_kap * sizeof(p_gercek));
        if (l->uzunluk > 0) memcpy(yeni_elemanlar, l->elemanlar, (size_t)l->uzunluk * sizeof(p_gercek));
        l->elemanlar = yeni_elemanlar;
        l->kapasite = yeni_kap;
    }
    l->elemanlar[l->uzunluk++] = val;
    return l;
}

static inline p_gercek p_liste_gercek_indeks_oku(p_liste_gercek *l, int64_t idx, int satir, int sutun) {
    int64_t pos = idx >= 0 ? idx : (l->uzunluk + idx);
    if (pos < 0 || pos >= l->uzunluk) {
        char msg[256], ipucu[256];
        snprintf(msg, sizeof(msg), "İndeks sınırların dışında: %" PRId64, idx);
        if (l->uzunluk == 0) snprintf(ipucu, sizeof(ipucu), "Dizi boş, hiç eleman yok.");
        else snprintf(ipucu, sizeof(ipucu), "Uzunluk %" PRId64 "; geçerli indeksler 0 ile %" PRId64 " arası (sondan: -1 ile -%" PRId64 ").", l->uzunluk, l->uzunluk - 1, l->uzunluk);
        p_egitim_tuzak("Çalışma Zamanı Hatası", msg, satir, sutun, ipucu);
    }
    return l->elemanlar[pos];
}

static inline void p_liste_gercek_indeks_yaz(p_liste_gercek *l, int64_t idx, p_gercek val, int satir, int sutun) {
    int64_t pos = idx >= 0 ? idx : (l->uzunluk + idx);
    if (pos < 0 || pos >= l->uzunluk) {
        char msg[256], ipucu[256];
        snprintf(msg, sizeof(msg), "Liste boyutu aşıldı: indeks %" PRId64, idx);
        if (l->uzunluk == 0) snprintf(ipucu, sizeof(ipucu), "Dizi boş, hiç eleman yok.");
        else snprintf(ipucu, sizeof(ipucu), "Uzunluk %" PRId64 "; geçerli indeksler 0 ile %" PRId64 " arası (sondan: -1 ile -%" PRId64 ").", l->uzunluk, l->uzunluk - 1, l->uzunluk);
        p_egitim_tuzak("Çalışma Zamanı Hatası", msg, satir, sutun, ipucu);
    }
    l->elemanlar[pos] = val;
}

static inline p_gercek p_liste_gercek_cikar(p_liste_gercek *l, int64_t idx, int satir, int sutun) {
    int64_t pos = p_egitim_cikar_konumu(l ? l->uzunluk : 0, idx, satir, sutun);
    p_gercek val = l->elemanlar[pos];
    for (int64_t i = pos; i < l->uzunluk - 1; i++) l->elemanlar[i] = l->elemanlar[i + 1];
    l->uzunluk--;
    return val;
}

static inline p_gercek p_liste_gercek_toplam(p_liste_gercek *l, int satir, int sutun) {
    p_gercek t = p_g_tamdan(0);
    for (int64_t i = 0; l && i < l->uzunluk; i++) t = p_g_topla(t, l->elemanlar[i], satir, sutun);
    return t;
}

static inline p_gercek p_liste_gercek_en_buyuk(p_liste_gercek *l, int satir, int sutun) {
    if (!l || l->uzunluk == 0) p_egitim_tuzak("Çalışma Zamanı Hatası", "Boş dizide 'en_büyük' eleman bulunamaz.", satir, sutun, NULL);
    p_gercek m = l->elemanlar[0];
    for (int64_t i = 1; i < l->uzunluk; i++) if (p_g_karsilastir(l->elemanlar[i], m) > 0) m = l->elemanlar[i];
    return m;
}

static inline p_gercek p_liste_gercek_en_kucuk(p_liste_gercek *l, int satir, int sutun) {
    if (!l || l->uzunluk == 0) p_egitim_tuzak("Çalışma Zamanı Hatası", "Boş dizide 'en_küçük' eleman bulunamaz.", satir, sutun, NULL);
    p_gercek m = l->elemanlar[0];
    for (int64_t i = 1; i < l->uzunluk; i++) if (p_g_karsilastir(l->elemanlar[i], m) < 0) m = l->elemanlar[i];
    return m;
}

static inline bool p_liste_gercek_dolu(p_liste_gercek *l) { return l && l->uzunluk > 0; }


/* p_liste_metin */
typedef struct p_liste_metin {
    int64_t kapasite;
    int64_t uzunluk;
    const char **elemanlar;
} p_liste_metin;

static inline p_liste_metin* p_liste_metin_yeni(int64_t ilk_kapasite) {
    p_liste_metin *l = (p_liste_metin*)p_egitim_arena_alloc(sizeof(p_liste_metin));
    l->kapasite = ilk_kapasite > 0 ? ilk_kapasite : 8;
    l->uzunluk = 0;
    l->elemanlar = (const char**)p_egitim_arena_alloc((size_t)l->kapasite * sizeof(const char*));
    return l;
}

static inline p_liste_metin* p_liste_metin_ekle(p_liste_metin *l, const char *val) {
    if (!l) l = p_liste_metin_yeni(8);
    if (l->uzunluk >= l->kapasite) {
        int64_t yeni_kap = l->kapasite == 0 ? 8 : l->kapasite * 2;
        const char **yeni_elemanlar = (const char**)p_egitim_arena_alloc((size_t)yeni_kap * sizeof(const char*));
        if (l->uzunluk > 0) memcpy(yeni_elemanlar, l->elemanlar, (size_t)l->uzunluk * sizeof(const char*));
        l->elemanlar = yeni_elemanlar;
        l->kapasite = yeni_kap;
    }
    l->elemanlar[l->uzunluk++] = val;
    return l;
}

static inline const char* p_liste_metin_indeks_oku(p_liste_metin *l, int64_t idx, int satir, int sutun) {
    int64_t pos = idx >= 0 ? idx : (l->uzunluk + idx);
    if (pos < 0 || pos >= l->uzunluk) {
        char msg[256], ipucu[256];
        snprintf(msg, sizeof(msg), "İndeks sınırların dışında: %" PRId64, idx);
        if (l->uzunluk == 0) snprintf(ipucu, sizeof(ipucu), "Dizi boş, hiç eleman yok.");
        else snprintf(ipucu, sizeof(ipucu), "Uzunluk %" PRId64 "; geçerli indeksler 0 ile %" PRId64 " arası (sondan: -1 ile -%" PRId64 ").", l->uzunluk, l->uzunluk - 1, l->uzunluk);
        p_egitim_tuzak("Çalışma Zamanı Hatası", msg, satir, sutun, ipucu);
    }
    return l->elemanlar[pos];
}

static inline void p_liste_metin_indeks_yaz(p_liste_metin *l, int64_t idx, const char *val, int satir, int sutun) {
    int64_t pos = idx >= 0 ? idx : (l->uzunluk + idx);
    if (pos < 0 || pos >= l->uzunluk) {
        char msg[256], ipucu[256];
        snprintf(msg, sizeof(msg), "Liste boyutu aşıldı: indeks %" PRId64, idx);
        if (l->uzunluk == 0) snprintf(ipucu, sizeof(ipucu), "Dizi boş, hiç eleman yok.");
        else snprintf(ipucu, sizeof(ipucu), "Uzunluk %" PRId64 "; geçerli indeksler 0 ile %" PRId64 " arası (sondan: -1 ile -%" PRId64 ").", l->uzunluk, l->uzunluk - 1, l->uzunluk);
        p_egitim_tuzak("Çalışma Zamanı Hatası", msg, satir, sutun, ipucu);
    }
    l->elemanlar[pos] = val;
}

static inline const char* p_liste_metin_cikar(p_liste_metin *l, int64_t idx, int satir, int sutun) {
    int64_t pos = p_egitim_cikar_konumu(l ? l->uzunluk : 0, idx, satir, sutun);
    const char *val = l->elemanlar[pos];
    for (int64_t i = pos; i < l->uzunluk - 1; i++) l->elemanlar[i] = l->elemanlar[i + 1];
    l->uzunluk--;
    return val;
}

/* p_liste_mantik */
typedef struct p_liste_mantik {
    int64_t kapasite;
    int64_t uzunluk;
    bool *elemanlar;
} p_liste_mantik;

static inline p_liste_mantik* p_liste_mantik_yeni(int64_t ilk_kapasite) {
    p_liste_mantik *l = (p_liste_mantik*)p_egitim_arena_alloc(sizeof(p_liste_mantik));
    l->kapasite = ilk_kapasite > 0 ? ilk_kapasite : 8;
    l->uzunluk = 0;
    l->elemanlar = (bool*)p_egitim_arena_alloc_atomik((size_t)l->kapasite * sizeof(bool));
    return l;
}

static inline p_liste_mantik* p_liste_mantik_ekle(p_liste_mantik *l, bool val) {
    if (!l) l = p_liste_mantik_yeni(8);
    if (l->uzunluk >= l->kapasite) {
        int64_t yeni_kap = l->kapasite == 0 ? 8 : l->kapasite * 2;
        bool *yeni_elemanlar = (bool*)p_egitim_arena_alloc_atomik((size_t)yeni_kap * sizeof(bool));
        if (l->uzunluk > 0) memcpy(yeni_elemanlar, l->elemanlar, (size_t)l->uzunluk * sizeof(bool));
        l->elemanlar = yeni_elemanlar;
        l->kapasite = yeni_kap;
    }
    l->elemanlar[l->uzunluk++] = val;
    return l;
}

static inline bool p_liste_mantik_indeks_oku(p_liste_mantik *l, int64_t idx, int satir, int sutun) {
    int64_t pos = idx >= 0 ? idx : (l->uzunluk + idx);
    if (pos < 0 || pos >= l->uzunluk) {
        char msg[256], ipucu[256];
        snprintf(msg, sizeof(msg), "İndeks sınırların dışında: %" PRId64, idx);
        if (l->uzunluk == 0) snprintf(ipucu, sizeof(ipucu), "Dizi boş, hiç eleman yok.");
        else snprintf(ipucu, sizeof(ipucu), "Uzunluk %" PRId64 "; geçerli indeksler 0 ile %" PRId64 " arası (sondan: -1 ile -%" PRId64 ").", l->uzunluk, l->uzunluk - 1, l->uzunluk);
        p_egitim_tuzak("Çalışma Zamanı Hatası", msg, satir, sutun, ipucu);
    }
    return l->elemanlar[pos];
}

static inline void p_liste_mantik_indeks_yaz(p_liste_mantik *l, int64_t idx, bool val, int satir, int sutun) {
    int64_t pos = idx >= 0 ? idx : (l->uzunluk + idx);
    if (pos < 0 || pos >= l->uzunluk) {
        char msg[256], ipucu[256];
        snprintf(msg, sizeof(msg), "Liste boyutu aşıldı: indeks %" PRId64, idx);
        if (l->uzunluk == 0) snprintf(ipucu, sizeof(ipucu), "Dizi boş, hiç eleman yok.");
        else snprintf(ipucu, sizeof(ipucu), "Uzunluk %" PRId64 "; geçerli indeksler 0 ile %" PRId64 " arası (sondan: -1 ile -%" PRId64 ").", l->uzunluk, l->uzunluk - 1, l->uzunluk);
        p_egitim_tuzak("Çalışma Zamanı Hatası", msg, satir, sutun, ipucu);
    }
    l->elemanlar[pos] = val;
}

static inline bool p_liste_mantik_cikar(p_liste_mantik *l, int64_t idx, int satir, int sutun) {
    int64_t pos = p_egitim_cikar_konumu(l ? l->uzunluk : 0, idx, satir, sutun);
    bool val = l->elemanlar[pos];
    for (int64_t i = pos; i < l->uzunluk - 1; i++) l->elemanlar[i] = l->elemanlar[i + 1];
    l->uzunluk--;
    return val;
}

/* Doğruluk değeri: boş liste yanlış sayılır (yorumlayıcıdaki gibi) */
static inline bool p_liste_tam_dolu(p_liste_tam *l) { return l && l->uzunluk > 0; }
static inline bool p_liste_metin_dolu(p_liste_metin *l) { return l && l->uzunluk > 0; }
static inline bool p_liste_mantik_dolu(p_liste_mantik *l) { return l && l->uzunluk > 0; }

/* Döngüsel / aşırı derin kalıp-liste-sözlük yazdırmasında yığın taşmasını engeller */
static int p_yazdir_derinlik = 0;
static inline void p_yazdir_gir(void) {
    if (++p_yazdir_derinlik > 200) {
        p_yazdir_derinlik = 0;
        p_egitim_tuzak("Çalışma Zamanı Hatası", "Değer döngüsel ya da çok derin, derlenmiş programda yazdırılamadı.", 0, 0, "Kendine başvuran kalıp/liste/sözlük alanlarını doğrudan yazdırmaktan kaçın.");
    }
}
static inline void p_yazdir_cik(void) {
    if (p_yazdir_derinlik > 0) p_yazdir_derinlik--;
}

/* Liste Yazdırma Yardımcıları */
static void p_egitim_yazdir_liste_tam(p_liste_tam *l) {
    if (!l) { fputs("[]", stdout); return; }
    putchar('[');
    for (int64_t i = 0; i < l->uzunluk; i++) {
        if (i > 0) printf(", ");
        printf("%" PRId64, l->elemanlar[i]);
    }
    putchar(']');
}


static void p_egitim_yazdir_liste_metin(p_liste_metin *l) {
    if (!l) { fputs("[]", stdout); return; }
    putchar('[');
    for (int64_t i = 0; i < l->uzunluk; i++) {
        if (i > 0) printf(", ");
        putchar('"');
        const char *s = l->elemanlar[i];
        if (s) {
            for (; *s; s++) {
                if (*s == '"') fputs("\\\"", stdout);
                else if (*s == '\\') fputs("\\\\", stdout);
                else if (*s == '\n') fputs("\\n", stdout);
                else if (*s == '\t') fputs("\\t", stdout);
                else putchar(*s);
            }
        }
        putchar('"');
    }
    putchar(']');
}

static void p_egitim_yazdir_liste_mantik(p_liste_mantik *l) {
    if (!l) { fputs("[]", stdout); return; }
    putchar('[');
    for (int64_t i = 0; i < l->uzunluk; i++) {
        if (i > 0) printf(", ");
        fputs(l->elemanlar[i] ? "doğru" : "yanlış", stdout);
    }
    putchar(']');
}

/* Temel Yazdırma Yardımcıları */
static inline void p_egitim_yazdir_tam(int64_t v) {
    printf("%" PRId64, v);
}


static inline void p_egitim_yazdir_metin(const char *v) {
    if (v) fputs(v, stdout);
}

static void p_egitim_yazdir_metin_temsil(const char *s) {
    putchar('"');
    if (s) {
        for (; *s; s++) {
            if (*s == '"') fputs("\\\"", stdout);
            else if (*s == '\\') fputs("\\\\", stdout);
            else if (*s == '\n') fputs("\\n", stdout);
            else if (*s == '\t') fputs("\\t", stdout);
            else putchar(*s);
        }
    }
    putchar('"');
}

static inline void p_egitim_yazdir_mantik(bool v) {
    fputs(v ? "doğru" : "yanlış", stdout);
}

static inline void p_egitim_yazdir_bos(uint8_t v) {
    (void)v;
    fputs("boş", stdout);
}

static inline void p_egitim_yazdir_bosluk(void) {
    putchar(' ');
}

static inline void p_egitim_yazdir_satir_sonu(void) {
    putchar('\n');
}

/* Yerleşik Fonksiyonlar */



static inline bool p_egitim_cift_mi(int64_t v) {
    return (v % 2) == 0;
}

static inline bool p_egitim_tek_mi(int64_t v) {
    return (v % 2) != 0;
}

/* Gerçek sayıda: tam değerli değilse yanlış (yerlesik_cift_mi/tek_mi gibi) */


/* Tam sayı beklenen yerde gerçek değer (tamsayiya_donustur): tam değerli değilse yorumlayıcının iletisiyle tuzak */

static inline const char* p_egitim_metin_donustur_tam(int64_t v) {
    char buf[64];
    snprintf(buf, sizeof(buf), "%" PRId64, v);
    char *res = (char*)p_egitim_arena_alloc_atomik(strlen(buf) + 1);
    strcpy(res, buf);
    return res;
}


static inline const char* p_egitim_metin_donustur_mantik(bool v) {
    return v ? "doğru" : "yanlış";
}

static inline const char* p_egitim_metin_donustur_metin(const char *s) {
    return s ? s : "";
}

static inline const char* p_egitim_metin_donustur_bos(uint8_t v) {
    (void)v;
    return "boş";
}

/* Sözlük anahtar karma (FNV-1a / splitmix64) yardımcıları */
static inline uint64_t p_egitim_hash_str(const char *s) {
    uint64_t h = 14695981039346656037ULL;
    if (s) {
        for (; *s; s++) {
            h ^= (unsigned char)*s;
            h *= 1099511628211ULL;
        }
    }
    return h;
}

static inline uint64_t p_egitim_hash_tam(int64_t v) {
    uint64_t x = (uint64_t)v;
    x = (x ^ (x >> 30)) * 0xbf58476d1ce4e5b9ULL;
    x = (x ^ (x >> 27)) * 0x94d049bb133111ebULL;
    return x ^ (x >> 31);
}

static inline uint64_t p_egitim_hash_mantik(bool v) {
    return v ? 1ULL : 0ULL;
}

static inline uint64_t p_egitim_hash_bos(uint8_t v) {
    (void)v;
    return 0x9e3779b97f4a7c15ULL;
}

static inline p_liste_tam* p_egitim_aralik(int64_t bas, int64_t bit, int64_t adim, int satir, int sutun) {
    if (adim == 0) {
        p_egitim_tuzak("Çalışma Zamanı Hatası", "Aralık adımı 0 olamaz.", satir, sutun, NULL);
    }
    p_liste_tam *l = p_liste_tam_yeni(16);
    bool son = false;
    for (int64_t i = bas; !son && (adim > 0 ? i <= bit : i >= bit); son = __builtin_add_overflow(i, adim, &i)) {
        p_liste_tam_ekle(l, i);
    }
    return l;
}

/* Öğe türü (takma adlar yüzünden) gerçeğe genişlemiş bir listeye giden aralık */

/* sayı(metin): yerlesik_sayi kuralları (kırpma, tek virgül = ondalık ayırıcı). Derlenmiş programda
   sonuç tam sayıdır; tam değerli olmayan ondalık metin açıkça durur (sessizce yuvarlanmaz). */

/* Liste -> metin (deger_metinlestir / deger_temsil ile aynı biçim) */
typedef struct { char *veri; size_t uzunluk; size_t kapasite; } p_metin_yapici;

static void p_my_ekle(p_metin_yapici *m, const char *s) {
    size_t ls = strlen(s);
    if (m->uzunluk + ls + 1 > m->kapasite) {
        size_t yeni = m->kapasite ? m->kapasite * 2 : 64;
        while (yeni < m->uzunluk + ls + 1) yeni *= 2;
        char *v = (char*)p_egitim_arena_alloc_atomik(yeni);
        if (m->uzunluk) memcpy(v, m->veri, m->uzunluk);
        m->veri = v;
        m->kapasite = yeni;
    }
    memcpy(m->veri + m->uzunluk, s, ls);
    m->uzunluk += ls;
    m->veri[m->uzunluk] = '\0';
}

static void p_my_metin_temsil(p_metin_yapici *m, const char *s) {
    p_my_ekle(m, "\"");
    char tek[2] = {0, 0};
    for (; s && *s; s++) {
        if (*s == '"') p_my_ekle(m, "\\\"");
        else if (*s == '\\') p_my_ekle(m, "\\\\");
        else if (*s == '\n') p_my_ekle(m, "\\n");
        else if (*s == '\t') p_my_ekle(m, "\\t");
        else { tek[0] = *s; p_my_ekle(m, tek); }
    }
    p_my_ekle(m, "\"");
}

static const char* p_egitim_metin_donustur_liste_tam(p_liste_tam *l) {
    p_metin_yapici m = {0};
    p_my_ekle(&m, "[");
    char buf[32];
    for (int64_t i = 0; l && i < l->uzunluk; i++) {
        if (i > 0) p_my_ekle(&m, ", ");
        snprintf(buf, sizeof(buf), "%" PRId64, l->elemanlar[i]);
        p_my_ekle(&m, buf);
    }
    p_my_ekle(&m, "]");
    return m.veri;
}


static const char* p_egitim_metin_donustur_liste_metin(p_liste_metin *l) {
    p_metin_yapici m = {0};
    p_my_ekle(&m, "[");
    for (int64_t i = 0; l && i < l->uzunluk; i++) {
        if (i > 0) p_my_ekle(&m, ", ");
        p_my_metin_temsil(&m, l->elemanlar[i]);
    }
    p_my_ekle(&m, "]");
    return m.veri;
}

static const char* p_egitim_metin_donustur_liste_mantik(p_liste_mantik *l) {
    p_metin_yapici m = {0};
    p_my_ekle(&m, "[");
    for (int64_t i = 0; l && i < l->uzunluk; i++) {
        if (i > 0) p_my_ekle(&m, ", ");
        p_my_ekle(&m, l->elemanlar[i] ? "doğru" : "yanlış");
    }
    p_my_ekle(&m, "]");
    return m.veri;
}

/* Gerçek sayı yazdırma / metne çevirme (arka uçtan bağımsız) */
static inline void p_egitim_yazdir_gercek(p_gercek v) {
    char buf[64];
    fputs(p_g_metinlestir(v, buf, sizeof(buf)), stdout);
}

static inline uint64_t p_egitim_hash_gercek(p_gercek v) {
    char buf[64];
    return p_egitim_hash_str(p_g_metinlestir(v, buf, sizeof(buf)));
}

static void p_egitim_yazdir_liste_gercek(p_liste_gercek *l) {
    if (!l) { fputs("[]", stdout); return; }
    putchar('[');
    char buf[64];
    for (int64_t i = 0; i < l->uzunluk; i++) {
        if (i > 0) printf(", ");
        fputs(p_g_metinlestir(l->elemanlar[i], buf, sizeof(buf)), stdout);
    }
    putchar(']');
}

static const char* p_egitim_metin_donustur_gercek(p_gercek v) {
    char buf[64];
    const char *s = p_g_metinlestir(v, buf, sizeof(buf));
    if (s != buf) return s;
    size_t n = strlen(buf) + 1;
    char *r = (char*)p_egitim_arena_alloc_atomik(n);
    memcpy(r, buf, n);
    return r;
}

static const char* p_egitim_metin_donustur_liste_gercek(p_liste_gercek *l) {
    p_metin_yapici m = {0};
    p_my_ekle(&m, "[");
    char buf[64];
    for (int64_t i = 0; l && i < l->uzunluk; i++) {
        if (i > 0) p_my_ekle(&m, ", ");
        p_my_ekle(&m, p_g_metinlestir(l->elemanlar[i], buf, sizeof(buf)));
    }
    p_my_ekle(&m, "]");
    return m.veri;
}

/* Öğe türü (takma adlar yüzünden) gerçeğe genişlemiş bir listeye giden aralık: öğeler tam kalır */
static p_liste_gercek* p_egitim_aralik_gercek(int64_t bas, int64_t bit, int64_t adim, int satir, int sutun) {
    p_liste_tam *t = p_egitim_aralik(bas, bit, adim, satir, sutun);
    p_liste_gercek *l = p_liste_gercek_yeni(t->uzunluk > 0 ? t->uzunluk : 8);
    for (int64_t i = 0; i < t->uzunluk; i++) p_liste_gercek_ekle(l, p_g_tamdan(t->elemanlar[i]));
    return l;
}

/* Girdi (yerlesik_oku, yerlesik_sayi_oku): istem satır sonu olmadan yazılır, bir satır okunur. POSIX'te
   Python stdin'i newline="\n" ile açar: yalnız \n satırı bitirir, \r metinde kalır. Hiç okunamadan dosya sonu: NULL. */
static const char* p_egitim_satir_oku(void) {
    size_t kap = 128, n = 0;
    char *b = (char*)p_egitim_arena_alloc_atomik(kap);
    int c;
    bool okundu = false;
    while ((c = getchar()) != EOF) {
        okundu = true;
        if (c == '\n') break;
        if (n + 1 >= kap) {
            char *yeni = (char*)p_egitim_arena_alloc_atomik(kap * 2);
            memcpy(yeni, b, n);
            b = yeni;
            kap *= 2;
        }
        b[n++] = (char)c;
    }
    if (!okundu) return NULL;
    b[n] = '\0';
    return b;
}

static void p_egitim_istem_yaz(const char *istem) {
    if (istem && istem[0]) fputs(istem, stdout);
    fflush(stdout);
}

/* oku / girdi: dosya sonunda boş metin */
static const char* p_egitim_oku(const char *istem) {
    p_egitim_istem_yaz(istem);
    const char *s = p_egitim_satir_oku();
    return s ? s : "";
}

/* sayı_oku: geçerli bir sayı girilene dek yeniden sorar; dosya sonunda durur */
static p_gercek p_egitim_sayi_oku(const char *istem, int satir, int sutun) {
    for (;;) {
        p_egitim_istem_yaz(istem);
        const char *s = p_egitim_satir_oku();
        if (!s) p_egitim_tuzak("Çalışma Zamanı Hatası", "Girdi akışı kapandı, sayı okunamadı.", satir, sutun, NULL);
        p_gercek v;
        if (p_g_sayi_dene(s, &v, satir, sutun)) return v;
        fputs("\xf0\x9f\x8d\xaf Lütfen bir sayı yaz (ör. 42 ya da 3,5).\n", stdout);
    }
}

/* rastgele(alt, üst): iki uç dahil düzgün dağılımlı tam sayı (sınırlar ters verilirse yer değiştirir).
   Yorumlayıcı gibi her çalıştırmada farklı tohum: /dev/urandom, yoksa saat. */
#include <time.h>
static uint64_t p_rastgele_durum = 0;

static uint64_t p_rastgele_sonraki(void) {
    if (p_rastgele_durum == 0) {
        uint64_t tohum = 0;
        FILE *f = fopen("/dev/urandom", "rb");
        if (f) {
            if (fread(&tohum, sizeof(tohum), 1, f) != 1) tohum = 0;
            fclose(f);
        }
        if (tohum == 0) tohum = (uint64_t)time(NULL) ^ ((uint64_t)clock() << 20) ^ (uint64_t)(uintptr_t)&tohum;
        p_rastgele_durum = tohum | 1u;
    }
    uint64_t z = (p_rastgele_durum += 0x9E3779B97F4A7C15ull);   /* splitmix64 */
    z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9ull;
    z = (z ^ (z >> 27)) * 0x94D049BB133111EBull;
    return z ^ (z >> 31);
}

static int64_t p_egitim_rastgele(int64_t alt, int64_t ust) {
    if (alt > ust) { int64_t t = alt; alt = ust; ust = t; }
    uint64_t fark = (uint64_t)ust - (uint64_t)alt;
    if (fark == UINT64_MAX) return (int64_t)p_rastgele_sonraki();
    uint64_t n = fark + 1u;
    uint64_t sinir = UINT64_MAX - (UINT64_MAX % n);   /* modülo yanlılığı olmasın */
    uint64_t r;
    do { r = p_rastgele_sonraki(); } while (r >= sinir);
    return (int64_t)((uint64_t)alt + r % n);
}

/* ---- Aşama 3.1a metin/sayı yerleşikleri (yerlesik.py ile birebir) ---- */

/* Python str.isspace() kümesi (strip/split için) */
static bool p_py_bosluk_mu(uint32_t c) {
    return (c >= 0x09 && c <= 0x0D) || (c >= 0x1C && c <= 0x20) || c == 0x85 || c == 0xA0 || c == 0x1680 ||
           (c >= 0x2000 && c <= 0x200A) || c == 0x2028 || c == 0x2029 || c == 0x202F || c == 0x205F || c == 0x3000;
}

static char* p_egitim_metin_kopya(const char *bas, size_t n) {
    char *r = (char*)p_egitim_arena_alloc_atomik(n + 1);
    if (n) memcpy(r, bas, n);
    r[n] = '\0';
    return r;
}

/* ters(metin): kod noktası sırası tersine */
static const char* p_egitim_metin_ters(const char *s) {
    size_t n = strlen(s);
    char *r = (char*)p_egitim_arena_alloc_atomik(n + 1);
    const char *p = s;
    size_t yaz = n;
    while (*p) {
        const char *bas = p;
        (void)p_utf8_sonraki_cp_on(&p);
        size_t u = (size_t)(p - bas);
        yaz -= u;
        memcpy(r + yaz, bas, u);
    }
    r[n] = '\0';
    return r;
}

/* kırp(metin): str.strip() */
static const char* p_egitim_metin_kirp(const char *s) {
    const char *p = s, *bas = s;
    while (*p) {
        const char *onceki = p;
        if (!p_py_bosluk_mu(p_utf8_sonraki_cp_on(&p))) { bas = onceki; break; }
        bas = p;
    }
    const char *son = bas;
    p = bas;
    while (*p) {
        uint32_t c = p_utf8_sonraki_cp_on(&p);
        if (!p_py_bosluk_mu(c)) son = p;
    }
    return p_egitim_metin_kopya(bas, (size_t)(son - bas));
}

/* böl(metin) / böl(metin, ""): str.split() — boşluk dizilerinde böler, boş parça üretmez */
static p_liste_metin* p_egitim_metin_bol_bosluk(const char *s) {
    p_liste_metin *l = p_liste_metin_yeni(8);
    const char *p = s, *kelime = NULL;
    while (*p) {
        const char *onceki = p;
        uint32_t c = p_utf8_sonraki_cp_on(&p);
        if (p_py_bosluk_mu(c)) {
            if (kelime) { p_liste_metin_ekle(l, p_egitim_metin_kopya(kelime, (size_t)(onceki - kelime))); kelime = NULL; }
        } else if (!kelime) kelime = onceki;
    }
    if (kelime) p_liste_metin_ekle(l, p_egitim_metin_kopya(kelime, (size_t)(p - kelime)));
    return l;
}

/* böl(metin, ayraç): str.split(ayraç) — ayraç boş değil */
static p_liste_metin* p_egitim_metin_bol(const char *s, const char *ayrac) {
    p_liste_metin *l = p_liste_metin_yeni(8);
    size_t na = strlen(ayrac);
    const char *p = s;
    for (;;) {
        const char *b = strstr(p, ayrac);
        if (!b) { p_liste_metin_ekle(l, p_egitim_metin_kopya(p, strlen(p))); break; }
        p_liste_metin_ekle(l, p_egitim_metin_kopya(p, (size_t)(b - p)));
        p = b + na;
    }
    return l;
}

/* değiştir(metin, eski, yeni): str.replace — boş 'eski' her kod noktası sınırına 'yeni' ekler */
static const char* p_egitim_metin_degistir(const char *s, const char *eski, const char *yeni) {
    p_metin_yapici m = {0};
    p_my_ekle(&m, "");
    size_t ne = strlen(eski);
    if (ne == 0) {
        const char *p = s;
        p_my_ekle(&m, yeni);
        while (*p) {
            const char *bas = p;
            (void)p_utf8_sonraki_cp_on(&p);
            p_my_ekle(&m, p_egitim_metin_kopya(bas, (size_t)(p - bas)));
            p_my_ekle(&m, yeni);
        }
        return m.veri;
    }
    const char *p = s;
    for (;;) {
        const char *b = strstr(p, eski);
        if (!b) { p_my_ekle(&m, p); break; }
        p_my_ekle(&m, p_egitim_metin_kopya(p, (size_t)(b - p)));
        p_my_ekle(&m, yeni);
        p = b + ne;
    }
    return m.veri;
}

static inline bool p_egitim_metin_baslar(const char *s, const char *on) { return strncmp(s, on, strlen(on)) == 0; }
static inline bool p_egitim_metin_biter(const char *s, const char *son) {
    size_t ns = strlen(s), no = strlen(son);
    return no <= ns && memcmp(s + ns - no, son, no) == 0;
}

/* yuvarla(tam, basamak <= 0): Decimal(x).quantize(1e{-basamak}, ROUND_HALF_UP) */
static int64_t p_egitim_yuvarla_tam(int64_t x, int64_t basamak, int satir, int sutun) {
    if (basamak >= 0) return x;
    int64_t k = -basamak;
    if (k >= 20) return 0;
    if (k == 19) {
        if (x >= 5000000000000000000LL || x <= -5000000000000000000LL) {
            p_egitim_tuzak("Taşma Hatası", "Tam sayı 64 bit sınırını aştı: yuvarla", satir, sutun,
                           "Bu programı yorumlayıcıda çalıştırabilirsin: petek program.bal (orada tam sayılar sınırsızdır)");
        }
        return 0;
    }
    int64_t m = 1;
    for (int64_t i = 0; i < k; i++) m *= 10;
    int64_t q = x / m, r = x % m;
    uint64_t ar = r < 0 ? (uint64_t)(-r) : (uint64_t)r;
    if (ar * 2u >= (uint64_t)m) q += (x < 0 ? -1 : 1);
    int64_t sonuc;
    if (__builtin_mul_overflow(q, m, &sonuc)) {
        p_egitim_tuzak("Taşma Hatası", "Tam sayı 64 bit sınırını aştı: yuvarla", satir, sutun,
                       "Bu programı yorumlayıcıda çalıştırabilirsin: petek program.bal (orada tam sayılar sınırsızdır)");
    }
    return sonuc;
}

/* asal_mı (tam değerli sayı): yerlesik_asal_mi */
static bool p_egitim_asal_mi_tam(int64_t n) {
    if (n < 2) return false;
    if (n == 2) return true;
    if (n % 2 == 0) return false;
    for (int64_t b = 3; b <= n / b; b += 2) if (n % b == 0) return false;
    return true;
}
"""


def c_egitim_baslik(ondalik=True):
    """Eğitim çalışma anı: ortak ön kısım + gerçek sayı arka ucu + ortak son kısım. ondalik=True: libmpdec
    (yorumlayıcıyla birebir); False: double (--hızlı-gerçek ya da gerçek sayı kullanmayan program)."""
    return C_EGITIM_ON + (C_GERCEK_ONDALIK if ondalik else C_GERCEK_DOUBLE) + C_EGITIM_SON



C_SIRALA_GENEL = r"""/* Kararlı dizin sıralaması (birleştirmeli): Python sorted() gibi eşit öğeler özgün sırasını korur;
   ters=doğru'da da (Python reverse=True kararlılığı) */
typedef struct { const void *anahtar; bool ters; int satir; int sutun; } p_sirala_baglam;
typedef int (*p_sirala_kars_fn)(const p_sirala_baglam *b, int64_t x, int64_t y);
static void p_dizin_sirala(int64_t *dizin, int64_t n, p_sirala_kars_fn kars, const p_sirala_baglam *b) {
    int64_t *gecici = (int64_t*)p_egitim_arena_alloc_atomik((size_t)(n > 0 ? n : 1) * sizeof(int64_t));
    int64_t *kaynak = dizin, *hedef = gecici;
    for (int64_t gen = 1; gen < n; gen *= 2) {
        for (int64_t i = 0; i < n; i += 2 * gen) {
            int64_t orta = i + gen < n ? i + gen : n;
            int64_t son = i + 2 * gen < n ? i + 2 * gen : n;
            int64_t a = i, c = orta, k = i;
            while (a < orta && c < son) {
                int s = kars(b, kaynak[c], kaynak[a]);
                if (b->ters) s = -s;
                if (s < 0) hedef[k++] = kaynak[c++]; else hedef[k++] = kaynak[a++];
            }
            while (a < orta) hedef[k++] = kaynak[a++];
            while (c < son) hedef[k++] = kaynak[c++];
        }
        int64_t *t = kaynak; kaynak = hedef; hedef = t;
    }
    if (kaynak != dizin) memcpy(dizin, kaynak, (size_t)n * sizeof(int64_t));
}"""

C_SIRALA_KARS = {
    "tam": "static int p_sirala_kars_tam(const p_sirala_baglam *b, int64_t x, int64_t y) {\n"
           "    const int64_t *k = (const int64_t*)b->anahtar; return k[x] < k[y] ? -1 : (k[x] > k[y] ? 1 : 0);\n}",
    "gercek": "static int p_sirala_kars_gercek(const p_sirala_baglam *b, int64_t x, int64_t y) {\n"
              "    const p_gercek *k = (const p_gercek*)b->anahtar; return p_g_karsilastir(k[x], k[y]);\n}",
    "metin": "static int p_sirala_kars_metin(const p_sirala_baglam *b, int64_t x, int64_t y) {\n"
             "    const char * const *k = (const char * const *)b->anahtar; return p_egitim_metin_karsilastir(k[x], k[y], b->satir, b->sutun);\n}",
    "mantik": "static int p_sirala_kars_mantik(const p_sirala_baglam *b, int64_t x, int64_t y) {\n"
              "    const bool *k = (const bool*)b->anahtar; return (int)k[x] - (int)k[y];\n}",
    "kesir": "static int p_sirala_kars_kesir(const p_sirala_baglam *b, int64_t x, int64_t y) {\n"
             "    const p_kesir *k = (const p_kesir*)b->anahtar; return p_kesir_karsilastir(k[x], k[y]);\n}",
}

C_METIN_HARFLERI = r"""/* list(metin): kod noktalarına bölünmüş metin listesi */
static p_liste_metin* p_egitim_metin_harfleri(const char *s) {
    p_liste_metin *l = p_liste_metin_yeni(8);
    const char *p = s;
    while (*p) {
        const char *bas = p;
        (void)p_utf8_sonraki_cp_on(&p);
        p_liste_metin_ekle(l, p_egitim_metin_kopya(bas, (size_t)(p - bas)));
    }
    return l;
}"""

C_BICIMLE = r"""/* biçimle (yerlesik_bicimle): basamak/genişlik/hizala denetimi ve hizalama; denetim sırası yorumlayıcıyla aynı */
static inline void p_bicimle_basamak_denetle(int64_t b, int satir, int sutun) {
    if (b < 0 || b > 100)
        p_egitim_tuzak("Çalışma Zamanı Hatası", "'biçimle' işlevinde basamak 0 ile 100 arasında bir tam sayı olmalıdır.", satir, sutun, NULL);
}

static const char* p_bicimle(const char *metin, int sayi_mi, int64_t genislik, const char *hizala, int satir, int sutun) {
    if (genislik < 0 || genislik > 1000)
        p_egitim_tuzak("Çalışma Zamanı Hatası", "'biçimle' işlevinde genişlik 0 ile 1000 arasında bir tam sayı olmalıdır.", satir, sutun, NULL);
    int yon = sayi_mi ? 1 : 0;   /* 0 sol, 1 sağ, 2 orta */
    if (hizala) {
        /* kırp + Türkçe küçük harf ('Ğ' -> 'ğ'; 'I' -> 'ı' hiçbir seçeneğe uymaz), sonra "sol" | "sağ" | "sag" | "orta" */
        const char *bas = hizala;
        while (*bas && strchr(" \t\n\r\v\f", *bas)) bas++;
        size_t n = strlen(bas);
        while (n > 0 && strchr(" \t\n\r\v\f", bas[n - 1])) n--;
        char k[16];
        size_t j = 0;
        bool gecerli = n < sizeof(k);
        for (size_t i = 0; gecerli && i < n; i++) {
            unsigned char c = (unsigned char)bas[i];
            if (c == 'I') gecerli = false;
            else if (c >= 'A' && c <= 'Z') k[j++] = (char)(c + 32);
            else if (c == 0xC4 && i + 1 < n && (unsigned char)bas[i + 1] == 0x9E) { k[j++] = (char)0xC4; k[j++] = (char)0x9F; i++; }
            else k[j++] = (char)c;
            if (j >= sizeof(k) - 2) gecerli = false;
        }
        k[gecerli ? j : 0] = '\0';
        if (gecerli && strcmp(k, "sol") == 0) yon = 0;
        else if (gecerli && (strcmp(k, "sağ") == 0 || strcmp(k, "sag") == 0)) yon = 1;
        else if (gecerli && strcmp(k, "orta") == 0) yon = 2;
        else p_egitim_tuzak("Çalışma Zamanı Hatası", "'biçimle' işlevinde hizala \"sol\", \"sağ\" ya da \"orta\" olmalıdır.", satir, sutun, NULL);
    }
    int64_t eksik = genislik - p_egitim_metin_uzunluk(metin);
    if (eksik <= 0) return metin;
    size_t ml = strlen(metin);
    char *r = (char*)p_egitim_arena_alloc_atomik(ml + (size_t)eksik + 1);
    int64_t sol = yon == 0 ? 0 : (yon == 1 ? eksik : eksik / 2);
    memset(r, ' ', (size_t)sol);
    memcpy(r + sol, metin, ml);
    memset(r + sol + ml, ' ', (size_t)(eksik - sol));
    r[ml + (size_t)eksik] = '\0';
    return r;
}
"""

C_HARF_DONUSTUR = r"""typedef struct { uint32_t cp; const char *es; } p_harf_eslem;
static const char* p_harf_es_bul(const p_harf_eslem *t, int64_t n, uint32_t c) {
    int64_t lo = 0, hi = n - 1;
    while (lo <= hi) {
        int64_t orta = lo + (hi - lo) / 2;
        if (t[orta].cp == c) return t[orta].es;
        if (t[orta].cp < c) lo = orta + 1; else hi = orta - 1;
    }
    return NULL;
}
static void p_my_ekle_n(p_metin_yapici *m, const char *s, size_t ls) {
    if (m->uzunluk + ls + 1 > m->kapasite) {
        size_t yeni = m->kapasite ? m->kapasite * 2 : 64;
        while (yeni < m->uzunluk + ls + 1) yeni *= 2;
        char *v = (char*)p_egitim_arena_alloc_atomik(yeni);
        if (m->uzunluk) memcpy(v, m->veri, m->uzunluk);
        m->veri = v;
        m->kapasite = yeni;
    }
    memcpy(m->veri + m->uzunluk, s, ls);
    m->uzunluk += ls;
    m->veri[m->uzunluk] = '\0';
}
/* turkce_buyuk / turkce_kucuk: her kod noktası Python str.upper()/lower() ile (i/ı Türkçe) */
static const char* p_harf_donustur(const char *s, const p_harf_eslem *t, int64_t n) {
    p_metin_yapici m = {0};
    p_my_ekle_n(&m, "", 0);
    const char *p = s;
    while (*p) {
        const char *bas = p;
        uint32_t c = p_utf8_sonraki_cp_on(&p);
        const char *es = p_harf_es_bul(t, n, c);
        if (es) p_my_ekle_n(&m, es, strlen(es)); else p_my_ekle_n(&m, bas, (size_t)(p - bas));
    }
    return m.veri;
}"""

_HARF_TABLOSU_ONBELLEK = {}


def c_harf_tablosu(buyuk):
    """yerlesik.turkce_buyuk / belirtec.turkce_kucuk ile birebir harf eşleme tablosu (çalışan Python'dan)."""
    if buyuk in _HARF_TABLOSU_ONBELLEK:
        return _HARF_TABLOSU_ONBELLEK[buyuk]
    ozel = {"i": "İ", "ı": "I"} if buyuk else {"I": "ı", "İ": "i"}
    girdiler = []
    for cp in range(0x110000):
        if 0xD800 <= cp <= 0xDFFF:
            continue
        c = chr(cp)
        es = ozel.get(c) or (c.upper() if buyuk else c.lower())
        if es != c:
            girdiler.append(f'    {{0x{cp:X}u, "{c_egitim_metin_kacir(es)}"}},')
    ad = "p_harf_buyuk" if buyuk else "p_harf_kucuk"
    kod = (f"static const p_harf_eslem {ad}[] = {{\n" + "\n".join(girdiler) + "\n};\n"
           f"static const char* p_egitim_{'buyuk' if buyuk else 'kucuk'}_harf(const char *s) "
           f"{{ return p_harf_donustur(s, {ad}, {len(girdiler)}); }}")
    _HARF_TABLOSU_ONBELLEK[buyuk] = kod
    return kod


C_EK = r"""/* Aşama 3.1c: ek (yerlesik.yerlesik_ek ile birebir; {x:den} biçimli metin parçası da ek(x, "den") olur) */
static bool p_py_harf_mi(uint32_t c) {   /* str.isalpha */
    if (c < 128) return (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z');
    int64_t lo = 0, hi = (int64_t)(sizeof(p_py_harf_araliklari) / sizeof(p_py_harf_araliklari[0])) - 1;
    while (lo <= hi) {
        int64_t o = lo + (hi - lo) / 2;
        if (c < p_py_harf_araliklari[o].bas) hi = o - 1;
        else if (c > p_py_harf_araliklari[o].son) lo = o + 1;
        else return true;
    }
    return false;
}
static bool p_py_rakam_mi(uint32_t c) {  /* str.isdigit */
    if (c < 128) return c >= '0' && c <= '9';
    int64_t lo = 0, hi = (int64_t)(sizeof(p_py_rakam_araliklari) / sizeof(p_py_rakam_araliklari[0])) - 1;
    while (lo <= hi) {
        int64_t o = lo + (hi - lo) / 2;
        if (c < p_py_rakam_araliklari[o].bas) hi = o - 1;
        else if (c > p_py_rakam_araliklari[o].son) lo = o + 1;
        else return true;
    }
    return false;
}
static int p_py_ondalik_degeri(uint32_t c) {  /* str.isdecimal ise rakam değeri (int() bunları kabul eder), değilse -1 */
    if (c < 128) return (c >= '0' && c <= '9') ? (int)(c - '0') : -1;
    int64_t lo = 0, hi = (int64_t)(sizeof(p_py_ondalik_araliklari) / sizeof(p_py_ondalik_araliklari[0])) - 1;
    while (lo <= hi) {
        int64_t o = lo + (hi - lo) / 2;
        if (c < p_py_ondalik_araliklari[o].bas) hi = o - 1;
        else if (c > p_py_ondalik_araliklari[o].son) lo = o + 1;
        else return (int)(c - p_py_ondalik_araliklari[o].bas);
    }
    return -1;
}
static const char* p_utf8_onceki(const char *bas, const char *p) {
    if (p <= bas) return bas;
    p--;
    while (p > bas && (((unsigned char)*p) & 0xC0) == 0x80) p--;
    return p;
}
static uint32_t p_utf8_cp_oku(const char *p) { return p_utf8_sonraki_cp_on(&p); }
static void p_ek_kirp(const char *s, const char **bas, const char **son) {  /* str.strip() */
    const char *b = s;
    while (*b) {
        const char *q = b;
        if (!p_py_bosluk_mu(p_utf8_sonraki_cp_on(&q))) break;
        b = q;
    }
    const char *e = b + strlen(b);
    while (e > b) {
        const char *o = p_utf8_onceki(b, e);
        if (!p_py_bosluk_mu(p_utf8_cp_oku(o))) break;
        e = o;
    }
    *bas = b;
    *son = e;
}
static bool p_ek_metin_sayi_mi(const char *m) {  /* yerlesik._metin_sayi_mi */
    const char *b, *e;
    p_ek_kirp(m, &b, &e);
    if (b < e && (*b == '+' || *b == '-')) b++;
    if (b == e) return false;
    bool parca_bos = true;
    int noktalar = 0;
    const char *p = b;
    while (p < e) {
        if (*p == '.') {
            if (parca_bos || ++noktalar > 1) return false;
            parca_bos = true;
            p++;
            continue;
        }
        if (!p_py_rakam_mi(p_utf8_sonraki_cp_on(&p))) return false;
        parca_bos = false;
    }
    return !parca_bos;
}
/* Python int(t), t = [b, e): işaret + ondalık rakamlar; geçersizse yorumlayıcıdaki (_ek_tamsayi) iletiyle durur */
static int64_t p_ek_int_rakamlari(const char *b, const char *e, uint8_t **rakam, int satir, int sutun) {
    const char *t = b;
    if (b < e && (*b == '+' || *b == '-')) b++;
    uint8_t *r = (uint8_t*)p_egitim_arena_alloc_atomik((size_t)(e - b) + 1);
    int64_t k = 0;
    const char *p = b;
    bool gecerli = b < e;
    while (gecerli && p < e) {
        int d = p_py_ondalik_degeri(p_utf8_sonraki_cp_on(&p));
        if (d < 0) gecerli = false; else r[k++] = (uint8_t)d;
    }
    if (!gecerli) {
        p_metin_yapici m = {0};
        p_my_ekle(&m, "'");
        p_my_ekle_n(&m, t, (size_t)(e - t));
        p_my_ekle(&m, "' tam sayıya çevrilemez.");
        p_egitim_tuzak("Çalışma Zamanı Hatası", m.veri, satir, sutun, NULL);
    }
    *rakam = r;
    return k;
}
static const char *const P_EK_BIRLER[10] = {"", "bir", "iki", "üç", "dört", "beş", "altı", "yedi", "sekiz", "dokuz"};
static const char *const P_EK_ONLAR[10] = {"", "on", "yirmi", "otuz", "kırk", "elli", "altmış", "yetmiş", "seksen", "doksan"};
static const char *const P_EK_GRUPLAR[6] = {"", "bin", "milyon", "milyar", "trilyon", "katrilyon"};
static const char* p_ek_sayi_son_kelime(const uint8_t *r, int64_t n) {  /* _tamsayi_son_kelimesi(abs(int)) */
    int64_t i0 = 0;
    while (i0 < n && r[i0] == 0) i0++;
    if (i0 == n) return "sıfır";
    if (r[n - 1]) return P_EK_BIRLER[r[n - 1]];
    if (n - 2 >= i0 && r[n - 2]) return P_EK_ONLAR[r[n - 2]];
    if (n - 3 >= i0 && r[n - 3]) return "yüz";
    int64_t idx = 1;
    for (int64_t son = n - 3; son > i0; son -= 3, idx++) {
        int64_t bas = son - 3 < i0 ? i0 : son - 3;
        for (int64_t j = bas; j < son; j++)
            if (r[j]) return idx < 6 ? P_EK_GRUPLAR[idx] : "bin";
    }
    return "sıfır";
}
static bool p_ek_unlu_mu(uint32_t c) {
    return c == 'a' || c == 0x131 || c == 'o' || c == 'u' || c == 0xE2 || c == 0xFB ||
           c == 'e' || c == 'i' || c == 0xF6 || c == 0xFC || c == 0xEE;
}
static bool p_ek_kalin_mi(uint32_t c) { return c == 'a' || c == 0x131 || c == 'o' || c == 'u' || c == 0xE2 || c == 0xFB; }
static bool p_ek_sert_mi(uint32_t c) {
    return c == 'f' || c == 's' || c == 't' || c == 'k' || c == 0xE7 || c == 0x15F || c == 'h' || c == 'p';
}
static bool p_ek_listede(const char *s, const char *const *liste, size_t n) {
    for (size_t i = 0; i < n; i++) if (strcmp(s, liste[i]) == 0) return true;
    return false;
}
/*@EK_TABLOLARI@*/
enum { P_EK_AYRILMA, P_EK_BULUNMA, P_EK_YONELME, P_EK_BELIRTME, P_EK_ILGI, P_EK_VASITA, P_EK_COGUL, P_EK_SIRA, P_EK_ULESTIRME, P_EK_NITELIK, P_EK_YOKLUK };
static const struct { const char *ad; int grup; } P_EK_ADLARI[] = {
    {"den", P_EK_AYRILMA}, {"dan", P_EK_AYRILMA}, {"ten", P_EK_AYRILMA}, {"tan", P_EK_AYRILMA},
    {"de", P_EK_BULUNMA}, {"da", P_EK_BULUNMA}, {"te", P_EK_BULUNMA}, {"ta", P_EK_BULUNMA},
    {"e", P_EK_YONELME}, {"a", P_EK_YONELME}, {"ye", P_EK_YONELME}, {"ya", P_EK_YONELME},
    {"i", P_EK_BELIRTME}, {"ı", P_EK_BELIRTME}, {"u", P_EK_BELIRTME}, {"ü", P_EK_BELIRTME},
    {"yi", P_EK_BELIRTME}, {"yı", P_EK_BELIRTME}, {"yu", P_EK_BELIRTME}, {"yü", P_EK_BELIRTME},
    {"in", P_EK_ILGI}, {"ın", P_EK_ILGI}, {"un", P_EK_ILGI}, {"ün", P_EK_ILGI},
    {"nin", P_EK_ILGI}, {"nın", P_EK_ILGI}, {"nun", P_EK_ILGI}, {"nün", P_EK_ILGI},
    {"le", P_EK_VASITA}, {"la", P_EK_VASITA}, {"yle", P_EK_VASITA}, {"yla", P_EK_VASITA},
    {"ler", P_EK_COGUL}, {"lar", P_EK_COGUL},
    {"inci", P_EK_SIRA}, {"ıncı", P_EK_SIRA}, {"uncu", P_EK_SIRA}, {"üncü", P_EK_SIRA},
    {"nci", P_EK_SIRA}, {"ncı", P_EK_SIRA}, {"ncu", P_EK_SIRA}, {"ncü", P_EK_SIRA},
    {"er", P_EK_ULESTIRME}, {"ar", P_EK_ULESTIRME}, {"şer", P_EK_ULESTIRME}, {"şar", P_EK_ULESTIRME},
    {"ser", P_EK_ULESTIRME}, {"sar", P_EK_ULESTIRME},
    {"li", P_EK_NITELIK}, {"lı", P_EK_NITELIK}, {"lu", P_EK_NITELIK}, {"lü", P_EK_NITELIK},
    {"siz", P_EK_YOKLUK}, {"sız", P_EK_YOKLUK}, {"suz", P_EK_YOKLUK}, {"süz", P_EK_YOKLUK}};
#define P_EK_N(t) (sizeof(t) / sizeof((t)[0]))
static int64_t p_ek_hece_sayisi(const char *k) {
    int64_t n = 0;
    for (const char *p = k; *p;) if (p_ek_unlu_mu(p_utf8_sonraki_cp_on(&p))) n++;
    return n;
}
static bool p_ek_kisaltma_harfi_mi(uint32_t c) {  /* Türk abecesi ve q, w, x (küçük harf) */
    return (c >= 'a' && c <= 'z') || c == 0xE7 || c == 0x11F || c == 0x131 || c == 0xF6 || c == 0x15F || c == 0xFC;
}
static bool p_ek_kisaltma_mi(const char *b, const char *e) {  /* yerlesik._kisaltma_mi: yalnız büyük harfler */
    if (b >= e) return false;
    for (const char *p = b; p < e;) {
        uint32_t c = p_utf8_sonraki_cp_on(&p);
        const char *es = p_harf_es_bul(p_harf_kucuk, (int64_t)P_EK_N(p_harf_kucuk), c);
        if (!es) return false;
        const char *q = es;
        uint32_t k = p_utf8_sonraki_cp_on(&q);
        if (*q != '\0' || k == c || !p_ek_kisaltma_harfi_mi(k)) return false;
    }
    return true;
}
static bool p_ek_harf_harf_okunur_mu(const char *k) {  /* yerlesik._harf_harf_okunur_mu; k küçük harfli kısaltma */
    const char *son_p = p_utf8_onceki(k, k + strlen(k));
    if (p_ek_unlu_mu(p_utf8_cp_oku(son_p))) return false;
    int64_t n = 0;
    bool unlu = false;
    for (const char *p = k; *p;) { if (p_ek_unlu_mu(p_utf8_sonraki_cp_on(&p))) unlu = true; n++; }
    if (n <= 2 || !unlu) return true;
    const char *onceki_p = p_utf8_onceki(k, son_p);
    if (p_ek_unlu_mu(p_utf8_cp_oku(onceki_p))) return false;
    return !p_ek_listede(onceki_p, P_EK_UNSUZ_CIFTLERI, P_EK_N(P_EK_UNSUZ_CIFTLERI));
}
/* yerlesik._yumusar_mi: kelime küçük harfli sözcük; onceki/son ünlü düşmesinden sonraki son iki harf */
static bool p_ek_yumusar_mi(const char *kelime, bool onceki_var, uint32_t onceki, uint32_t son) {
    if (p_ek_listede(kelime, P_EK_YUMUSAYAN_TEK, P_EK_N(P_EK_YUMUSAYAN_TEK))) return true;
    if (p_ek_listede(kelime, P_EK_YUMUSAMAYAN, P_EK_N(P_EK_YUMUSAMAYAN)) || p_ek_hece_sayisi(kelime) < 2) return false;
    size_t L = strlen(kelime);
    if (L >= 4 && (memcmp(kelime + L - 4, "iyet", 4) == 0 || memcmp(kelime + L - 4, "iyat", 4) == 0)) return false;
    if (!onceki_var) return true;
    if (p_ek_sert_mi(onceki)) return false;
    return !(son == 'k' && !p_ek_unlu_mu(onceki) && onceki != 'n');
}
/* deger: sayı/mantık için deger_metinlestir, öteki değerler için str(değer); sayi_kipi: 1 ise sayı (isinstance) */
static const char* p_egitim_ek_kaynakli(const char *deger, int sayi_kipi, const char *kelime_kaynagi, const char *ek_adi, int satir, int sutun) {
    const char *ab, *ae;
    p_ek_kirp(ek_adi, &ab, &ae);
    const char *ek_k = p_egitim_kucuk_harf(p_egitim_metin_kopya(ab, (size_t)(ae - ab)));
    int grup = -1;
    for (size_t i = 0; i < P_EK_N(P_EK_ADLARI); i++)
        if (strcmp(ek_k, P_EK_ADLARI[i].ad) == 0) { grup = P_EK_ADLARI[i].grup; break; }
    if (grup < 0) {
        p_metin_yapici m = {0};
        p_my_ekle(&m, "'");
        p_my_ekle(&m, ek_adi);
        p_my_ekle(&m, "' tanınan bir ek değil.");
        p_egitim_tuzak("Çalışma Zamanı Hatası", m.veri, satir, sutun, "Kullanılabilecek ekler: den, de, e, i, in, le, ler, inci, şer, li, siz");
    }
    bool sayi_mi = sayi_kipi ? true : p_ek_metin_sayi_mi(deger);
    const char *kelime;  /* turkce_kucuk(son kelime) */
    bool kisaltma = false;  /* son kelime yalnız büyük harf: TDK, ABD, NATO */
    const char *sb, *se;
    p_ek_kirp(kelime_kaynagi ? kelime_kaynagi : deger, &sb, &se);
    if (sayi_mi) {
        uint8_t *r;
        int64_t n;
        const char *nokta = (const char*)memchr(sb, '.', (size_t)(se - sb));
        if (nokta) {
            const char *ob = nokta + 1;
            const char *oe = (const char*)memchr(ob, '.', (size_t)(se - ob));
            n = p_ek_int_rakamlari(ob, oe ? oe : se, &r, satir, sutun);
        } else {
            const char *tb = sb;
            while (tb < se && *tb == '+') tb++;
            n = p_ek_int_rakamlari(tb, se, &r, satir, sutun);
        }
        kelime = p_ek_sayi_son_kelime(r, n);
    } else {
        const char *kb = se;
        while (kb > sb) {
            const char *o = p_utf8_onceki(sb, kb);
            if (p_py_bosluk_mu(p_utf8_cp_oku(o))) break;
            kb = o;
        }
        kelime = p_egitim_kucuk_harf(p_egitim_metin_kopya(kb, (size_t)(se - kb)));
        kisaltma = p_ek_kisaltma_mi(kb, se);
    }
    const char *okunus = kelime;
    if (kisaltma && p_ek_harf_harf_okunur_mu(kelime)) {
        /* harf harf okunan kısaltma son harfin adına uyar: TDK -> "te-de-ke" -> TDK'ye */
        const char *h = p_utf8_onceki(kelime, kelime + strlen(kelime));
        uint32_t hc = p_utf8_cp_oku(h);
        if (hc == 'q') okunus = "kü";
        else if (hc == 'w') okunus = "ve";
        else if (hc == 'x') okunus = "iks";
        else { p_metin_yapici ok = {0}; p_my_ekle(&ok, h); p_my_ekle(&ok, "e"); okunus = ok.veri; }
    }
    const char *kb = okunus, *ke = okunus + strlen(okunus);
    uint32_t son_harf = 0, son_unlu = 0;
    bool son_harf_var = false;
    for (const char *p = ke; p > kb;) {
        p = p_utf8_onceki(kb, p);
        uint32_t c = p_utf8_cp_oku(p);
        if (p_py_harf_mi(c)) { son_harf = c; son_harf_var = true; break; }
    }
    if (!son_harf_var && ke > kb) { son_harf = p_utf8_cp_oku(p_utf8_onceki(kb, ke)); son_harf_var = true; }
    for (const char *p = ke; p > kb;) {
        p = p_utf8_onceki(kb, p);
        uint32_t c = p_utf8_cp_oku(p);
        if (p_ek_unlu_mu(c)) { son_unlu = c; break; }
    }
    if (!son_unlu) son_unlu = 'e';
    else if (p_ek_listede(kelime, P_EK_INCE_ALAN, P_EK_N(P_EK_INCE_ALAN)))
        son_unlu = (son_unlu == 'o' || son_unlu == 'u' || son_unlu == 0xFB) ? 0xFC : 'e';
    /* Python'da "" in "aeı..." doğrudur: harfsiz boş kelimede son harf hem ünlü hem sert sayılır */
    bool unlu_mu = !son_harf_var || p_ek_unlu_mu(son_harf);
    bool sert_mi = !son_harf_var || p_ek_sert_mi(son_harf);
    bool kalin = p_ek_kalin_mi(son_unlu);
    const char *dar = (son_unlu == 'a' || son_unlu == 0x131 || son_unlu == 0xE2) ? "ı"
                    : (son_unlu == 'e' || son_unlu == 'i' || son_unlu == 0xEE) ? "i"
                    : (son_unlu == 'o' || son_unlu == 'u' || son_unlu == 0xFB) ? "u" : "ü";
    const char *on = "", *ek = "";
    switch (grup) {
        case P_EK_AYRILMA: ek = sert_mi ? (kalin ? "tan" : "ten") : (kalin ? "dan" : "den"); break;
        case P_EK_BULUNMA: ek = sert_mi ? (kalin ? "ta" : "te") : (kalin ? "da" : "de"); break;
        case P_EK_YONELME: on = unlu_mu ? "y" : ""; ek = kalin ? "a" : "e"; break;
        case P_EK_BELIRTME: on = unlu_mu ? "y" : ""; ek = dar; break;
        case P_EK_ILGI:
            on = unlu_mu ? "n" : "";
            ek = dar[0] == 'i' ? "in" : dar[0] == 'u' ? "un" : strcmp(dar, "ı") == 0 ? "ın" : "ün";
            break;
        case P_EK_VASITA: on = unlu_mu ? "y" : ""; ek = kalin ? "la" : "le"; break;
        case P_EK_COGUL: ek = kalin ? "lar" : "ler"; break;
        case P_EK_SIRA:
            on = unlu_mu ? "nc" : (dar[0] == 'i' ? "inc" : dar[0] == 'u' ? "unc" : strcmp(dar, "ı") == 0 ? "ınc" : "ünc");
            ek = dar;
            break;
        case P_EK_ULESTIRME:
            on = unlu_mu ? "ş" : "";
            ek = kalin ? "ar" : "er";
            break;
        case P_EK_NITELIK:
            on = "l";
            ek = dar;
            break;
        default: /* P_EK_YOKLUK */
            on = "s";
            ek = dar[0] == 'i' ? "iz" : dar[0] == 'u' ? "uz" : strcmp(dar, "ı") == 0 ? "ız" : "üz";
            break;
    }
    bool ozel = false;
    if (deger[0]) {
        uint32_t c0 = p_utf8_cp_oku(deger);
        ozel = p_py_harf_mi(c0) && p_harf_es_bul(p_harf_buyuk, (int64_t)P_EK_N(p_harf_buyuk), c0) == NULL;
    }
    size_t govde_n = strlen(deger);
    const char *yumusak = NULL, *son_kalan = NULL;
    if (!sayi_mi && !ozel && !kisaltma && (grup == P_EK_YONELME || grup == P_EK_BELIRTME || grup == P_EK_ILGI || grup == P_EK_SIRA || grup == P_EK_ULESTIRME) && !unlu_mu
            && deger[0]) {
        const char *son_p = p_utf8_onceki(deger, deger + govde_n);
        uint32_t son_c = p_utf8_cp_oku(son_p);
        const char *es = p_harf_es_bul(p_harf_kucuk, (int64_t)P_EK_N(p_harf_kucuk), son_c);
        bool esit;
        if (es) { const char *q = es; uint32_t c1 = p_utf8_sonraki_cp_on(&q); esit = (*q == '\0' && c1 == son_harf); }
        else esit = son_c == son_harf;
        if (esit) {
            /* govde: kelime; ünlü düşmesinde (isim -> ism-i) sondan ikinci kod noktası atılır */
            const char *k_son = p_utf8_onceki(kelime, kelime + strlen(kelime));
            const char *k_onceki = k_son > kelime ? p_utf8_onceki(kelime, k_son) : NULL;
            const char *dusen = NULL;
            if ((grup == P_EK_YONELME || grup == P_EK_BELIRTME || grup == P_EK_ILGI) && son_p > deger
                    && p_ek_listede(kelime, P_EK_UNLU_DUSUREN, P_EK_N(P_EK_UNLU_DUSUREN))) {
                dusen = p_utf8_onceki(deger, son_p);
                k_onceki = (k_onceki && k_onceki > kelime) ? p_utf8_onceki(kelime, k_onceki) : NULL;
            }
            uint32_t onceki = k_onceki ? p_utf8_cp_oku(k_onceki) : 0;
            if ((son_harf == 'p' || son_harf == 0xE7 || son_harf == 't' || son_harf == 'k')
                    && p_ek_yumusar_mi(kelime, k_onceki != NULL, onceki, son_harf)) {
                if (son_harf == 'k' && onceki == 'n') yumusak = "g";
                else if (son_harf == 'p') yumusak = "b";
                else if (son_harf == 0xE7) yumusak = "c";
                else if (son_harf == 't') yumusak = "d";
                else yumusak = "ğ";
            }
            if (dusen) { govde_n = (size_t)(dusen - deger); if (!yumusak) son_kalan = son_p; }
            else if (yumusak) govde_n = (size_t)(son_p - deger);
        }
    }
    /* özel adlarda yapım ekleri ve çokluk eki kesmesiz (Ankaralı, Ahmetler); sayı ve kısaltmada hep kesme */
    bool yapim_kesmesiz = (grup == P_EK_ULESTIRME || grup == P_EK_NITELIK || grup == P_EK_YOKLUK || grup == P_EK_COGUL);
    p_metin_yapici m = {0};
    p_my_ekle_n(&m, deger, govde_n);
    if (son_kalan) p_my_ekle(&m, son_kalan);
    if (yumusak) p_my_ekle(&m, yumusak);
    if (sayi_mi || kisaltma || (ozel && !yapim_kesmesiz)) p_my_ekle(&m, "'");
    p_my_ekle(&m, on);
    p_my_ekle(&m, ek);
    return m.veri;
}

static inline const char* p_egitim_ek(const char *deger, int sayi_kipi, const char *ek_adi, int satir, int sutun) {
    return p_egitim_ek_kaynakli(deger, sayi_kipi, NULL, ek_adi, satir, sutun);
}"""

C_DILIM = r"""/* Aşama 3.2a: dilimleme (calisma.dilim: Python dilimi l[a:b:k], yarı açık, 0 tabanlı;
   kırpma CPython PySlice_Unpack + PySlice_AdjustIndices ile birebir) */
typedef struct { int64_t bas, adim, sayi; } p_dilim_plani;
static p_dilim_plani p_dilim_plani_kur(bool bv, int64_t bas, bool tv, int64_t bit, bool av, int64_t adim, int64_t uzunluk) {
    int64_t k = av ? adim : 1;
    if (k < -INT64_MAX) k = -INT64_MAX;
    int64_t s = bv ? bas : (k < 0 ? INT64_MAX : 0);
    int64_t e = tv ? bit : (k < 0 ? INT64_MIN : INT64_MAX);
    if (s < 0) { s += uzunluk; if (s < 0) s = k < 0 ? -1 : 0; }
    else if (s >= uzunluk) s = k < 0 ? uzunluk - 1 : uzunluk;
    if (e < 0) { e += uzunluk; if (e < 0) e = k < 0 ? -1 : 0; }
    else if (e >= uzunluk) e = k < 0 ? uzunluk - 1 : uzunluk;
    int64_t n = 0;
    if (k < 0) { if (e < s) n = (s - e - 1) / (-k) + 1; }
    else if (s < e) n = (e - s - 1) / k + 1;
    p_dilim_plani p = { s, k, n };
    return p;
}
static const char* p_egitim_metin_dilim(const char *s, bool bv, int64_t b, bool tv, int64_t t, bool av, int64_t a) {
    p_mko_girdi gecici;
    const p_mko_girdi *g = p_mko_bul(s, &gecici);   /* uzun metinde dilim her seferinde baştan saymasın */
    p_dilim_plani pl = p_dilim_plani_kur(bv, b, tv, t, av, a, g->uzunluk);
    p_metin_yapici m = {0};
    p_my_ekle_n(&m, "", 0);
    if (pl.adim == 1) {
        if (pl.sayi > 0) {
            const char *ilk = p_mko_adres(g, pl.bas);
            p_my_ekle_n(&m, ilk, (size_t)(p_mko_adres(g, pl.bas + pl.sayi) - ilk));
        }
        return m.veri;
    }
    for (int64_t j = 0; j < pl.sayi; j++) {
        const char *h = p_mko_adres(g, pl.bas + j * pl.adim);
        size_t n = 1;
        while ((h[n] & 0xC0) == 0x80) n++;
        p_my_ekle_n(&m, h, n);
    }
    return m.veri;
}"""

C_SAYI_YAZ_TAM = r"""/* Aşama 3.4: sayı_yaz / sayı_okunuşu (calisma.sayiyi_yaziya_cevir ile birebir) */
static const char *const P_SY_BIRLER[10] = {"", "bir", "iki", "üç", "dört", "beş", "altı", "yedi", "sekiz", "dokuz"};
static const char *const P_SY_ONLAR[10] = {"", "on", "yirmi", "otuz", "kırk", "elli", "altmış", "yetmiş", "seksen", "doksan"};
static const char *const P_SY_OLCEKLER[7] = {"", "bin", "milyon", "milyar", "trilyon", "katrilyon", "kentilyon"};

static inline void p_sy_uclu_ekle(p_metin_yapici *m, int n) {
    int y = n / 100, o = (n / 10) % 10, b = n % 10;
    bool ilk = true;
    if (y == 1) { p_my_ekle(m, "yüz"); ilk = false; }
    else if (y > 1) { p_my_ekle(m, P_SY_BIRLER[y]); p_my_ekle(m, " yüz"); ilk = false; }
    if (o > 0) { if (!ilk) p_my_ekle(m, " "); p_my_ekle(m, P_SY_ONLAR[o]); ilk = false; }
    if (b > 0) { if (!ilk) p_my_ekle(m, " "); p_my_ekle(m, P_SY_BIRLER[b]); }
}

static inline void p_sy_u128_pozitif_ekle(p_metin_yapici *m, unsigned __int128 n, int satir, int sutun) {
    if (n == 0) { p_my_ekle(m, "sıfır"); return; }
    int gruplar[7];
    int idx = 0;
    unsigned __int128 temp = n;
    while (temp > 0) {
        if (idx >= 7) {
            p_egitim_tuzak("Çalışma Zamanı Hatası", "Sayı okunuşu için basamak sınırı aşıldı.", satir, sutun, NULL);
        }
        gruplar[idx++] = (int)(temp % 1000u);
        temp /= 1000u;
    }
    bool ilk = true;
    for (int i = idx - 1; i >= 0; i--) {
        int k = gruplar[i];
        if (k == 0) continue;
        if (!ilk) p_my_ekle(m, " ");
        ilk = false;
        if (i == 1 && k == 1) {
            p_my_ekle(m, "bin");
        } else {
            p_sy_uclu_ekle(m, k);
            if (i > 0) { p_my_ekle(m, " "); p_my_ekle(m, P_SY_OLCEKLER[i]); }
        }
    }
}

static inline const char* p_sy_u128_yaziya(unsigned __int128 mag, bool neg, int satir, int sutun) {
    if (mag == 0) return "sıfır";
    p_metin_yapici m = {0};
    if (neg) p_my_ekle(&m, "eksi ");
    p_sy_u128_pozitif_ekle(&m, mag, satir, sutun);
    return m.veri;
}

static inline const char* p_egitim_sayi_yaz_tam(int64_t v, int satir, int sutun) {
    if (v == 0) return "sıfır";
    bool neg = v < 0;
    uint64_t mag = neg ? ((uint64_t)(-(v + 1)) + 1ULL) : (uint64_t)v;
    return p_sy_u128_yaziya((unsigned __int128)mag, neg, satir, sutun);
}"""

C_SAYI_YAZ_KESIR = r"""/* sayı_yaz(kesir): calisma.sayiyi_yaziya_cevir (3/4 -> "dörtte üç": payda + bulunma eki, sonra pay) */
static const char* p_egitim_sayi_yaz_kesir(p_kesir a, int satir, int sutun) {
    if (a.q <= 1) return p_egitim_sayi_yaz_tam(a.p, satir, sutun);
    p_metin_yapici pm = {0};
    p_sy_u128_pozitif_ekle(&pm, (unsigned __int128)a.q, satir, sutun);
    const char *payda = pm.veri, *son = strrchr(payda, ' ');
    son = son ? son + 1 : payda;
    const char *bit = son + strlen(son);
    uint32_t son_harf = p_utf8_cp_oku(p_utf8_onceki(son, bit)), unlu = 'e';
    for (const char *x = bit; x > son;) {
        x = p_utf8_onceki(son, x);
        uint32_t c = p_utf8_cp_oku(x);
        if (c == 'a' || c == 'e' || c == 0x131 || c == 'i' || c == 'o' || c == 0xF6 || c == 'u' || c == 0xFC) { unlu = c; break; }
    }
    bool sert = son_harf == 'f' || son_harf == 's' || son_harf == 't' || son_harf == 'k' || son_harf == 0xE7
                || son_harf == 0x15F || son_harf == 'h' || son_harf == 'p';
    bool kalin = unlu == 'a' || unlu == 0x131 || unlu == 'o' || unlu == 'u';
    p_metin_yapici m = {0};
    if (a.p < 0) p_my_ekle(&m, "eksi ");
    p_my_ekle(&m, payda);
    p_my_ekle(&m, sert ? (kalin ? "ta" : "te") : (kalin ? "da" : "de"));
    p_my_ekle(&m, " ");
    p_sy_u128_pozitif_ekle(&m, a.p < 0 ? (unsigned __int128)(-(__int128)a.p) : (unsigned __int128)a.p, satir, sutun);
    return m.veri;
}"""

C_SAYI_YAZ_ONDALIK = r"""static const char *const P_SY_KESIR_OLCEK[16] = {
    "", "onda", "yüzde", "binde", "on binde", "yüz binde",
    "milyonda", "on milyonda", "yüz milyonda",
    "milyarda", "on milyarda", "yüz milyarda",
    "trilyonda", "on trilyonda", "yüz trilyonda", "katrilyonda"
};

static inline const char* p_sy_ondalik_metin(const char *ms, bool neg, int satir, int sutun) {
    const char *nokta = strchr(ms, '.');
    if (!nokta) {
        size_t tl = strlen(ms);
        if (tl > 21) p_egitim_tuzak("Çalışma Zamanı Hatası", "Sayı okunuşu için basamak sınırı aşıldı.", satir, sutun, NULL);
        unsigned __int128 tam_v = 0;
        for (size_t i = 0; i < tl; i++) tam_v = tam_v * 10u + (unsigned)(ms[i] - '0');
        return p_sy_u128_yaziya(tam_v, neg, satir, sutun);
    }
    size_t tl = (size_t)(nokta - ms);
    const char *ks = nokta + 1;
    size_t kl = strlen(ks);
    while (kl > 0 && ks[kl - 1] == '0') kl--;
    if (kl == 0) {
        if (tl > 21) p_egitim_tuzak("Çalışma Zamanı Hatası", "Sayı okunuşu için basamak sınırı aşıldı.", satir, sutun, NULL);
        unsigned __int128 tam_v = 0;
        for (size_t i = 0; i < tl; i++) tam_v = tam_v * 10u + (unsigned)(ms[i] - '0');
        return p_sy_u128_yaziya(tam_v, neg, satir, sutun);
    }
    if (kl > 15) {
        p_egitim_tuzak("Çalışma Zamanı Hatası", "Ondalık basamak sayısı okunuş sınırını aşıyor.", satir, sutun, NULL);
    }
    if (tl > 21) {
        p_egitim_tuzak("Çalışma Zamanı Hatası", "Sayı okunuşu için basamak sınırı aşıldı.", satir, sutun, NULL);
    }
    unsigned __int128 tam_v = 0, kesir_v = 0;
    for (size_t i = 0; i < tl; i++) tam_v = tam_v * 10u + (unsigned)(ms[i] - '0');
    for (size_t i = 0; i < kl; i++) kesir_v = kesir_v * 10u + (unsigned)(ks[i] - '0');
    p_metin_yapici m = {0};
    if (neg) p_my_ekle(&m, "eksi ");
    p_sy_u128_pozitif_ekle(&m, tam_v, satir, sutun);
    p_my_ekle(&m, " tam ");
    p_my_ekle(&m, P_SY_KESIR_OLCEK[kl]);
    p_my_ekle(&m, " ");
    p_sy_u128_pozitif_ekle(&m, kesir_v, satir, sutun);
    return m.veri;
}"""

C_SAYI_YAZ_GERCEK_ONDALIK = r"""static inline const char* p_egitim_sayi_yaz_gercek(p_sayi a, int satir, int sutun) {
    if (a.tur == 0) return p_egitim_sayi_yaz_tam(a.t, satir, sutun);
    if (a.tur == 2) {
        if (a.k[0] == 0 && a.k[1] == 0) return "sıfır";
        if (a.k[1] >= 100ULL) {
            p_egitim_tuzak("Çalışma Zamanı Hatası", "Sayı okunuşu için basamak sınırı aşıldı.", satir, sutun, NULL);
        }
        unsigned __int128 mag = (unsigned __int128)a.k[1] * (unsigned __int128)10000000000000000000ULL + (unsigned __int128)a.k[0];
        return p_sy_u128_yaziya(mag, a.isaret != 0, satir, sutun);
    }
    p_mpd_hazirla();
    P_MPD(x);
    p_sayi_mpd(&a, &x);
    if (mpd_isspecial(&x)) {
        p_mpd_birak(&x);
        p_egitim_tuzak("Çalışma Zamanı Hatası", "Geçersiz sayı değeri metne dönüştürülemez.", satir, sutun, NULL);
    }
    if (mpd_iszero(&x)) { p_mpd_birak(&x); return "sıfır"; }
    bool neg = mpd_isnegative(&x);
    if (mpd_isinteger(&x)) {
        if (x.digits + x.exp > 21) {
            p_mpd_birak(&x);
            p_egitim_tuzak("Çalışma Zamanı Hatası", "Sayı okunuşu için basamak sınırı aşıldı.", satir, sutun, NULL);
        }
        P_MPD(r);
        uint32_t st = 0;
        mpd_qrescale(&r, &x, 0, &p_mpd_tam, &st);
        p_mpd_birak(&x);
        if ((st & P_MPD_HATA_MASKESI) || r.len > 2 || (r.len == 2 && r.data[1] >= 100ULL)) {
            p_mpd_birak(&r);
            p_egitim_tuzak("Çalışma Zamanı Hatası", "Sayı okunuşu için basamak sınırı aşıldı.", satir, sutun, NULL);
        }
        unsigned __int128 mag = (unsigned __int128)(r.len > 1 ? r.data[1] : 0ULL) * (unsigned __int128)10000000000000000000ULL + (unsigned __int128)r.data[0];
        p_mpd_birak(&r);
        return p_sy_u128_yaziya(mag, neg, satir, sutun);
    }
    p_mpd_birak(&x);
    p_sayi abs_a = a;
    abs_a.isaret = 0;
    char buf[64];
    const char *ms = p_g_metinlestir(abs_a, buf, sizeof(buf));
    return p_sy_ondalik_metin(ms, neg, satir, sutun);
}"""

C_SAYI_YAZ_GERCEK_DOUBLE = r"""static inline const char* p_egitim_sayi_yaz_gercek(p_gercek val, int satir, int sutun) {
    if (isnan(val) || isinf(val)) {
        p_egitim_tuzak("Çalışma Zamanı Hatası", "Geçersiz sayı değeri metne dönüştürülemez.", satir, sutun, NULL);
    }
    if (val == 0.0) return "sıfır";
    bool neg = val < 0.0;
    double av = fabs(val);
    if (av == floor(av)) {
        if (av >= 1e21) {
            p_egitim_tuzak("Çalışma Zamanı Hatası", "Sayı okunuşu için basamak sınırı aşıldı.", satir, sutun, NULL);
        }
        return p_sy_u128_yaziya((unsigned __int128)av, neg, satir, sutun);
    }
    char buf[64];
    const char *ms = p_g_metinlestir(av, buf, sizeof(buf));
    return p_sy_ondalik_metin(ms, neg, satir, sutun);
}"""

C_DOSYA = r"""/* Aşama 3.4: Dosya yerleşikleri (dosya_oku, dosya_yaz, dosya_ekle, dosya_var_mı, dosya_sil) */
#include <errno.h>
#include <sys/stat.h>

/* "'yol' <eylem>: <açıklama>." — yorumlayıcıdaki hata.dosya_hatasi ile aynı kalıp ve aynı errno tablosu */
static inline P_NORETURN void p_dosya_hata(const char *eylem, int err, const char *yol, int satir, int sutun) {
    const char *ipucu = NULL;
    const char *ac = p_sistem_hatasi_aciklamasi(err, &ipucu);
    char kod_metni[48];
    if (!ac) {
        snprintf(kod_metni, sizeof(kod_metni), "sistem hatası (kod %d)", err);
        ac = kod_metni;
    }
    const char *y = yol ? yol : "";
    size_t ml = strlen(eylem) + strlen(ac) + strlen(y) + 16;
    char *msg = (char*)p_egitim_arena_alloc_atomik(ml);
    snprintf(msg, ml, "'%s' %s: %s.", y, eylem, ac);
    p_egitim_tuzak("Çalışma Zamanı Hatası", msg, satir, sutun, ipucu);
}

/* Python'un katı UTF-8 çözücüsüyle aynı geçerlilik kuralı (fazla uzun kodlama, vekil ve U+10FFFF üstü geçersiz) */
static inline bool p_utf8_gecerli_mi(const unsigned char *s, size_t n) {
    size_t i = 0;
    while (i < n) {
        unsigned char c = s[i];
        if (c < 0x80u) { i++; continue; }
        size_t k;
        uint32_t cp;
        if (c >= 0xC2u && c <= 0xDFu) { k = 1; cp = c & 0x1Fu; }
        else if (c >= 0xE0u && c <= 0xEFu) { k = 2; cp = c & 0x0Fu; }
        else if (c >= 0xF0u && c <= 0xF4u) { k = 3; cp = c & 0x07u; }
        else return false;
        if (n - i <= k) return false;
        for (size_t j = 1; j <= k; j++) {
            unsigned char d = s[i + j];
            if ((d & 0xC0u) != 0x80u) return false;
            cp = (cp << 6) | (uint32_t)(d & 0x3Fu);
        }
        if (k == 2 && (cp < 0x800u || (cp >= 0xD800u && cp <= 0xDFFFu))) return false;
        if (k == 3 && (cp < 0x10000u || cp > 0x10FFFFu)) return false;
        i += k + 1;
    }
    return true;
}

/* Dosyayı UTF-8 olarak okur. cevir: evrensel satır sonu ("\r\n" ve "\r" -> "\n"); değilse ham (open(newline="")).
   *uz_cik: bayt uzunluğu (ham kipte NUL içerebilir); utf8_ipucu: UTF-8 değilse ipucu (NULL: varsayılan). */
static const char* p_dosya_oku_ic(const char *yol, size_t *uz_cik, bool cevir, const char *utf8_ipucu, int satir, int sutun) {
    const char *y = yol ? yol : "";
    struct stat st;
    bool st_ok = (stat(y, &st) == 0);
    if (st_ok && S_ISDIR(st.st_mode)) {
        p_dosya_hata("dosyası okunamadı", EISDIR, y, satir, sutun);
    }
    FILE *f = fopen(y, "rb");
    if (!f) {
        int err = errno;
        if (err == ENOENT) {
            size_t ml = strlen(y) + 64;
            char *msg = (char*)p_egitim_arena_alloc_atomik(ml);
            snprintf(msg, ml, "'%s' dosyası bulunamadı.", y);
            p_egitim_tuzak("Çalışma Zamanı Hatası", msg, satir, sutun, "Dosya yolunun ve adının doğruluğunu kontrol et.");
        }
        p_dosya_hata("dosyası okunamadı", err, y, satir, sutun);
    }
    size_t kap = 4096;
    if (st_ok && st.st_size > 0 && (uint64_t)st.st_size < (uint64_t)(64 * 1024 * 1024)) {
        kap = (size_t)st.st_size + 2;
    }
    char *buf = (char*)p_egitim_arena_alloc_atomik(kap);
    size_t uz = 0;
    for (;;) {
        if (uz + 1 >= kap) {
            size_t yeni_kap = kap * 2;
            char *yeni = (char*)p_egitim_arena_alloc_atomik(yeni_kap);
            if (uz > 0) memcpy(yeni, buf, uz);
            buf = yeni;
            kap = yeni_kap;
        }
        size_t ok = fread(buf + uz, 1, kap - uz - 1, f);
        uz += ok;
        if (ferror(f)) {
            int err = errno;
            fclose(f);
            p_dosya_hata("dosyası okunamadı", err, y, satir, sutun);
        }
        if (feof(f) || ok == 0) break;
    }
    fclose(f);
    if (!p_utf8_gecerli_mi((const unsigned char*)buf, uz)) {
        size_t ml = strlen(y) + 96;
        char *msg = (char*)p_egitim_arena_alloc_atomik(ml);
        snprintf(msg, ml, "'%s' dosyası okunamadı: " P_UTF8_DEGIL_ACIKLAMASI ".", y);
        p_egitim_tuzak("Çalışma Zamanı Hatası", msg, satir, sutun, utf8_ipucu ? utf8_ipucu : P_UTF8_DEGIL_IPUCU);
    }
    if (!cevir) {
        buf[uz] = '\0';
        *uz_cik = uz;
        return buf;
    }
    size_t w = 0;
    for (size_t r = 0; r < uz; r++) {
        if (buf[r] == '\r') {
            buf[w++] = '\n';
            if (r + 1 < uz && buf[r + 1] == '\n') r++;
        } else {
            buf[w++] = buf[r];
        }
    }
    buf[w] = '\0';
    *uz_cik = w;
    return buf;
}

static inline const char* p_egitim_dosya_oku(const char *yol, int satir, int sutun) {
    size_t n;
    return p_dosya_oku_ic(yol, &n, true, NULL, satir, sutun);
}

static inline bool p_egitim_dosya_yaz(const char *yol, const char *icerik, bool ekle, int satir, int sutun) {
    const char *y = yol ? yol : "";
    const char *ic = icerik ? icerik : "";
    const char *onek = ekle ? "dosyasına ekleme yapılamadı" : "dosyasına yazılamadı";
    FILE *f = fopen(y, ekle ? "ab" : "wb");
    if (!f) {
        p_dosya_hata(onek, errno, y, satir, sutun);
    }
    size_t n = strlen(ic);
    if (n > 0 && fwrite(ic, 1, n, f) != n) {
        int err = errno;
        fclose(f);
        p_dosya_hata(onek, err, y, satir, sutun);
    }
    if (fclose(f) != 0) {
        p_dosya_hata(onek, errno, y, satir, sutun);
    }
    return true;
}

static inline bool p_egitim_dosya_var_mi(const char *yol) {
    if (!yol || !yol[0]) return false;
    struct stat st;
    return stat(yol, &st) == 0;
}

static inline bool p_egitim_dosya_sil(const char *yol, int satir, int sutun) {
    const char *y = yol ? yol : "";
    struct stat st;
    if (stat(y, &st) != 0) return false;
    if (S_ISDIR(st.st_mode)) {
        p_dosya_hata("dosyası silinemedi", EISDIR, y, satir, sutun);
    }
    if (remove(y) != 0) {
        p_dosya_hata("dosyası silinemedi", errno, y, satir, sutun);
    }
    return true;
}"""


def uretim_hatasi_iletisi(e):
    """Kod üretimi sırasında beklenmeyen Python istisnası için Türkçe ileti."""
    if isinstance(e, RecursionError):
        return "Program derlenemedi: ifade çok uzun ya da kod derleyici için çok derin iç içe. Yorumlayıcıyla çalıştırabilirsin: petek program.bal"
    return istisna_turkce(e)


def c_sistem_hatasi_kodu():
    """hata.ERRNO_ACIKLAMALARI'ndan C karşılığı: yorumlayıcı ve derlenmiş program aynı Türkçe dosya iletisini verir."""
    from petek.hata import ERRNO_ACIKLAMALARI, UTF8_DEGIL_ACIKLAMASI, UTF8_DEGIL_IPUCU
    satirlar = [
        f'#define P_UTF8_DEGIL_ACIKLAMASI "{c_egitim_metin_kacir(UTF8_DEGIL_ACIKLAMASI)}"',
        f'#define P_UTF8_DEGIL_IPUCU "{c_egitim_metin_kacir(UTF8_DEGIL_IPUCU)}"',
        "static inline const char *p_sistem_hatasi_aciklamasi(int e, const char **ipucu) {",
        "    *ipucu = NULL;",
    ]
    for ad, aciklama, ipucu in ERRNO_ACIKLAMALARI:
        ip = f'"{c_egitim_metin_kacir(ipucu)}"' if ipucu else "NULL"
        satirlar += [f"#ifdef {ad}",
                     f'    if (e == {ad}) {{ *ipucu = {ip}; return "{c_egitim_metin_kacir(aciklama)}"; }}',
                     "#endif"]
    satirlar += ["    return NULL;", "}", ""]
    return "\n".join(satirlar)


C_DOSYA = C_DOSYA.replace("#include <sys/stat.h>\n", "#include <sys/stat.h>\n" + c_sistem_hatasi_kodu(), 1)

C_DOSYA_IKILI = r"""/* Sistem yerleşikleri: ikili dosya (dosya_bayt_oku, dosya_bayt_yaz, bayttan_metin) */
static p_liste_tam* p_egitim_dosya_bayt_oku(const char *yol, int satir, int sutun) {
    const char *y = yol ? yol : "";
    struct stat st;
    bool st_ok = (stat(y, &st) == 0);
    if (st_ok && S_ISDIR(st.st_mode)) {
        p_dosya_hata("dosyası okunamadı", EISDIR, y, satir, sutun);
    }
    FILE *f = fopen(y, "rb");
    if (!f) {
        int err = errno;
        if (err == ENOENT) {
            size_t ml = strlen(y) + 64;
            char *msg = (char*)p_egitim_arena_alloc_atomik(ml);
            snprintf(msg, ml, "'%s' dosyası bulunamadı.", y);
            p_egitim_tuzak("Çalışma Zamanı Hatası", msg, satir, sutun, "Dosya yolunun ve adının doğruluğunu kontrol et.");
        }
        p_dosya_hata("dosyası okunamadı", err, y, satir, sutun);
    }
    size_t kap = 4096;
    if (st_ok && st.st_size > 0 && (uint64_t)st.st_size < (uint64_t)(256 * 1024 * 1024)) {
        kap = (size_t)st.st_size + 1;
    }
    unsigned char *buf = (unsigned char*)p_egitim_arena_alloc_atomik(kap);
    size_t uz = 0;
    for (;;) {
        if (uz >= kap) {
            size_t yeni_kap = kap * 2;
            unsigned char *yeni = (unsigned char*)p_egitim_arena_alloc_atomik(yeni_kap);
            if (uz > 0) memcpy(yeni, buf, uz);
            buf = yeni;
            kap = yeni_kap;
        }
        size_t ok = fread(buf + uz, 1, kap - uz, f);
        uz += ok;
        if (ferror(f)) {
            int err = errno;
            fclose(f);
            p_dosya_hata("dosyası okunamadı", err, y, satir, sutun);
        }
        if (feof(f) || ok == 0) break;
    }
    fclose(f);
    p_liste_tam *r = p_liste_tam_yeni((int64_t)uz > 0 ? (int64_t)uz : 1);
    for (size_t i = 0; i < uz; i++) {
        r->elemanlar[i] = (int64_t)buf[i];
    }
    r->uzunluk = (int64_t)uz;
    return r;
}

static unsigned char* p_bayt_listesinden_tam(p_liste_tam *l, size_t *uz_cik, int satir, int sutun) {
    int64_t n = l ? l->uzunluk : 0;
    unsigned char *buf = (unsigned char*)p_egitim_arena_alloc_atomik((size_t)n + 1);
    for (int64_t i = 0; i < n; i++) {
        int64_t v = l->elemanlar[i];
        if (v < 0 || v > 255) {
            p_egitim_tuzak("Çalışma Zamanı Hatası", "Bayt değeri 0 ile 255 arasında bir tam sayı olmalıdır.", satir, sutun, NULL);
        }
        buf[i] = (unsigned char)v;
    }
    buf[n] = 0;
    *uz_cik = (size_t)n;
    return buf;
}

static bool p_egitim_dosya_bayt_yaz_ham(const char *yol, const unsigned char *buf, size_t uz, int satir, int sutun) {
    const char *y = yol ? yol : "";
    FILE *f = fopen(y, "wb");
    if (!f) p_dosya_hata("dosyasına yazılamadı", errno, y, satir, sutun);
    if (uz > 0 && fwrite(buf, 1, uz, f) != uz) {
        int err = errno;
        fclose(f);
        p_dosya_hata("dosyasına yazılamadı", err, y, satir, sutun);
    }
    if (fclose(f) != 0) p_dosya_hata("dosyasına yazılamadı", errno, y, satir, sutun);
    return true;
}

static bool p_egitim_dosya_bayt_yaz(const char *yol, p_liste_tam *l, int satir, int sutun) {
    size_t uz = 0;
    unsigned char *buf = p_bayt_listesinden_tam(l, &uz, satir, sutun);
    return p_egitim_dosya_bayt_yaz_ham(yol, buf, uz, satir, sutun);
}

static const char* p_egitim_bayttan_metin_ham(const unsigned char *buf, size_t uz, int satir, int sutun) {
    if (!p_utf8_gecerli_mi(buf, uz)) {
        p_egitim_tuzak("Çalışma Zamanı Hatası", "Geçersiz UTF-8 bayt dizisi.", satir, sutun, NULL);
    }
    char *s = (char*)p_egitim_arena_alloc_atomik(uz + 1);
    if (uz > 0) memcpy(s, buf, uz);
    s[uz] = '\0';
    return s;
}

static const char* p_egitim_bayttan_metin(p_liste_tam *l, int satir, int sutun) {
    size_t uz = 0;
    unsigned char *buf = p_bayt_listesinden_tam(l, &uz, satir, sutun);
    return p_egitim_bayttan_metin_ham(buf, uz, satir, sutun);
}"""

C_KLASOR = r"""/* Sistem yerleşikleri: klasör ve dosya kopyalama/taşıma */
#include <dirent.h>

static int p_klasor_str_kars(const void *a, const void *b) {
    const char *sa = *(const char *const *)a;
    const char *sb = *(const char *const *)b;
    return strcmp(sa, sb);
}

static p_liste_metin* p_egitim_klasor_listele(const char *yol, int satir, int sutun) {
    const char *y = yol ? yol : "";
    DIR *d = opendir(y);
    if (!d) {
        int err = errno;
        if (err == ENOENT) {
            size_t ml = strlen(y) + 64;
            char *msg = (char*)p_egitim_arena_alloc_atomik(ml);
            snprintf(msg, ml, "'%s' klasörü bulunamadı.", y);
            p_egitim_tuzak("Çalışma Zamanı Hatası", msg, satir, sutun, "Klasör yolunun ve adının doğruluğunu kontrol et.");
        }
        p_dosya_hata("klasörü listelenemedi", err, y, satir, sutun);
    }
    p_liste_metin *r = p_liste_metin_yeni(16);
    struct dirent *ent;
    while ((ent = readdir(d)) != NULL) {
        if (strcmp(ent->d_name, ".") == 0 || strcmp(ent->d_name, "..") == 0) continue;
        size_t n = strlen(ent->d_name);
        char *ad = (char*)p_egitim_arena_alloc_atomik(n + 1);
        memcpy(ad, ent->d_name, n + 1);
        p_liste_metin_ekle(r, ad);
    }
    closedir(d);
    if (r->uzunluk > 1) {
        qsort(r->elemanlar, (size_t)r->uzunluk, sizeof(const char*), p_klasor_str_kars);
    }
    return r;
}

static bool p_egitim_klasor_olustur(const char *yol, int satir, int sutun) {
    if (!yol || !yol[0]) {
        p_egitim_tuzak("Çalışma Zamanı Hatası", "Klasör yolu boş olamaz.", satir, sutun, NULL);
    }
    struct stat st;
    if (stat(yol, &st) == 0) {
        if (S_ISDIR(st.st_mode)) return true;
        p_dosya_hata("klasörü oluşturulamadı", EEXIST, yol, satir, sutun);
    }
    size_t n = strlen(yol);
    char *buf = (char*)p_egitim_arena_alloc_atomik(n + 1);
    memcpy(buf, yol, n + 1);
    while (n > 1 && buf[n - 1] == '/') {
        buf[--n] = '\0';
    }
    for (size_t i = 1; i < n; i++) {
        if (buf[i] == '/') {
            buf[i] = '\0';
            if (mkdir(buf, 0777) != 0) {
                int err = errno;
                if (err != EEXIST || stat(buf, &st) != 0 || !S_ISDIR(st.st_mode)) {
                    p_dosya_hata("klasörü oluşturulamadı", err, yol, satir, sutun);
                }
            }
            buf[i] = '/';
        }
    }
    if (mkdir(buf, 0777) != 0) {
        int err = errno;
        if (err != EEXIST || stat(buf, &st) != 0 || !S_ISDIR(st.st_mode)) {
            p_dosya_hata("klasörü oluşturulamadı", err, yol, satir, sutun);
        }
    }
    return true;
}

static bool p_egitim_dosya_kopyala(const char *kaynak, const char *hedef, int satir, int sutun) {
    const char *k = kaynak ? kaynak : "";
    const char *h = hedef ? hedef : "";
    struct stat st;
    if (stat(k, &st) != 0) p_dosya_hata("dosyası kopyalanamadı", errno, k, satir, sutun);
    if (S_ISDIR(st.st_mode)) p_dosya_hata("dosyası kopyalanamadı", EISDIR, k, satir, sutun);
    FILE *kf = fopen(k, "rb");
    if (!kf) p_dosya_hata("dosyası kopyalanamadı", errno, k, satir, sutun);
    FILE *hf = fopen(h, "wb");
    if (!hf) {
        int err = errno;
        fclose(kf);
        p_dosya_hata("dosyası kopyalanamadı", err, h, satir, sutun);
    }
    unsigned char buf[65536];
    for (;;) {
        size_t ok = fread(buf, 1, sizeof(buf), kf);
        if (ok > 0 && fwrite(buf, 1, ok, hf) != ok) {
            int err = errno;
            fclose(kf);
            fclose(hf);
            p_dosya_hata("dosyası kopyalanamadı", err, h, satir, sutun);
        }
        if (ferror(kf)) {
            int err = errno;
            fclose(kf);
            fclose(hf);
            p_dosya_hata("dosyası kopyalanamadı", err, k, satir, sutun);
        }
        if (feof(kf) || ok == 0) break;
    }
    fclose(kf);
    if (fclose(hf) != 0) p_dosya_hata("dosyası kopyalanamadı", errno, h, satir, sutun);
    return true;
}

static bool p_egitim_dosya_tasi(const char *kaynak, const char *hedef, int satir, int sutun) {
    const char *k = kaynak ? kaynak : "";
    const char *h = hedef ? hedef : "";
    if (rename(k, h) != 0) {
        p_dosya_hata("dosyası taşınamadı", errno, k, satir, sutun);
    }
    return true;
}"""

C_DOSYA_BILGISI_ONDALIK = r"""static p_kayit_dosya_bilgisi* p_egitim_dosya_bilgisi(const char *yol, int satir, int sutun) {
    const char *y = yol ? yol : "";
    struct stat st;
    if (stat(y, &st) != 0) {
        int err = errno;
        if (err == ENOENT) {
            size_t ml = strlen(y) + 64;
            char *msg = (char*)p_egitim_arena_alloc_atomik(ml);
            snprintf(msg, ml, "'%s' dosyası bulunamadı.", y);
            p_egitim_tuzak("Çalışma Zamanı Hatası", msg, satir, sutun, "Dosya yolunun ve adının doğruluğunu kontrol et.");
        }
        p_dosya_hata("bilgisi alınamadı", err, y, satir, sutun);
    }
#if defined(__APPLE__)
    long long sec = (long long)st.st_mtimespec.tv_sec;
    long nsec = (long)st.st_mtimespec.tv_nsec;
#else
    long long sec = (long long)st.st_mtim.tv_sec;
    long nsec = (long)st.st_mtim.tv_nsec;
#endif
    char buf[64];
    snprintf(buf, sizeof(buf), "%lld.%09ld", sec, nsec);
    p_mpd_hazirla();
    P_MPD(x);
    uint32_t mst = 0;
    mpd_qset_string_exact(&x, buf, &mst);
    if ((mst & P_MPD_HATA_MASKESI) || mpd_isspecial(&x)) {
        p_mpd_birak(&x);
        p_mpd_hata(mst, NULL, satir, sutun);
    }
    p_kayit_dosya_bilgisi *r = (p_kayit_dosya_bilgisi*)p_egitim_arena_alloc(sizeof(p_kayit_dosya_bilgisi));
    r->boyut = (int64_t)st.st_size;
    r->degistirilme = p_sayi_mpdden(&x, satir, sutun);
    r->klasor_mu = S_ISDIR(st.st_mode);
    return r;
}"""

C_DOSYA_BILGISI_DOUBLE = r"""static p_kayit_dosya_bilgisi* p_egitim_dosya_bilgisi(const char *yol, int satir, int sutun) {
    const char *y = yol ? yol : "";
    struct stat st;
    if (stat(y, &st) != 0) {
        int err = errno;
        if (err == ENOENT) {
            size_t ml = strlen(y) + 64;
            char *msg = (char*)p_egitim_arena_alloc_atomik(ml);
            snprintf(msg, ml, "'%s' dosyası bulunamadı.", y);
            p_egitim_tuzak("Çalışma Zamanı Hatası", msg, satir, sutun, "Dosya yolunun ve adının doğruluğunu kontrol et.");
        }
        p_dosya_hata("bilgisi alınamadı", err, y, satir, sutun);
    }
#if defined(__APPLE__)
    double deg = (double)st.st_mtimespec.tv_sec + (double)st.st_mtimespec.tv_nsec * 1e-9;
#else
    double deg = (double)st.st_mtim.tv_sec + (double)st.st_mtim.tv_nsec * 1e-9;
#endif
    p_kayit_dosya_bilgisi *r = (p_kayit_dosya_bilgisi*)p_egitim_arena_alloc(sizeof(p_kayit_dosya_bilgisi));
    r->boyut = (int64_t)st.st_size;
    r->degistirilme = deg;
    r->klasor_mu = S_ISDIR(st.st_mode);
    return r;
}"""

C_SUREC = r"""/* Sistem yerleşikleri: süreç (argümanlar, ortam_al, çıkış) */
static p_liste_metin* p_egitim_argumanlar(void) {
    int n = p_egitim_argc > 1 ? p_egitim_argc - 1 : 0;
    p_liste_metin *r = p_liste_metin_yeni(n > 0 ? n : 1);
    for (int i = 1; i < p_egitim_argc; i++) {
        p_liste_metin_ekle(r, p_egitim_argv[i] ? p_egitim_argv[i] : "");
    }
    return r;
}

static const char* p_egitim_ortam_al_ham(const char *ad) {
    if (!ad) return NULL;
    const char *v = getenv(ad);
    if (!v) return NULL;
    size_t n = strlen(v);
    char *k = (char*)p_egitim_arena_alloc_atomik(n + 1);
    memcpy(k, v, n + 1);
    return k;
}

static P_NORETURN void p_egitim_cikis(int64_t kod) {
    fflush(stdout);
    fflush(stderr);
    p_egitim_arena_free_all();
    exit((int)kod);
}"""

C_KOMUT = r"""/* Sistem yerleşikleri: dış program çalıştırma (komut_çalıştır; kabuk yok, poll ile eşzamanlı boru okuma) */
#include <unistd.h>
#include <fcntl.h>
#include <poll.h>
#include <signal.h>
#include <sys/wait.h>
#include <time.h>

typedef struct { unsigned char *veri; size_t uz; size_t kap; } p_bayt_tampon;

static void p_bt_ekle(p_bayt_tampon *t, const unsigned char *p, size_t n) {
    if (n == 0) return;
    if (t->uz + n > t->kap) {
        size_t yk = t->kap ? t->kap * 2 : 4096;
        while (yk < t->uz + n) yk *= 2;
        unsigned char *y = (unsigned char*)p_egitim_arena_alloc_atomik(yk);
        if (t->uz > 0) memcpy(y, t->veri, t->uz);
        t->veri = y;
        t->kap = yk;
    }
    memcpy(t->veri + t->uz, p, n);
    t->uz += n;
}

static void p_komut_my_ekle(p_metin_yapici *m, const char *s, size_t ls) {
    if (m->uzunluk + ls + 1 > m->kapasite) {
        size_t yeni = m->kapasite ? m->kapasite * 2 : 64;
        while (yeni < m->uzunluk + ls + 1) yeni *= 2;
        char *v = (char*)p_egitim_arena_alloc_atomik(yeni);
        if (m->uzunluk) memcpy(v, m->veri, m->uzunluk);
        m->veri = v;
        m->kapasite = yeni;
    }
    if (ls) memcpy(m->veri + m->uzunluk, s, ls);
    m->uzunluk += ls;
    m->veri[m->uzunluk] = '\0';
}

static const char* p_utf8_coz_degistir(const unsigned char *s, size_t n) {
    p_metin_yapici m = {0};
    size_t i = 0;
    while (i < n) {
        unsigned char c = s[i];
        if (c == 0) {
            p_komut_my_ekle(&m, "\xEF\xBF\xBD", 3);
            i++;
            continue;
        }
        if (c < 0x80u) {
            p_komut_my_ekle(&m, (const char*)(s + i), 1);
            i++;
            continue;
        }
        size_t k = 0;
        uint32_t cp = 0;
        if (c >= 0xC2u && c <= 0xDFu) { k = 1; cp = c & 0x1Fu; }
        else if (c >= 0xE0u && c <= 0xEFu) { k = 2; cp = c & 0x0Fu; }
        else if (c >= 0xF0u && c <= 0xF4u) { k = 3; cp = c & 0x07u; }
        else {
            p_komut_my_ekle(&m, "\xEF\xBF\xBD", 3);
            i++;
            continue;
        }
        bool ok = (n - i > k);
        if (ok) {
            for (size_t j = 1; j <= k; j++) {
                if ((s[i + j] & 0xC0u) != 0x80u) { ok = false; break; }
                cp = (cp << 6) | (uint32_t)(s[i + j] & 0x3Fu);
            }
            if (ok && k == 2 && (cp < 0x800u || (cp >= 0xD800u && cp <= 0xDFFFu))) ok = false;
            if (ok && k == 3 && (cp < 0x10000u || cp > 0x10FFFFu)) ok = false;
        }
        if (ok) {
            p_komut_my_ekle(&m, (const char*)(s + i), k + 1);
            i += k + 1;
        } else {
            p_komut_my_ekle(&m, "\xEF\xBF\xBD", 3);
            i++;
        }
    }
    return m.veri ? m.veri : "";
}

static double p_monotonik_sn(void) {
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (double)ts.tv_sec + (double)ts.tv_nsec * 1e-9;
}

static p_kayit_komut_sonucu* p_egitim_komut_calistir(
    p_liste_metin *komut, bool za_var, double za_sn, const char *za_metin, int satir, int sutun
) {
    if (!komut || komut->uzunluk == 0) {
        p_egitim_tuzak("Çalışma Zamanı Hatası", "'komut_çalıştır' boş komut listesiyle çağrılamaz.", satir, sutun, NULL);
    }
    const char *prog = komut->elemanlar[0] ? komut->elemanlar[0] : "";
    if (!prog[0]) {
        p_egitim_tuzak("Çalışma Zamanı Hatası", "'komut_çalıştır' program adı boş olamaz.", satir, sutun, NULL);
    }
    if (za_var && (!isfinite(za_sn) || za_sn <= 0.0)) {
        p_egitim_tuzak("Çalışma Zamanı Hatası", "'komut_çalıştır' zaman aşımı pozitif bir sayı olmalıdır.", satir, sutun, NULL);
    }

    size_t argc_c = (size_t)komut->uzunluk;
    char **argv_c = (char**)p_egitim_arena_alloc((argc_c + 1) * sizeof(char*));
    for (size_t i = 0; i < argc_c; i++) {
        argv_c[i] = (char*)(komut->elemanlar[i] ? komut->elemanlar[i] : "");
    }
    argv_c[argc_c] = NULL;

    fflush(stdout);
    fflush(stderr);

    int out_p[2] = {-1, -1}, err_p[2] = {-1, -1}, exec_p[2] = {-1, -1};
    if (pipe(out_p) != 0 || pipe(err_p) != 0 || pipe(exec_p) != 0) {
        int err = errno;
        if (out_p[0] >= 0) close(out_p[0]);
        if (out_p[1] >= 0) close(out_p[1]);
        if (err_p[0] >= 0) close(err_p[0]);
        if (err_p[1] >= 0) close(err_p[1]);
        if (exec_p[0] >= 0) close(exec_p[0]);
        if (exec_p[1] >= 0) close(exec_p[1]);
        p_dosya_hata("komutu çalıştırılamadı", err, prog, satir, sutun);
    }
    fcntl(exec_p[0], F_SETFD, FD_CLOEXEC);
    fcntl(exec_p[1], F_SETFD, FD_CLOEXEC);
    fcntl(out_p[0], F_SETFD, FD_CLOEXEC);
    fcntl(err_p[0], F_SETFD, FD_CLOEXEC);

    pid_t pid = fork();
    if (pid < 0) {
        int err = errno;
        close(out_p[0]); close(out_p[1]);
        close(err_p[0]); close(err_p[1]);
        close(exec_p[0]); close(exec_p[1]);
        p_dosya_hata("komutu çalıştırılamadı", err, prog, satir, sutun);
    }
    if (pid == 0) {
        int dn = open("/dev/null", O_RDONLY);
        if (dn >= 0) {
            dup2(dn, STDIN_FILENO);
            if (dn > 2) close(dn);
        }
        dup2(out_p[1], STDOUT_FILENO);
        dup2(err_p[1], STDERR_FILENO);
        close(out_p[0]); close(out_p[1]);
        close(err_p[0]); close(err_p[1]);
        close(exec_p[0]);
        execvp(argv_c[0], argv_c);
        int e = errno;
        ssize_t _w = write(exec_p[1], &e, sizeof(e));
        (void)_w;
        _exit(127);
    }

    close(out_p[1]);
    close(err_p[1]);
    close(exec_p[1]);

    int exec_err = 0;
    size_t ex_ok = 0;
    while (ex_ok < sizeof(exec_err)) {
        ssize_t n = read(exec_p[0], ((char*)&exec_err) + ex_ok, sizeof(exec_err) - ex_ok);
        if (n < 0 && errno == EINTR) continue;
        if (n <= 0) break;
        ex_ok += (size_t)n;
    }
    close(exec_p[0]);
    if (ex_ok == sizeof(exec_err) && exec_err != 0) {
        close(out_p[0]);
        close(err_p[0]);
        int st0 = 0;
        while (waitpid(pid, &st0, 0) < 0 && errno == EINTR) {}
        if (exec_err == ENOENT) {
            size_t ml = strlen(prog) + 64;
            char *msg = (char*)p_egitim_arena_alloc_atomik(ml);
            snprintf(msg, ml, "'%s' komutu bulunamadı.", prog);
            p_egitim_tuzak("Çalışma Zamanı Hatası", msg, satir, sutun, NULL);
        }
        p_dosya_hata("komutu çalıştırılamadı", exec_err, prog, satir, sutun);
    }

    int fl0 = fcntl(out_p[0], F_GETFL, 0);
    if (fl0 >= 0) fcntl(out_p[0], F_SETFL, fl0 | O_NONBLOCK);
    int fl1 = fcntl(err_p[0], F_GETFL, 0);
    if (fl1 >= 0) fcntl(err_p[0], F_SETFL, fl1 | O_NONBLOCK);

    double bitis = za_var ? (p_monotonik_sn() + za_sn) : 0.0;
    p_bayt_tampon out_buf = {0}, err_buf = {0};
    bool out_acik = true, err_acik = true;
    bool zaman_asimi_oldu = false;
    unsigned char gec[4096];

    while (out_acik || err_acik) {
        int timeout_ms = -1;
        if (za_var) {
            double kalan = bitis - p_monotonik_sn();
            if (kalan <= 0.0) { zaman_asimi_oldu = true; break; }
            double ms = kalan * 1000.0;
            timeout_ms = ms > 1000000.0 ? 1000000 : ((int)ms + 1);
            if (timeout_ms < 1) timeout_ms = 1;
        }
        struct pollfd pfds[2];
        int nfds = 0;
        int out_idx = -1, err_idx = -1;
        if (out_acik) { out_idx = nfds; pfds[nfds].fd = out_p[0]; pfds[nfds].events = POLLIN; pfds[nfds].revents = 0; nfds++; }
        if (err_acik) { err_idx = nfds; pfds[nfds].fd = err_p[0]; pfds[nfds].events = POLLIN; pfds[nfds].revents = 0; nfds++; }

        int pr = poll(pfds, (nfds_t)nfds, timeout_ms);
        if (pr < 0) {
            if (errno == EINTR) continue;
            break;
        }
        if (pr == 0) {
            zaman_asimi_oldu = true;
            break;
        }
        if (out_idx >= 0 && (pfds[out_idx].revents & (POLLIN | POLLHUP | POLLERR))) {
            for (;;) {
                ssize_t n = read(out_p[0], gec, sizeof(gec));
                if (n > 0) { p_bt_ekle(&out_buf, gec, (size_t)n); continue; }
                if (n < 0 && errno == EINTR) continue;
                if (n < 0 && (errno == EAGAIN || errno == EWOULDBLOCK)) break;
                close(out_p[0]);
                out_acik = false;
                break;
            }
        }
        if (err_idx >= 0 && (pfds[err_idx].revents & (POLLIN | POLLHUP | POLLERR))) {
            for (;;) {
                ssize_t n = read(err_p[0], gec, sizeof(gec));
                if (n > 0) { p_bt_ekle(&err_buf, gec, (size_t)n); continue; }
                if (n < 0 && errno == EINTR) continue;
                if (n < 0 && (errno == EAGAIN || errno == EWOULDBLOCK)) break;
                close(err_p[0]);
                err_acik = false;
                break;
            }
        }
    }
    if (out_acik) close(out_p[0]);
    if (err_acik) close(err_p[0]);

    int st = 0;
    if (zaman_asimi_oldu) {
        kill(pid, SIGKILL);
        while (waitpid(pid, &st, 0) < 0 && errno == EINTR) {}
        size_t ml = strlen(prog) + strlen(za_metin ? za_metin : "") + 64;
        char *msg = (char*)p_egitim_arena_alloc_atomik(ml);
        snprintf(msg, ml, "'%s' komutu zaman aşımına uğradı (%s sn).", prog, za_metin ? za_metin : "");
        p_egitim_tuzak("Çalışma Zamanı Hatası", msg, satir, sutun, NULL);
    }

    if (!za_var) {
        while (waitpid(pid, &st, 0) < 0 && errno == EINTR) {}
    } else {
        for (;;) {
            pid_t w = waitpid(pid, &st, WNOHANG);
            if (w == pid || (w < 0 && errno != EINTR)) break;
            if (p_monotonik_sn() >= bitis) {
                kill(pid, SIGKILL);
                while (waitpid(pid, &st, 0) < 0 && errno == EINTR) {}
                size_t ml = strlen(prog) + strlen(za_metin ? za_metin : "") + 64;
                char *msg = (char*)p_egitim_arena_alloc_atomik(ml);
                snprintf(msg, ml, "'%s' komutu zaman aşımına uğradı (%s sn).", prog, za_metin ? za_metin : "");
                p_egitim_tuzak("Çalışma Zamanı Hatası", msg, satir, sutun, NULL);
            }
            struct timespec kisa = {0, 5000000L};
            nanosleep(&kisa, NULL);
        }
    }

    int64_t kod = WIFEXITED(st) ? (int64_t)WEXITSTATUS(st)
                : (WIFSIGNALED(st) ? -(int64_t)WTERMSIG(st) : 1LL);
    p_kayit_komut_sonucu *res = (p_kayit_komut_sonucu*)p_egitim_arena_alloc(sizeof(p_kayit_komut_sonucu));
    res->kod = kod;
    res->cikti = p_utf8_coz_degistir(out_buf.veri, out_buf.uz);
    res->hata = p_utf8_coz_degistir(err_buf.veri, err_buf.uz);
    return res;
}"""

C_KES_BIT = r"""/* Aşama 4.1: kes_böl / kes_kalan ve bit kaydırma (UBSan temiz, 64-bit taşma korumalı) */
static inline int64_t p_egitim_kes_bol(int64_t a, int64_t b, int satir, int sutun) {
    if (b == 0) {
        p_egitim_tuzak("Çalışma Zamanı Hatası", "Sıfıra bölme hatası: bölen sıfır olamaz.",
                       satir, sutun, "Bölenin sıfırdan farklı bir değer olduğundan emin ol.");
    }
    if (a == INT64_MIN && b == -1) {
        p_egitim_tuzak("Taşma Hatası", "Tam sayı 64 bit sınırını aştı: kes_böl",
                       satir, sutun, "Bu programı yorumlayıcıda çalıştırabilirsin: petek program.bal (orada tam sayılar sınırsızdır)");
    }
    return a / b;
}

static inline int64_t p_egitim_kes_kalan(int64_t a, int64_t b, int satir, int sutun) {
    if (b == 0) {
        p_egitim_tuzak("Çalışma Zamanı Hatası", "Sıfıra bölme hatası: bölen sıfır olamaz.",
                       satir, sutun, "Bölenin sıfırdan farklı bir değer olduğundan emin ol.");
    }
    if (a == INT64_MIN && b == -1) return 0;
    return a % b;
}

static inline int64_t p_egitim_sola_kaydir(int64_t a, int64_t n, int satir, int sutun) {
    if (n < 0 || n > 1024) {
        char msg[128];
        snprintf(msg, sizeof(msg), "Kaydırma miktarı 0 ile 1024 arasında olmalıdır (%" PRId64 " verildi).", n);
        p_egitim_tuzak("Çalışma Zamanı Hatası", msg, satir, sutun, "Geçerli bir kaydırma miktarı girin.");
    }
    if (a == 0 || n == 0) return a;
    if (n >= 64) {
        p_egitim_tuzak("Taşma Hatası", "Tam sayı 64 bit sınırını aştı: sola_kaydır",
                       satir, sutun, "Bu programı yorumlayıcıda çalıştırabilirsin: petek program.bal (orada tam sayılar sınırsızdır)");
    }
    int64_t min_a = -(int64_t)(1ULL << (63u - (unsigned)n));
    int64_t max_a = (int64_t)((1ULL << (63u - (unsigned)n)) - 1ULL);
    if (a < min_a || a > max_a) {
        p_egitim_tuzak("Taşma Hatası", "Tam sayı 64 bit sınırını aştı: sola_kaydır",
                       satir, sutun, "Bu programı yorumlayıcıda çalıştırabilirsin: petek program.bal (orada tam sayılar sınırsızdır)");
    }
    return (int64_t)((uint64_t)a << (unsigned)n);
}

static inline int64_t p_egitim_saga_kaydir(int64_t a, int64_t n, int satir, int sutun) {
    if (n < 0 || n > 1024) {
        char msg[128];
        snprintf(msg, sizeof(msg), "Kaydırma miktarı 0 ile 1024 arasında olmalıdır (%" PRId64 " verildi).", n);
        p_egitim_tuzak("Çalışma Zamanı Hatası", msg, satir, sutun, "Geçerli bir kaydırma miktarı girin.");
    }
    if (n == 0) return a;
    if (n >= 63) return a < 0 ? -1LL : 0LL;
    if (a >= 0) return (int64_t)((uint64_t)a >> (unsigned)n);
    return (int64_t)(~((~(uint64_t)a) >> (unsigned)n));
}"""

C_METIN_SAY = r"""/* Aşama 4.1: str.count(sub) — örtüşmeyen alt metin sayısı (boş sub -> karakter_sayısı + 1) */
static int64_t p_egitim_metin_say(const char *s, const char *sub) {
    if (!s) s = "";
    if (!sub) sub = "";
    size_t ns = strlen(sub);
    if (ns == 0) return p_egitim_metin_uzunluk(s) + 1;
    int64_t adet = 0;
    const char *p = s;
    while ((p = strstr(p, sub)) != NULL) {
        adet++;
        p += ns;
    }
    return adet;
}"""

C_ZAMAN_BASLIK = r"""/* Aşama 4.1: Zaman ve bekleme başlıkları */
#include <time.h>
#include <errno.h>"""

C_ZAMAN = r"""static const char* p_egitim_zaman(void) {
    time_t simdi = time(NULL);
    struct tm *tm_p = localtime(&simdi);
    char *buf = (char*)p_egitim_arena_alloc_atomik(32);
    if (tm_p && strftime(buf, 32, "%Y-%m-%d %H:%M:%S", tm_p) > 0) return buf;
    buf[0] = '\0';
    return buf;
}"""

C_TARIH = r"""static const char* p_egitim_tarih(void) {
    time_t simdi = time(NULL);
    struct tm *tm_p = localtime(&simdi);
    char *buf = (char*)p_egitim_arena_alloc_atomik(32);
    if (tm_p && strftime(buf, 32, "%Y-%m-%d", tm_p) > 0) return buf;
    buf[0] = '\0';
    return buf;
}"""

C_ZAMAN_DAMGASI_ONDALIK = r"""static p_gercek p_egitim_zaman_damgasi(int satir, int sutun) {
    struct timespec ts;
    if (clock_gettime(CLOCK_REALTIME, &ts) != 0) {
        ts.tv_sec = time(NULL);
        ts.tv_nsec = 0;
    }
    char buf[64];
    snprintf(buf, sizeof(buf), "%lld.%06ld", (long long)ts.tv_sec, (long)(ts.tv_nsec / 1000L));
    p_mpd_hazirla();
    P_MPD(x);
    uint32_t st = 0;
    mpd_qset_string_exact(&x, buf, &st);
    if ((st & P_MPD_HATA_MASKESI) || mpd_isspecial(&x)) {
        p_mpd_birak(&x);
        p_mpd_hata(st, NULL, satir, sutun);
    }
    return p_sayi_mpdden(&x, satir, sutun);
}"""

C_ZAMAN_DAMGASI_DOUBLE = r"""static p_gercek p_egitim_zaman_damgasi(int satir, int sutun) {
    (void)satir; (void)sutun;
    struct timespec ts;
    if (clock_gettime(CLOCK_REALTIME, &ts) != 0) {
        ts.tv_sec = time(NULL);
        ts.tv_nsec = 0;
    }
    return (double)ts.tv_sec + (double)(ts.tv_nsec / 1000L) * 1e-6;
}"""

C_BEKLE = r"""static void p_egitim_bekle(double saniye) {
    if (!(saniye > 0.0) || !isfinite(saniye)) return;
    double tam = floor(saniye);
    double kes = saniye - tam;
    struct timespec req, rem;
    req.tv_sec = (time_t)tam;
    req.tv_nsec = (long)(kes * 1000000000.0);
    if (req.tv_nsec < 0) req.tv_nsec = 0;
    if (req.tv_nsec >= 1000000000L) { req.tv_sec += 1; req.tv_nsec -= 1000000000L; }
    while (nanosleep(&req, &rem) == -1 && errno == EINTR) {
        req = rem;
    }
}"""

C_KOPYA_MEMO = r"""/* Aşama 4.1: Derin kopya için döngü/grafik memo karma tablosu */
typedef struct { const void *eski; void *yeni; } p_kopya_girdi;
typedef struct {
    p_kopya_girdi *tablo;
    int64_t kap;
    int64_t sayi;
} p_kopya_memo;

static inline uint64_t p_kopya_ptr_hash(const void *p) {
    uint64_t x = (uint64_t)(uintptr_t)p;
    x ^= x >> 33;
    x *= 0xff51afd7ed558ccdULL;
    x ^= x >> 33;
    return x;
}

static void* p_kopya_memo_bul(const p_kopya_memo *m, const void *eski) {
    if (!m->tablo || !eski) return NULL;
    uint64_t maske = (uint64_t)(m->kap - 1);
    uint64_t sl = p_kopya_ptr_hash(eski) & maske;
    for (;;) {
        if (!m->tablo[sl].eski) return NULL;
        if (m->tablo[sl].eski == eski) return m->tablo[sl].yeni;
        sl = (sl + 1) & maske;
    }
}

static void p_kopya_memo_ekle(p_kopya_memo *m, const void *eski, void *yeni) {
    if (!m->tablo || (m->sayi + 1) * 10 >= m->kap * 6) {
        int64_t yk = m->kap ? m->kap * 2 : 32;
        p_kopya_girdi *yt = (p_kopya_girdi*)p_egitim_arena_alloc((size_t)yk * sizeof(p_kopya_girdi));
        memset(yt, 0, (size_t)yk * sizeof(p_kopya_girdi));
        uint64_t maske = (uint64_t)(yk - 1);
        for (int64_t i = 0; i < m->kap; i++) {
            if (m->tablo[i].eski) {
                uint64_t sl = p_kopya_ptr_hash(m->tablo[i].eski) & maske;
                while (yt[sl].eski) sl = (sl + 1) & maske;
                yt[sl] = m->tablo[i];
            }
        }
        m->tablo = yt;
        m->kap = yk;
    }
    uint64_t maske = (uint64_t)(m->kap - 1);
    uint64_t sl = p_kopya_ptr_hash(eski) & maske;
    while (m->tablo[sl].eski) {
        if (m->tablo[sl].eski == eski) { m->tablo[sl].yeni = yeni; return; }
        sl = (sl + 1) & maske;
    }
    m->tablo[sl].eski = eski;
    m->tablo[sl].yeni = yeni;
    m->sayi++;
}"""

C_KESIR = r"""/* ===== Kesir (fractions.Fraction; karar: 2026-12-05) =====
   p_kesir, yorumlayıcıda kesir ya da tam sayı olabilen değeri taşır: q == 0 ise Python int p; q >= 1 ise sadeleşmiş
   Fraction(p, q) (payda 1 de olabilir: kesir(4, 2) "2" yazılır ama türü kesirdir). Pay ve payda 64 bittir; aşan sonuç
   tam sayılardaki gibi Taşma Hatası verir (yorumlayıcıda kesirler sınırsızdır). İşlemler calisma._kesir_islem ile
   aynıdır: kesir ile tam/kesir kesin sonuç (kesir), '//' tam sayı; iki tam sayı tam sayı kuralını izler. */
typedef struct { int64_t p; int64_t q; } p_kesir;

#define P_KESIR_IPUCU "Bu programı yorumlayıcıda çalıştırabilirsin: petek program.bal (orada kesirler sınırsızdır)"

static inline p_kesir p_kesir_tamdan(int64_t v) { p_kesir k = {v, 0}; return k; }
static inline int64_t p_kesir_payda_al(p_kesir a) { return a.q ? a.q : 1; }
static inline const char* p_kesir_tur_adi(p_kesir a) { return a.q ? "kesir" : "sayı"; }
/* kesir(x): tam sayı da kesre döner (Fraction(5) -> payda 1) */
static inline p_kesir p_kesir_kesirlestir(p_kesir a) { if (!a.q) a.q = 1; return a; }

static P_NORETURN void p_kesir_tasma(int satir, int sutun) {
    p_egitim_tuzak("Taşma Hatası", "Kesrin payı ya da paydası 64 bit sınırını aştı.", satir, sutun, P_KESIR_IPUCU);
}

static unsigned __int128 p_kesir_obeb(unsigned __int128 a, unsigned __int128 b) {
    while (b) { unsigned __int128 t = a % b; a = b; b = t; }
    return a;
}

/* Fraction(p, q), q != 0, |p| ve |q| < 2^127: sadeleştirir, paydayı pozitif yapar */
static p_kesir p_kesir_kur(__int128 p, __int128 q, int satir, int sutun) {
    if (q < 0) { p = -p; q = -q; }
    unsigned __int128 g = p_kesir_obeb(p < 0 ? (unsigned __int128)(-p) : (unsigned __int128)p, (unsigned __int128)q);
    if (g > 1) { p /= (__int128)g; q /= (__int128)g; }
    if (p > INT64_MAX || p < INT64_MIN || q > INT64_MAX) p_kesir_tasma(satir, sutun);
    p_kesir k = {(int64_t)p, (int64_t)q};
    return k;
}

/* kesir(pay, payda): iki argüman tam sayıya çevrildikten sonra (yerlesik_kesir) */
static p_kesir p_kesir_iki(int64_t pay, int64_t payda, int satir, int sutun) {
    if (payda == 0) p_egitim_tuzak("Çalışma Zamanı Hatası", "Kesrin paydası sıfır olamaz.", satir, sutun, NULL);
    return p_kesir_kur(pay, payda, satir, sutun);
}

/* İşaret, katsayı ve 10'un üssünden kesin kesir: Fraction(Decimal) (ortak 2 ve 5 çarpanları sadeleşir) */
static p_kesir p_kesir_ondaliktan(bool negatif, unsigned __int128 c, int64_t us, int satir, int sutun) {
    if (c == 0) { p_kesir k = {0, 1}; return k; }
    const unsigned __int128 sinir = (unsigned __int128)INT64_MAX + (negatif ? 1u : 0u);
    unsigned __int128 q = 1;
    if (us >= 0) {
        for (; us > 0; us--) { if (c > sinir) p_kesir_tasma(satir, sutun); c *= 10u; }
    } else {
        int64_t iki = -us, bes = -us;
        while (iki > 0 && (c & 1u) == 0) { c >>= 1; iki--; }
        while (bes > 0 && c % 5u == 0) { c /= 5u; bes--; }
        for (; iki > 0; iki--) { q <<= 1; if (q > (unsigned __int128)INT64_MAX) p_kesir_tasma(satir, sutun); }
        for (; bes > 0; bes--) { q *= 5u; if (q > (unsigned __int128)INT64_MAX) p_kesir_tasma(satir, sutun); }
    }
    if (c > sinir) p_kesir_tasma(satir, sutun);
    p_kesir k = {negatif ? (int64_t)(-(__int128)c) : (int64_t)c, (int64_t)q};
    return k;
}

static p_kesir p_kesir_topla(p_kesir a, p_kesir b, int satir, int sutun) {
    if (!a.q && !b.q) return p_kesir_tamdan(p_egitim_topla_tam(a.p, b.p, satir, sutun));
    __int128 aq = p_kesir_payda_al(a), bq = p_kesir_payda_al(b);
    return p_kesir_kur((__int128)a.p * bq + (__int128)b.p * aq, aq * bq, satir, sutun);
}

static p_kesir p_kesir_cikar(p_kesir a, p_kesir b, int satir, int sutun) {
    if (!a.q && !b.q) return p_kesir_tamdan(p_egitim_cikar_tam(a.p, b.p, satir, sutun));
    __int128 aq = p_kesir_payda_al(a), bq = p_kesir_payda_al(b);
    return p_kesir_kur((__int128)a.p * bq - (__int128)b.p * aq, aq * bq, satir, sutun);
}

static p_kesir p_kesir_carp(p_kesir a, p_kesir b, int satir, int sutun) {
    if (!a.q && !b.q) return p_kesir_tamdan(p_egitim_carp_tam(a.p, b.p, satir, sutun));
    return p_kesir_kur((__int128)a.p * b.p, (__int128)p_kesir_payda_al(a) * p_kesir_payda_al(b), satir, sutun);
}

static p_kesir p_kesir_bol(p_kesir a, p_kesir b, int satir, int sutun) {
    if (b.p == 0) p_egitim_tuzak("Çalışma Zamanı Hatası", "Sıfıra bölme hatası: Bir sayı 0'a bölünemez.", satir, sutun, NULL);
    if (!a.q && !b.q) {
        /* int / int: tam bölünüyorsa int; değilse yorumlayıcıda ondalık sayı olur, kesir değil */
        if (b.p == -1) return p_kesir_tamdan(p_egitim_eksi_tam(a.p, satir, sutun));
        if (a.p % b.p == 0) return p_kesir_tamdan(a.p / b.p);
        p_egitim_tuzak("Çalışma Zamanı Hatası", "Bu bölme derlenmiş programda kesir değil ondalık sayı verirdi: iki tam sayı bölündü.",
                       satir, sutun, "Bölüneni kesir yap (ör. kesir(a) / b) ya da yorumlayıcıda çalıştır: petek program.bal");
    }
    __int128 aq = p_kesir_payda_al(a), bq = p_kesir_payda_al(b);
    return p_kesir_kur((__int128)a.p * bq, aq * (__int128)b.p, satir, sutun);
}

static int64_t p_kesir_tam_bol(p_kesir a, p_kesir b, int satir, int sutun) {
    if (!a.q && !b.q) return p_egitim_tam_bol_tam(a.p, b.p, satir, sutun);
    if (b.p == 0) p_egitim_tuzak("Çalışma Zamanı Hatası", "Sıfıra bölme hatası.", satir, sutun, NULL);
    __int128 n = (__int128)a.p * p_kesir_payda_al(b), d = (__int128)p_kesir_payda_al(a) * b.p;
    __int128 q = n / d;
    if ((n % d != 0) && ((n < 0) != (d < 0))) q--;
    if (q > INT64_MAX || q < INT64_MIN) p_egitim_tuzak("Taşma Hatası", "Tam sayı 64 bit sınırını aştı: //", satir, sutun, P_KESIR_IPUCU);
    return (int64_t)q;
}

static p_kesir p_kesir_mod(p_kesir a, p_kesir b, int satir, int sutun) {
    if (!a.q && !b.q) return p_kesir_tamdan(p_egitim_mod_tam(a.p, b.p, satir, sutun));
    if (b.p == 0) p_egitim_tuzak("Çalışma Zamanı Hatası", "Sıfıra göre mod alınamaz.", satir, sutun, NULL);
    __int128 aq = p_kesir_payda_al(a), bq = p_kesir_payda_al(b);
    __int128 n = (__int128)a.p * bq, d = (__int128)b.p * aq;
    __int128 r = n % d;
    if (r != 0 && ((r < 0) != (d < 0))) r += d;
    return p_kesir_kur(r, aq * bq, satir, sutun);
}

static int64_t p_kesir_kuvvet(int64_t taban, uint64_t us, int satir, int sutun) {
    int64_t r = 1, b = taban;
    while (us) {
        if ((us & 1u) && __builtin_mul_overflow(r, b, &r)) p_kesir_tasma(satir, sutun);
        us >>= 1;
        if (us && __builtin_mul_overflow(b, b, &b)) p_kesir_tasma(satir, sutun);
    }
    return r;
}

/* kesir ** tam (kesir üs tür çıkarımında reddedilir) */
static p_kesir p_kesir_us(p_kesir a, int64_t n, int satir, int sutun) {
    if (n < 0 && a.p == 0) p_egitim_tuzak("Çalışma Zamanı Hatası", "Sıfırın negatif kuvveti alınamaz.", satir, sutun, NULL);
    if (!a.q) return p_kesir_tamdan(p_egitim_us_tam(a.p, n, satir, sutun));  /* int ** int */
    if (n >= 0) {
        p_kesir k = {p_kesir_kuvvet(a.p, (uint64_t)n, satir, sutun), p_kesir_kuvvet(a.q, (uint64_t)n, satir, sutun)};
        return k;
    }
    uint64_t m = (uint64_t)(-(n + 1)) + 1u;
    int64_t pay = p_kesir_kuvvet(a.q, m, satir, sutun), payda = p_kesir_kuvvet(a.p, m, satir, sutun);
    if (payda < 0) {
        if (pay == INT64_MIN || payda == INT64_MIN) p_kesir_tasma(satir, sutun);
        pay = -pay;
        payda = -payda;
    }
    p_kesir k = {pay, payda};
    return k;
}

static inline int p_kesir_karsilastir(p_kesir a, p_kesir b) {
    __int128 x = (__int128)a.p * p_kesir_payda_al(b), y = (__int128)b.p * p_kesir_payda_al(a);
    return x < y ? -1 : (x > y ? 1 : 0);
}
static inline bool p_kesir_esit(p_kesir a, p_kesir b) { return a.p == b.p && p_kesir_payda_al(a) == p_kesir_payda_al(b); }
static inline bool p_kesir_dogru(p_kesir a) { return a.p != 0; }

static inline p_kesir p_kesir_eksi(p_kesir a, int satir, int sutun) {
    if (a.p == INT64_MIN) {
        if (a.q) p_kesir_tasma(satir, sutun);
        (void)p_egitim_eksi_tam(a.p, satir, sutun);
    }
    a.p = -a.p;
    return a;
}

static inline p_kesir p_kesir_mutlak(p_kesir a, int satir, int sutun) {
    if (a.p >= 0) return a;
    if (!a.q) return p_kesir_tamdan(p_egitim_mutlak_tam(a.p, satir, sutun));
    return p_kesir_eksi(a, satir, sutun);
}

static inline int64_t p_kesir_taban(p_kesir a) {
    if (a.q <= 1) return a.p;
    int64_t q = a.p / a.q;
    return (a.p % a.q != 0 && a.p < 0) ? q - 1 : q;
}
static inline int64_t p_kesir_tavan(p_kesir a) {
    if (a.q <= 1) return a.p;
    int64_t q = a.p / a.q;
    return (a.p % a.q != 0 && a.p > 0) ? q + 1 : q;
}
static inline bool p_kesir_cift_mi(p_kesir a) { return a.q <= 1 && (a.p % 2) == 0; }
static inline bool p_kesir_tek_mi(p_kesir a) { return a.q <= 1 && (a.p % 2) != 0; }

/* en_büyük(a, b) / en_küçük(a, b): yorumlayıcıdaki gibi eşitlikte ikincisi (a > b ise a, değilse b) */
static inline p_kesir p_kesir_en_buyuk(p_kesir a, p_kesir b) { return p_kesir_karsilastir(a, b) > 0 ? a : b; }
static inline p_kesir p_kesir_en_kucuk(p_kesir a, p_kesir b) { return p_kesir_karsilastir(a, b) < 0 ? a : b; }

static inline void p_egitim_yazdir_kesir(p_kesir a) {
    if (a.q > 1) printf("%" PRId64 "/%" PRId64, a.p, a.q);
    else printf("%" PRId64, a.p);
}

static const char* p_egitim_metin_donustur_kesir(p_kesir a) {
    char buf[48];
    if (a.q > 1) snprintf(buf, sizeof(buf), "%" PRId64 "/%" PRId64, a.p, a.q);
    else snprintf(buf, sizeof(buf), "%" PRId64, a.p);
    size_t n = strlen(buf) + 1;
    char *r = (char*)p_egitim_arena_alloc_atomik(n);
    memcpy(r, buf, n);
    return r;
}

static inline uint64_t p_egitim_hash_kesir(p_kesir a) {
    return p_egitim_hash_tam(a.p) ^ (p_egitim_hash_tam(p_kesir_payda_al(a)) * 0x9e3779b97f4a7c15ULL);
}

/* |pay| (ek'in son sözcüğü kesirde paydan okunur) */
static const char* p_kesir_pay_metni(p_kesir a) {
    char buf[32];
    uint64_t m = a.p < 0 ? (uint64_t)(-(a.p + 1)) + 1u : (uint64_t)a.p;
    snprintf(buf, sizeof(buf), "%" PRIu64, m);
    size_t n = strlen(buf) + 1;
    char *r = (char*)p_egitim_arena_alloc_atomik(n);
    memcpy(r, buf, n);
    return r;
}
"""

# Kesir <-> gerçek sayı (calisma._kesir_ondalik ve Python'un kesin Fraction/Decimal karşılaştırması). Adları p_g_ ile
# başlar: kullanan program gerçek sayı arka ucuna bağlanır.
C_KESIR_GERCEK_ORTAK = r"""
/* calisma._kesir_islem: yorumlayıcıda tam sayı olan terim gerçek bir kesirle (q >= 1) kesin kesir aritmetiği yapar,
   sonuç kesir olur; derlenmiş programda bu ifadenin türü gerçek sayıdır. Sessiz yanlış yerine açık hata (bilinen fark,
   dene yakalamaz). Çağıran önce sonucu hesaplar: yorumlayıcının hataları (sıfıra bölme...) önce gelir. us_kesirde:
   '**' tabanı gerçek, üssü kesir; yorumlayıcı yalnız tam değerli üste (q == 1) kesin kalır. */
static inline void p_g_kesir_farki_denetle(p_gercek g, p_kesir k, bool us_kesirde, int satir, int sutun) {
    if (p_g_tam_olabilir(g) && (us_kesirde ? k.q == 1 : k.q >= 1))
        p_egitim_tuzak("Çalışma Zamanı Hatası", P_G_KESIR_FARKI, satir, sutun,
                       "Türü açıkça seç: kesir için sayıyı çevir (kesir(x)), ondalık için kesri çevir (sayı(k)). "
                       "Ya da yorumlayıcıda çalıştır: petek program.bal");
}

/* _kesir_ondalik: kesir -> '/' ile aynı gerçek sayı (kalansızsa tam, değilse 28 basamaklı ondalık) */
static inline p_gercek p_g_kesirden(p_kesir a, int satir, int sutun) {
    if (!a.q) return p_g_tamdan(a.p);
    return p_g_bol(p_g_tamdan(a.p), p_g_tamdan(a.q), satir, sutun);
}

/* kesir(metin): kırpılmış "3/4" (pay ve payda [+-]rakamlar, '/' çevresinde boşluk/sekme) ya da sayı(metin) yazımı */
static p_kesir p_g_kesir_metinden(const char *ham, int satir, int sutun) {
    const char *t = p_egitim_metin_kirp(ham);
    const char *bolu = strchr(t, '/');
    if (bolu) {
        const char *x = t;
        __int128 deger[2];
        bool tamam = true;
        for (int parca = 0; parca < 2 && tamam; parca++) {
            bool negatif = false;
            if (*x == '+' || *x == '-') { negatif = *x == '-'; x++; }
            if (!(*x >= '0' && *x <= '9')) { tamam = false; break; }
            __int128 v = 0;
            for (; *x >= '0' && *x <= '9'; x++) {
                if (v > ((__int128)1 << 122)) p_kesir_tasma(satir, sutun);
                v = v * 10 + (*x - '0');
            }
            deger[parca] = negatif ? -v : v;
            if (parca == 0) {
                while (*x == ' ' || *x == '\t') x++;
                if (*x != '/') { tamam = false; break; }
                x++;
                while (*x == ' ' || *x == '\t') x++;
            } else if (*x != '\0') tamam = false;
        }
        if (tamam) {
            if (deger[1] == 0) p_egitim_tuzak("Çalışma Zamanı Hatası", "Kesrin paydası sıfır olamaz.", satir, sutun, NULL);
            return p_kesir_kur(deger[0], deger[1], satir, sutun);
        }
    }
    p_gercek v;
    if (!p_g_sayi_dene(ham, &v, satir, sutun)) {
        p_metin_yapici m = {0};
        p_my_ekle(&m, "'");
        p_my_ekle(&m, ham);
        p_my_ekle(&m, "' bir kesre dönüştürülemedi.");
        p_egitim_tuzak("Çalışma Zamanı Hatası", m.veri, satir, sutun, "Örnek: kesir(\"3/4\") ya da kesir(3, 4)");
    }
    return p_g_kesire(v, satir, sutun);
}
"""

C_KESIR_GERCEK_ONDALIK = r"""
/* Yorumlayıcıda tam sayı olan gerçek: tur 0/2 ('/', '%', '**' tam sonucu, gerçek türlü yerde duran tam değer) */
static inline bool p_g_tam_olabilir(p_sayi a) { return a.tur != 1; }
#define P_G_KESIR_FARKI "Tam sayı ile kesir işleminin sonucu yorumlayıcıda kesirdir; derlenmiş programda gerçek sayı olurdu."
/* kesir // tam sayı: yorumlayıcı kesin kesir tabanını alır (28 basamaklı bölme tam sonuçta bir eksik verebilir) */
static inline bool p_g_kesin_tam_bol_mu(p_sayi g, p_kesir k) { return g.tur != 1 && k.q >= 1; }

/* Fraction(Decimal): kesin (ondalığın yazıldığı değer) */
static p_kesir p_g_kesire(p_sayi a, int satir, int sutun) {
    if (a.tur == 0) { p_kesir k = {a.t, 1}; return k; }
    if (a.tur == 2) p_kesir_tasma(satir, sutun);
    unsigned __int128 c = (unsigned __int128)a.k[1] * 10000000000000000000ULL + a.k[0];
    return p_kesir_ondaliktan(a.isaret != 0, c, a.us, satir, sutun);
}

/* kesir <=> gerçek: Python'un Fraction/Decimal karşılaştırması kesindir (ondalık paydayla çarpılır) */
static int p_g_kesir_karsilastir(p_kesir a, p_sayi b) {
    if (!a.q) return p_g_karsilastir(p_g_tamdan(a.p), b);
    p_mpd_hazirla();
    P_MPD(x); P_MPD(y); P_MPD(d); P_MPD(yd);
    uint32_t st = 0;
    mpd_qset_i64_exact(&x, a.p, &st);
    p_sayi_mpd(&b, &y);
    mpd_qset_i64_exact(&d, a.q, &st);
    mpd_qmul(&yd, &y, &d, &p_mpd_tam, &st);
    int c = mpd_qcmp(&x, &yd, &st);
    p_mpd_birak(&yd);
    return c;
}
"""

C_KESIR_GERCEK_DOUBLE = r"""
/* --hızlı-gerçek: tam değerli double yorumlayıcıda tam sayı da ondalık da olabilir (ayırt edilemez, temkinli) */
static inline bool p_g_tam_olabilir(double a) { return isfinite(a) && a == trunc(a); }
#define P_G_KESIR_FARKI "Tam değerli sayı ile kesir işleminin sonucu yorumlayıcıda kesir olabilir; --hızlı-gerçek ile derlenmiş program bunu ayırt edemez."
static inline bool p_g_kesin_tam_bol_mu(double g, p_kesir k) { (void)g; (void)k; return false; }  /* double yaklaşık kalır */
/* Fraction(Decimal): --hızlı-gerçek'te gerçek sayı double'dır; yorumlayıcıdaki Decimal'in yerine double'ın en kısa geri
   dönüşlü yazımı (Python repr) kullanılır (kesir(0.1) -> 1/10) */
static p_kesir p_g_kesire(double a, int satir, int sutun) {
    if (!isfinite(a)) p_kesir_tasma(satir, sutun);
    char buf[64];
    for (int hassas = 1; hassas <= 17; hassas++) {
        snprintf(buf, sizeof(buf), "%.*e", hassas - 1, a);
        if (strtod(buf, NULL) == a) break;
    }
    /* buf: [-]d[.ddd]e[+-]xx -> katsayı (bütün rakamlar), noktadan sonraki rakam sayısı ve üs */
    const char *x = buf;
    bool negatif = false, noktadan_sonra = false;
    if (*x == '-') { negatif = true; x++; }
    unsigned __int128 c = 0;
    int64_t ondalik = 0;
    for (; *x && *x != 'e'; x++) {
        if (*x == '.') { noktadan_sonra = true; continue; }
        c = c * 10u + (unsigned)(*x - '0');
        if (noktadan_sonra) ondalik++;
    }
    int64_t us = *x == 'e' ? strtoll(x + 1, NULL, 10) : 0;
    return p_kesir_ondaliktan(negatif, c, us - ondalik, satir, sutun);
}

static int p_g_kesir_karsilastir(p_kesir a, double b) {
    double x = a.q ? (double)a.p / (double)a.q : (double)a.p;
    return x < b ? -1 : (x > b ? 1 : 0);
}
"""

C_GRAFIK = r"""/* grafik_çiz (yerlesik_grafik_ciz): yatay çubuk grafiği, sekizde bir karakter çözünürlüğü, kesin yarım yukarı yuvarlama */
static const char *const P_GRAFIK_PARCALARI[8] = {"", "▏", "▎", "▍", "▌", "▋", "▊", "▉"};

static void p_grafik_satir(p_metin_yapici *m, const char *etiket, int64_t etiket_gen, int64_t sekizde, const char *deger) {
    p_my_ekle(m, etiket);
    for (int64_t i = p_egitim_metin_uzunluk(etiket); i < etiket_gen; i++) p_my_ekle(m, " ");
    p_my_ekle(m, " │");
    for (int64_t i = 0; i < sekizde / 8; i++) p_my_ekle(m, "█");
    p_my_ekle(m, P_GRAFIK_PARCALARI[sekizde % 8]);
    p_my_ekle(m, " ");
    p_my_ekle(m, deger);
    p_my_ekle(m, "\n");
}

/* 128 x 64 bit çarpım (192 bit) ve karşılaştırma: kesin kesir eşiği için */
typedef struct { uint64_t hi; unsigned __int128 lo; } p_u192;
static p_u192 p_u192_carp(unsigned __int128 x, uint64_t y) {
    unsigned __int128 a = (unsigned __int128)(uint64_t)x * y, b = (unsigned __int128)(uint64_t)(x >> 64) * y;
    unsigned __int128 lo = a + (b << 64);
    p_u192 r = {(uint64_t)(b >> 64) + (lo < a ? 1u : 0u), lo};
    return r;
}
static int p_u192_kars(p_u192 a, p_u192 b) {
    if (a.hi != b.hi) return a.hi < b.hi ? -1 : 1;
    return a.lo < b.lo ? -1 : (a.lo > b.lo ? 1 : 0);
}

/* floor(v * 8g / en_büyük + 1/2), v ve en_büyük >= 0 kesin (tam ya da kesir): (2k - 1) * en_büyük <= 16g * v olan en büyük k */
static int64_t p_grafik_sekizde_kesir(p_kesir v, p_kesir m, int64_t g) {
    if (m.p == 0) return 0;
    unsigned __int128 a = (uint64_t)v.p, b = (uint64_t)p_kesir_payda_al(v), c = (uint64_t)m.p, d = (uint64_t)p_kesir_payda_al(m);
    p_u192 sag = p_u192_carp(a * d, (uint64_t)(16 * g));
    unsigned __int128 bc = b * c;
    int64_t alt = 0, ust = 8 * g;
    while (alt < ust) {
        int64_t k = (alt + ust + 1) / 2;
        if (p_u192_kars(p_u192_carp(bc, (uint64_t)(2 * k - 1)), sag) <= 0) alt = k;
        else ust = k - 1;
    }
    return alt;
}
"""

C_GRAFIK_GERCEK_ONDALIK = r"""/* grafik_çiz: gerçek sayı değerlerinde kesin eşik (Fraction(Decimal) ile aynı): floor((16g v + m) / (2m)) */
static int64_t p_g_grafik_sekizde(p_sayi v, p_sayi m, int64_t g) {
    if (p_sayi_sifir_mi(m)) return 0;
    p_mpd_hazirla();
    P_MPD(x); P_MPD(y); P_MPD(c); P_MPD(t); P_MPD(n); P_MPD(d); P_MPD(q);
    uint32_t st = 0;
    p_sayi_mpd(&v, &x);
    p_sayi_mpd(&m, &y);
    mpd_qset_i64_exact(&c, 16 * g, &st);
    mpd_qmul(&t, &x, &c, &p_mpd_tam, &st);
    mpd_qadd(&n, &t, &y, &p_mpd_tam, &st);
    mpd_qadd(&d, &y, &y, &p_mpd_tam, &st);
    mpd_qdivint(&q, &n, &d, &p_mpd_tam, &st);
    int64_t r = mpd_qget_i64(&q, &st);
    p_mpd_birak(&t); p_mpd_birak(&n); p_mpd_birak(&d); p_mpd_birak(&q);
    return r < 0 ? 0 : (r > 8 * g ? 8 * g : r);
}
"""

C_GRAFIK_GERCEK_DOUBLE = r"""/* grafik_çiz (--hızlı-gerçek): double değerlerle */
static int64_t p_g_grafik_sekizde(double v, double m, int64_t g) {
    if (m == 0) return 0;
    long double r = floorl(((long double)v * 16 * g + m) / (2.0L * m));
    return r < 0 ? 0 : (r > 8 * g ? 8 * g : (int64_t)r);
}
"""

C_DEGER = r"""/* ===== CSV değeri (boş | sayı | metin; karar: 2026-12-05) =====
   p_deger, csv_oku/csv_çöz alanlarını ve onlarla birleşen değerleri taşır. İşlemler calisma.islem kuralını çalışma
   anında izler; tür uyuşmazlığı iletileri derleme anında yorumlayıcının kendi islem'inden alınır (P_DEGER_HATALARI). */
enum { P_D_BOS = 0, P_D_SAYI = 1, P_D_METIN = 2 };
typedef struct { uint8_t tur; p_gercek s; const char *m; } p_deger;

static inline p_deger p_deger_bos(void) { p_deger d = {0}; return d; }
static inline p_deger p_deger_sayi(p_gercek s) { p_deger d = {0}; d.tur = P_D_SAYI; d.s = s; return d; }
static inline p_deger p_deger_metin(const char *m) { p_deger d = {0}; d.tur = P_D_METIN; d.m = m; return d; }

static const char *const P_DEGER_TUR_ADLARI[3] = {"boş", "sayı", "metin"};
static inline const char* p_deger_tur_adi(p_deger d) { return P_DEGER_TUR_ADLARI[d.tur]; }

static const char* p_egitim_metin_donustur_deger(p_deger d) {
    if (d.tur == P_D_BOS) return "boş";
    if (d.tur == P_D_SAYI) return p_egitim_metin_donustur_gercek(d.s);
    return d.m;
}
static inline void p_egitim_yazdir_deger(p_deger d) { fputs(p_egitim_metin_donustur_deger(d), stdout); }
static inline bool p_deger_dogru(p_deger d) { return d.tur == P_D_SAYI ? p_g_dogru(d.s) : (d.tur == P_D_METIN && d.m[0] != '\0'); }
static inline bool p_deger_bos_mu(p_deger d) { return d.tur == P_D_BOS || (d.tur == P_D_METIN && d.m[0] == '\0'); }

/* Python eşitliği: farklı türler eşit değildir; sayılar değerce, metinler harfi harfine */
static inline bool p_deger_esit(p_deger a, p_deger b) {
    if (a.tur != b.tur) return false;
    if (a.tur == P_D_SAYI) return p_g_esit(a.s, b.s);
    if (a.tur == P_D_METIN) return strcmp(a.m, b.m) == 0;
    return true;
}
static inline uint64_t p_egitim_hash_deger(p_deger d) {
    if (d.tur == P_D_SAYI) return p_egitim_hash_gercek(d.s);
    if (d.tur == P_D_METIN) return p_egitim_hash_str(d.m) ^ 0x5bd1e995ULL;
    return 0x9e3779b97f4a7c15ULL;
}

@HATA_TABLOSU@
static P_NORETURN void p_deger_hata(int op, p_deger a, p_deger b, int satir, int sutun) {
    p_egitim_tuzak("Çalışma Zamanı Hatası", P_DEGER_HATALARI[op][a.tur][b.tur][0], satir, sutun, P_DEGER_HATALARI[op][a.tur][b.tur][1]);
}

/* calisma.islem: + - * / // % ** (0..6) */
static p_deger p_deger_islem(p_deger a, int op, p_deger b, int satir, int sutun) {
    if (a.tur == P_D_SAYI && b.tur == P_D_SAYI) {
        switch (op) {
            case 0: return p_deger_sayi(p_g_topla(a.s, b.s, satir, sutun));
            case 1: return p_deger_sayi(p_g_cikar(a.s, b.s, satir, sutun));
            case 2: return p_deger_sayi(p_g_carp(a.s, b.s, satir, sutun));
            case 3: return p_deger_sayi(p_g_bol(a.s, b.s, satir, sutun));
            case 4: return p_deger_sayi(p_g_tamdan(p_g_tam_bol(a.s, b.s, satir, sutun)));
            case 5: return p_deger_sayi(p_g_mod(a.s, b.s, satir, sutun));
            default: return p_deger_sayi(p_g_us(a.s, b.s, satir, sutun));
        }
    }
    if (op == 0 && a.tur == P_D_METIN && b.tur == P_D_METIN) return p_deger_metin(p_egitim_metin_birlestir(a.m, b.m));
    if (op == 2) {  /* metin * tam değerli sayı: tekrar */
        if (a.tur == P_D_METIN && b.tur == P_D_SAYI && p_g_tam_mi(b.s))
            return p_deger_metin(p_egitim_metin_tekrarla(a.m, p_g_tam_yap(b.s, "", satir, sutun), satir, sutun));
        if (b.tur == P_D_METIN && a.tur == P_D_SAYI && p_g_tam_mi(a.s))
            return p_deger_metin(p_egitim_metin_tekrarla(b.m, p_g_tam_yap(a.s, "", satir, sutun), satir, sutun));
    }
    p_deger_hata(op, a, b, satir, sutun);
}

/* calisma.islem: < <= > >= (7..10); metinler Türk alfabesiyle */
static bool p_deger_kars(p_deger a, int op, p_deger b, int satir, int sutun) {
    int c;
    if (a.tur == P_D_SAYI && b.tur == P_D_SAYI) c = p_g_karsilastir(a.s, b.s);
    else if (a.tur == P_D_METIN && b.tur == P_D_METIN) c = p_egitim_metin_karsilastir(a.m, b.m, satir, sutun);
    else p_deger_hata(op, a, b, satir, sutun);
    switch (op) {
        case 7: return c < 0;
        case 8: return c <= 0;
        case 9: return c > 0;
        default: return c >= 0;
    }
}

/* calisma.tekli: -x, +x */
static p_gercek p_deger_tekli(p_deger a, bool eksi, int satir, int sutun) {
    if (a.tur != P_D_SAYI) {
        p_metin_yapici m = {0};
        p_my_ekle(&m, eksi ? "Eksi işareti (-) yalnızca sayılar için geçerlidir, " : "Artı işareti (+) yalnızca sayılar için geçerlidir, ");
        p_my_ekle(&m, p_deger_tur_adi(a));
        p_my_ekle(&m, " verildi.");
        p_egitim_tuzak("Çalışma Zamanı Hatası", m.veri, satir, sutun, NULL);
    }
    return eksi ? p_g_eksi(a.s, satir, sutun) : a.s;
}

/* sayı(değer): yerlesik_sayi */
static p_gercek p_deger_sayiya(p_deger d, int satir, int sutun) {
    if (d.tur == P_D_SAYI) return d.s;
    if (d.tur == P_D_METIN) return p_g_sayi_coz(d.m, satir, sutun);
    p_egitim_tuzak("Çalışma Zamanı Hatası", "boş türü sayıya dönüştürülemez.", satir, sutun, NULL);
}
"""

_DEGER_ONBELLEK = []


def c_deger_calisma_ani():
    """C_DEGER + tür uyuşmazlığı ileti tablosu: yorumlayıcının calisma.islem'i boş/sayı/metin örnekleriyle sınanır
    (derleme anında; iletiler yalnız tür adları içerir, değerden bağımsızdır)."""
    if _DEGER_ONBELLEK:
        return _DEGER_ONBELLEK[0]
    from petek.calisma import islem
    from petek.hata import CalismaZamaniHatasi
    ornekler = (None, Decimal("1.5"), "a")
    satirlar = []
    for op in ("+", "-", "*", "/", "//", "%", "**", "<", "<=", ">", ">="):
        tum = []
        for a in ornekler:
            ic = []
            for b in ornekler:
                try:
                    islem(a, op, b)
                    ic.append("{NULL, NULL}")
                except CalismaZamaniHatasi as h:
                    ip = f'"{c_egitim_metin_kacir(h.ipucu)}"' if h.ipucu else "NULL"
                    ic.append(f'{{"{c_egitim_metin_kacir(h.mesaj)}", {ip}}}')
            tum.append("{" + ", ".join(ic) + "}")
        satirlar.append("    {" + ", ".join(tum) + "}")
    tablo = ("/* [işleç][sol tür][sağ tür] = {ileti, ipucu}; NULL: o tür çifti için işlem geçerlidir */\n"
             "static const char *const P_DEGER_HATALARI[11][3][3][2] = {\n" + ",\n".join(satirlar) + "\n};\n")
    _DEGER_ONBELLEK.append(C_DEGER.replace("@HATA_TABLOSU@", tablo))
    return _DEGER_ONBELLEK[0]


# csv_oku/csv_çöz: @S@ sözlük türü (p_sozluk_metin__v_deger), @L@ onların listesi; kod üretiminde yerine konur
C_CSV = r"""/* csv_oku / csv_çöz (yerlesik._csv_coz ile birebir). Ayrıştırma csv.reader(io.StringIO(metin, newline=""),
   delimiter=ayraç, strict=True) ile aynıdır: satırlar "\r\n", "\r" ya da "\n" ile biter (line_num satır sayar), çift tırnaklı
   alan satır aşabilir, "" bir tırnaktır, kapanan tırnaktan sonra ayraç ya da satır sonu gelmelidir. */
enum { P_CSV_KAYIT_BASI, P_CSV_ALAN_BASI, P_CSV_ALANDA, P_CSV_TIRNAKTA, P_CSV_TIRNAKTA_TIRNAK, P_CSV_SATIR_SONU };
#define P_CSV_EOL 0xFFFFFFFFu

typedef struct { const char **alanlar; int64_t n, kap; } p_csv_kayit;

static void p_csv_ekle(p_metin_yapici *m, const char *s, size_t ls) {
    if (m->uzunluk + ls + 1 > m->kapasite) {
        size_t yeni = m->kapasite ? m->kapasite * 2 : 64;
        while (yeni < m->uzunluk + ls + 1) yeni *= 2;
        char *v = (char*)p_egitim_arena_alloc_atomik(yeni);
        if (m->uzunluk) memcpy(v, m->veri, m->uzunluk);
        m->veri = v;
        m->kapasite = yeni;
    }
    memcpy(m->veri + m->uzunluk, s, ls);
    m->uzunluk += ls;
    m->veri[m->uzunluk] = '\0';
}

static void p_csv_alan_kaydet(p_csv_kayit *k, p_metin_yapici *alan) {
    if (k->n >= k->kap) {
        int64_t yk = k->kap ? k->kap * 2 : 8;
        const char **ya = (const char**)p_egitim_arena_alloc((size_t)yk * sizeof(const char*));
        if (k->n) memcpy(ya, k->alanlar, (size_t)k->n * sizeof(const char*));
        k->alanlar = ya;
        k->kap = yk;
    }
    k->alanlar[k->n++] = alan->veri ? alan->veri : "";
    p_metin_yapici bos = {0};
    *alan = bos;
}

/* Bir kayıt okur (csv reader __next__). Döndürür: 1 kayıt, 0 girdi bitti, -1 biçim hatası (*satir_sayaci hatalı satır). */
static int p_csv_kayit_oku(const char *s, size_t n, size_t *konum, uint32_t ayrac, p_csv_kayit *k, int64_t *satir_sayaci) {
    int durum = P_CSV_KAYIT_BASI;
    p_metin_yapici alan = {0};
    k->n = 0;
    for (;;) {
        if (*konum >= n) return durum == P_CSV_TIRNAKTA ? -1 : 0;  /* "unexpected end of data" */
        size_t bas = *konum, son = bas;
        while (son < n && s[son] != '\n' && s[son] != '\r') son++;
        if (son < n) son += (s[son] == '\r' && son + 1 < n && s[son + 1] == '\n') ? 2 : 1;
        *konum = son;
        (*satir_sayaci)++;
        const char *p = s + bas;
        for (;;) {
            const char *onceki = p;
            uint32_t c = P_CSV_EOL;
            if (p < s + son) c = p_utf8_sonraki_cp_on(&p);
            switch (durum) {
                case P_CSV_KAYIT_BASI:
                    if (c == P_CSV_EOL) break;
                    if (c == '\n' || c == '\r') { durum = P_CSV_SATIR_SONU; break; }
                    durum = P_CSV_ALAN_BASI;
                    /* fall through */
                case P_CSV_ALAN_BASI:
                    if (c == '\n' || c == '\r' || c == P_CSV_EOL) { p_csv_alan_kaydet(k, &alan); durum = c == P_CSV_EOL ? P_CSV_KAYIT_BASI : P_CSV_SATIR_SONU; }
                    else if (c == '"') durum = P_CSV_TIRNAKTA;
                    else if (c == ayrac) p_csv_alan_kaydet(k, &alan);
                    else { p_csv_ekle(&alan, onceki, (size_t)(p - onceki)); durum = P_CSV_ALANDA; }
                    break;
                case P_CSV_ALANDA:
                    if (c == '\n' || c == '\r' || c == P_CSV_EOL) { p_csv_alan_kaydet(k, &alan); durum = c == P_CSV_EOL ? P_CSV_KAYIT_BASI : P_CSV_SATIR_SONU; }
                    else if (c == ayrac) { p_csv_alan_kaydet(k, &alan); durum = P_CSV_ALAN_BASI; }
                    else p_csv_ekle(&alan, onceki, (size_t)(p - onceki));
                    break;
                case P_CSV_TIRNAKTA:
                    if (c == P_CSV_EOL) ;
                    else if (c == '"') durum = P_CSV_TIRNAKTA_TIRNAK;
                    else p_csv_ekle(&alan, onceki, (size_t)(p - onceki));
                    break;
                case P_CSV_TIRNAKTA_TIRNAK:
                    if (c == '"') { p_csv_ekle(&alan, onceki, (size_t)(p - onceki)); durum = P_CSV_TIRNAKTA; }
                    else if (c == ayrac) { p_csv_alan_kaydet(k, &alan); durum = P_CSV_ALAN_BASI; }
                    else if (c == '\n' || c == '\r' || c == P_CSV_EOL) { p_csv_alan_kaydet(k, &alan); durum = c == P_CSV_EOL ? P_CSV_KAYIT_BASI : P_CSV_SATIR_SONU; }
                    else return -1;  /* "',' expected after '"'" */
                    break;
                default:  /* P_CSV_SATIR_SONU */
                    if (c == '\n' || c == '\r') ;
                    else if (c == P_CSV_EOL) durum = P_CSV_KAYIT_BASI;
                    else return -1;
                    break;
            }
            if (c == P_CSV_EOL) break;
        }
        if (durum == P_CSV_KAYIT_BASI) return 1;
    }
}

static inline bool p_csv_dolu_mu(const char *a) { return p_egitim_metin_kirp(a)[0] != '\0'; }

/* _csv_alan_degeri: kırpılmış alan boşsa boş; -?rakamlar (baştaki sıfırsız) tam, -?rakamlar<ondalık>rakamlar ondalık; gerisi metin */
static p_deger p_csv_alan_degeri(const char *ham, char ondalik, int satir, int sutun) {
    const char *a = p_egitim_metin_kirp(ham);
    if (!a[0]) return p_deger_bos();
    const char *g = a[0] == '-' ? a + 1 : a;
    size_t tb = 0;
    while (g[tb] >= '0' && g[tb] <= '9') tb++;
    if (tb == 0 || (tb > 1 && g[0] == '0')) return p_deger_metin(a);
    p_gercek v;
    if (g[tb] == '\0') {
        if (!p_g_sayi_dene(a, &v, satir, sutun)) return p_deger_metin(a);
        return p_deger_sayi(v);
    }
    if (g[tb] != ondalik) return p_deger_metin(a);
    size_t kb = 0;
    while (g[tb + 1 + kb] >= '0' && g[tb + 1 + kb] <= '9') kb++;
    if (kb == 0 || g[tb + 1 + kb] != '\0') return p_deger_metin(a);
    size_t n = strlen(a);
    char *d = (char*)p_egitim_arena_alloc_atomik(n + 1);
    memcpy(d, a, n + 1);
    d[(size_t)(g - a) + tb] = '.';
    if (!p_g_sayi_dene(d, &v, satir, sutun)) return p_deger_metin(a);
    return p_deger_sayi(v);
}

static P_NORETURN void p_csv_hata(const char *kaynak, const char *orta, const char *son, const char *ipucu, int satir, int sutun) {
    p_metin_yapici m = {0};
    p_my_ekle(&m, kaynak);
    p_my_ekle(&m, orta);
    p_my_ekle(&m, son);
    p_egitim_tuzak("Çalışma Zamanı Hatası", m.veri, satir, sutun, ipucu);
}

static @L@* p_csv_coz(const char *metin, size_t uz, const char *ayrac_m, const char *islev_adi, const char *dosya_yolu, int satir, int sutun) {
    p_metin_yapici km = {0};
    if (dosya_yolu) { p_my_ekle(&km, "'"); p_my_ekle(&km, dosya_yolu); p_my_ekle(&km, "' dosyasının"); }
    else p_my_ekle(&km, "CSV metninin");
    const char *kaynak = km.veri;
    uint32_t ayrac = 0;
    if (ayrac_m) {
        const char *q = ayrac_m;
        if (*q) ayrac = p_utf8_sonraki_cp_on(&q);
        if (!*ayrac_m || *q || ayrac == '"' || ayrac == '\r' || ayrac == '\n') {
            p_metin_yapici m = {0};
            p_my_ekle(&m, "'");
            p_my_ekle(&m, islev_adi);
            p_my_ekle(&m, "' ayracı tek karakterlik bir metin olmalıdır (ör. \",\" ya da \";\").");
            p_egitim_tuzak("Çalışma Zamanı Hatası", m.veri, satir, sutun, NULL);
        }
    }
    if (uz >= 3 && (unsigned char)metin[0] == 0xEF && (unsigned char)metin[1] == 0xBB && (unsigned char)metin[2] == 0xBF) {
        metin += 3;
        uz -= 3;
    }
    if (memchr(metin, '\0', uz)) p_csv_hata(kaynak, " içinde NUL karakteri var; CSV metni olarak okunamadı.", "", NULL, satir, sutun);
    /* Excel'in ayraç bildirimi: ilk satır "sep=;" ise ayraç odur ve satır veriden sayılmaz */
    const char *sn = memchr(metin, '\n', uz);
    size_t ilk_uz = sn ? (size_t)(sn - metin) : uz;
    int64_t kayma = 0;
    {
        const char *ilk = p_egitim_metin_kirp(p_egitim_metin_kopya(metin, ilk_uz));
        if (p_egitim_metin_uzunluk(ilk) == 5 && (ilk[0] | 32) == 's' && (ilk[1] | 32) == 'e' && (ilk[2] | 32) == 'p' && ilk[3] == '=') {
            if (!ayrac_m) { const char *q = ilk + 4; ayrac = p_utf8_sonraki_cp_on(&q); }
            size_t atla = sn ? ilk_uz + 1 : uz;
            metin += atla;
            uz -= atla;
            sn = memchr(metin, '\n', uz);
            ilk_uz = sn ? (size_t)(sn - metin) : uz;
            kayma = 1;
        }
    }
    if (!ayrac) {
        int64_t say[3] = {0, 0, 0};
        for (size_t i = 0; i < ilk_uz; i++) {
            if (metin[i] == ',') say[0]++;
            else if (metin[i] == ';') say[1]++;
            else if (metin[i] == '\t') say[2]++;
        }
        ayrac = ',';
        if (say[1] > say[0] && say[1] >= say[2]) ayrac = ';';
        else if (say[2] > say[0] && say[2] > say[1]) ayrac = '\t';
    }
    char ondalik = ayrac == ';' ? ',' : '.';
    /* kayıtlar: tümüyle boş olanlar atlanır */
    int64_t satir_sayaci = 0, kayit_sayisi = 0, kayit_kap = 16;
    p_csv_kayit *kayitlar = (p_csv_kayit*)p_egitim_arena_alloc((size_t)kayit_kap * sizeof(p_csv_kayit));
    int64_t *satir_nolari = (int64_t*)p_egitim_arena_alloc_atomik((size_t)kayit_kap * sizeof(int64_t));
    size_t konum = 0;
    for (;;) {
        p_csv_kayit k = {0};
        int r = p_csv_kayit_oku(metin, uz, &konum, ayrac, &k, &satir_sayaci);
        if (r < 0) {
            char no[32];
            snprintf(no, sizeof(no), " %" PRId64 ". ", satir_sayaci + kayma);
            p_csv_hata(kaynak, no, "satırı CSV biçimine uymuyor.",
                       "Tırnak içindeki alanlarda tırnağın kapandığından emin ol; alanın içindeki tırnak \"\" diye yazılır.", satir, sutun);
        }
        if (r == 0) break;
        bool dolu = false;
        for (int64_t i = 0; i < k.n && !dolu; i++) dolu = p_csv_dolu_mu(k.alanlar[i]);
        if (!dolu) continue;
        if (kayit_sayisi >= kayit_kap) {
            int64_t yk = kayit_kap * 2;
            p_csv_kayit *yk_ = (p_csv_kayit*)p_egitim_arena_alloc((size_t)yk * sizeof(p_csv_kayit));
            int64_t *yn = (int64_t*)p_egitim_arena_alloc_atomik((size_t)yk * sizeof(int64_t));
            memcpy(yk_, kayitlar, (size_t)kayit_sayisi * sizeof(p_csv_kayit));
            memcpy(yn, satir_nolari, (size_t)kayit_sayisi * sizeof(int64_t));
            kayitlar = yk_;
            satir_nolari = yn;
            kayit_kap = yk;
        }
        kayitlar[kayit_sayisi] = k;
        satir_nolari[kayit_sayisi++] = satir_sayaci + kayma;
    }
    @L@ *sonuc = p_liste_@SE@_yeni(kayit_sayisi > 1 ? kayit_sayisi - 1 : 1);
    if (kayit_sayisi == 0) return sonuc;
    /* başlık: kırpılmış adlar; sondaki boş adlar atılır; boş ya da tekrarlanan ad hatadır */
    p_csv_kayit *b = &kayitlar[0];
    int64_t na = b->n;
    const char **anahtarlar = (const char**)p_egitim_arena_alloc((size_t)(na > 0 ? na : 1) * sizeof(const char*));
    for (int64_t i = 0; i < na; i++) anahtarlar[i] = p_egitim_metin_kirp(b->alanlar[i]);
    while (na > 0 && !anahtarlar[na - 1][0]) na--;
    for (int64_t i = 0; i < na; i++)
        if (!anahtarlar[i][0]) p_csv_hata(kaynak, " başlık satırında adı boş bir sütun var.", "", "Başlık satırındaki her sütuna bir ad ver.", satir, sutun);
    for (int64_t i = 0; i < na; i++)
        for (int64_t j = 0; j < i; j++)
            if (strcmp(anahtarlar[i], anahtarlar[j]) == 0) {
                p_metin_yapici m = {0};
                p_my_ekle(&m, " başlık satırında '");
                p_my_ekle(&m, anahtarlar[i]);
                p_my_ekle(&m, "' sütunu birden çok kez geçiyor.");
                p_csv_hata(kaynak, m.veri, "", "Her sütunun adı ayrı olmalı; satırlar bu adlarla sözlüğe dönüşür.", satir, sutun);
            }
    for (int64_t r = 1; r < kayit_sayisi; r++) {
        p_csv_kayit *k = &kayitlar[r];
        for (int64_t i = na; i < k->n; i++) {
            if (p_csv_dolu_mu(k->alanlar[i])) {
                char m[160];
                snprintf(m, sizeof(m), " %" PRId64 ". satırında %" PRId64 " alan var; başlıkta %" PRId64 " sütun var.", satir_nolari[r], k->n, na);
                p_csv_hata(kaynak, m, "", "Alanın içinde ayraç geçiyorsa alanı tırnak içine al: \"Ankara, Türkiye\".", satir, sutun);
            }
        }
        @S@ *s = @S@_yeni(na);
        for (int64_t i = 0; i < na; i++)
            @S@_yaz(s, anahtarlar[i], i < k->n ? p_csv_alan_degeri(k->alanlar[i], ondalik, satir, sutun) : p_deger_bos());
        p_liste_@SE@_ekle(sonuc, s);
    }
    return sonuc;
}
"""

C_KESIR_LISTE = r"""/* Kesir listesi: toplam/çarpım (0 ve 1'den başlayan islem zinciri), en_büyük/en_küçük (ilk en iyi öğe) */
static p_kesir p_liste_kesir_toplam(p_liste_kesir *l, int satir, int sutun) {
    p_kesir t = p_kesir_tamdan(0);
    for (int64_t i = 0; l && i < l->uzunluk; i++) t = p_kesir_topla(t, l->elemanlar[i], satir, sutun);
    return t;
}

static p_kesir p_liste_kesir_en_buyuk(p_liste_kesir *l, int satir, int sutun) {
    if (!l || l->uzunluk == 0) p_egitim_tuzak("Çalışma Zamanı Hatası", "Boş dizide 'en_büyük' eleman bulunamaz.", satir, sutun, NULL);
    p_kesir m = l->elemanlar[0];
    for (int64_t i = 1; i < l->uzunluk; i++) if (p_kesir_karsilastir(l->elemanlar[i], m) > 0) m = l->elemanlar[i];
    return m;
}

static p_kesir p_liste_kesir_en_kucuk(p_liste_kesir *l, int satir, int sutun) {
    if (!l || l->uzunluk == 0) p_egitim_tuzak("Çalışma Zamanı Hatası", "Boş dizide 'en_küçük' eleman bulunamaz.", satir, sutun, NULL);
    p_kesir m = l->elemanlar[0];
    for (int64_t i = 1; i < l->uzunluk; i++) if (p_kesir_karsilastir(l->elemanlar[i], m) < 0) m = l->elemanlar[i];
    return m;
}"""

_EK_TABLO_ONBELLEK = []


def c_ek_yardimcilari():
    """ek çalışma anı + str.isalpha/isdigit/isdecimal aralık tabloları (derleyen Python'dan; yorumlayıcıyla aynı)."""
    if _EK_TABLO_ONBELLEK:
        return _EK_TABLO_ONBELLEK[0]

    def araliklar(f):
        sonuc, bas = [], None
        for cp in range(128, 0x110000):
            ok = not (0xD800 <= cp <= 0xDFFF) and f(chr(cp))
            if ok and bas is None:
                bas = cp
            elif not ok and bas is not None:
                sonuc.append((bas, cp - 1))
                bas = None
        if bas is not None:
            sonuc.append((bas, 0x10FFFF))
        return sonuc

    ondalik = []
    for bas, son in araliklar(str.isdecimal):
        b = bas
        for cp in range(bas + 1, son + 2):
            if cp > son or unicodedata.decimal(chr(cp)) != unicodedata.decimal(chr(cp - 1)) + 1:
                if unicodedata.decimal(chr(b)) != 0:
                    raise RuntimeError("ek tablosu: 0 ile başlamayan ondalık rakam aralığı")
                ondalik.append((b, cp - 1))
                b = cp

    def tablo(ad, aralik):
        satirlar = ", ".join(f"{{0x{b:X}u, 0x{s:X}u}}" for b, s in aralik)
        return f"static const p_kod_araligi {ad}[] = {{{satirlar}}};"

    # Ek sözcük listeleri yorumlayıcıdakilerden üretilir (tek kaynak: yerlesik.py)
    from petek.yerlesik import (_YUMUSAMAYAN_KELIMELER, _YUMUSAYAN_TEK_HECELILER, _INCE_EK_ALAN_KELIMELER,
                                _UNLU_DUSUREN_KELIMELER, _SOZCUK_SONU_UNSUZ_CIFTLERI)

    def metin_dizisi(ad, kume):
        ogeler = sorted(kume)
        satirlar = ",\n".join("    " + ", ".join(f'"{s}"' for s in ogeler[i:i + 12]) for i in range(0, len(ogeler), 12))
        return f"static const char *const {ad}[] = {{\n{satirlar}}};"

    ek_tablolari = "\n".join([
        metin_dizisi("P_EK_YUMUSAMAYAN", _YUMUSAMAYAN_KELIMELER),
        metin_dizisi("P_EK_YUMUSAYAN_TEK", _YUMUSAYAN_TEK_HECELILER),
        metin_dizisi("P_EK_INCE_ALAN", _INCE_EK_ALAN_KELIMELER),
        metin_dizisi("P_EK_UNLU_DUSUREN", _UNLU_DUSUREN_KELIMELER),
        metin_dizisi("P_EK_UNSUZ_CIFTLERI", _SOZCUK_SONU_UNSUZ_CIFTLERI),
    ])

    kod = "\n".join([
        "typedef struct { uint32_t bas, son; } p_kod_araligi;",
        tablo("p_py_harf_araliklari", araliklar(str.isalpha)),
        tablo("p_py_rakam_araliklari", araliklar(str.isdigit)),
        tablo("p_py_ondalik_araliklari", ondalik),
        C_EK.replace("/*@EK_TABLOLARI@*/", ek_tablolari, 1),
    ])
    _EK_TABLO_ONBELLEK.append(kod)
    return kod


class CEgitimUretici:
    """
    Petek eğitim kipi kodunu tek bir C11 kaynak koduna derler.
    Tür çıkarımı motorunun (TurCikarici) notladığı AST'yi kullanır. Kurallar:
    - Bir işlev örneğinin gövdesi üretilmeden önce o örneğin düğüm notları geri yüklenir.
    - Değerlendirme sırası yorumlayıcıdaki gibi soldan sağadır: işlenenlerden biri yan etkiliyse
      (kullanıcı işlevi, ekle, çıkar ...) işlenenler sırayla geçici değişkenlere alınır; C'de
      argümanların değerlendirme sırası belirsizdir.
    - Koşullar ve 've'/'veya' yorumlayıcının doğruluk kuralını izler (0, 0.0, "", [] yanlış);
      've'/'veya' işlenenlerden birini döndürür.
    """
    def __init__(self, ast, tur_cikarici, dosya_adi="<kod>", kaynak_kod="", hizli_gercek=False):
        self.ast = ast
        # Gerçek sayılar: varsayılan ondalık (libmpdec, yorumlayıcıyla birebir); --hızlı-gerçek ile double
        self.ondalik = not hizli_gercek
        self.mpdec_gerekir = False
        self.tc = tur_cikarici
        self.dosya_adi = dosya_adi
        self.kaynak_kod = kaynak_kod
        self.kaynak_dosyalari = getattr(tur_cikarici, "kaynak_dosyalari", None) or [
            (dosya_adi, kaynak_kod.splitlines() if kaynak_kod else [])
        ]
        self.cok_dosyali = len(self.kaynak_dosyalari) > 1
        self.satirlar = self.kaynak_dosyalari[0][1]
        self.girinti = 1
        self.gecici_sayac = 0
        self.aktif_islev = None
        self.aktif_kisa = None
        # Yorumlayıcının kapsam uyarıları {(dosya, satır, ad): None} (ekleme sıralı); derleme sırasında bir kez yazılır
        self.kapsam_uyarilari = {}
        self.ic_adlar = []  # küme kurucu değişkenleri (C'de iç blokta bildirilir)
        self.kutulu_ic_adlar = set()  # yakalanan (arena kutulu) küme kurucu değişken adları
        self.liste_esit_fonklar = {}  # (s_etiket, g_etiket) -> C fonksiyon kodu
        self.esit_prototipleri = []   # öz-yinelemeli/karşılıklı eşitlik ön bildirimleri
        self.ek_yardimcilar = {}  # ad -> C kodu (yalnız kullanılan Aşama 3.1b+ yardımcıları)
        self.kopya_prototipleri = []  # öz-yinelemeli/karşılıklı kalıp kopyalama ön bildirimleri
        # Aşama 3.3: dene/yakala — açık dene çerçeveleri [(C adı, açıldığı döngü derinliği)], döngü derinliği, yakala iletisi
        self.dene_yigini = []
        self.dongu_derinligi = 0
        self.aktif_yakala_iletisi = None
        # Aşama 3.2b: varsayılan parametre ifadeleri tanım ortamında (küresel) hesaplanan C işlevleri
        self.varsayilan_thunklari = {}   # id(düğüm) -> C işlev adı
        self.varsayilan_bekleyen = []    # [(ad, düğüm)] gövdesi henüz üretilmemiş thunk'lar
        self._ortaklik_gecici_adlari = {}  # id(OrtaklikGeciciDugumu) -> C geçici değişken adı

    # ------------------------------------------------------------------
    # Yardımcılar
    # ------------------------------------------------------------------

    def _yeni_gecici(self, on="t"):
        self.gecici_sayac += 1
        return f"_{on}_{self.gecici_sayac}"

    def _bosluk(self):
        return "    " * self.girinti

    @staticmethod
    def _tur(e):
        t = getattr(e, "cikarilan_tur", None)
        return t if t is not None else TamTur()

    @staticmethod
    def _sabit_mi(e):
        return isinstance(e, (SayiDugumu, MetinDugumu, MantikDugumu, BosDugumu, OrtaklikGeciciDugumu))

    @staticmethod
    def _ilk_deger(tur):
        if isinstance(tur, GercekTur): return "P_G_SIFIR"
        if isinstance(tur, KesirTur): return "((p_kesir){0, 0})"
        if isinstance(tur, DegerTur): return "((p_deger){0})"
        if isinstance(tur, MantikTur): return "false"
        if isinstance(tur, MetinTur): return '""'
        if isinstance(tur, (ListeTur, KumeTur, SozlukTur, KayitSozlukTur, IslevTur, KalipTur)): return "NULL"
        if isinstance(tur, BosDegerTur): return "((uint8_t)0)"
        if isinstance(tur, BelkiTur): return f"((p_belki_{tur.ic_tur.etiket()}){{ .var_mi = false }})"
        return "0"

    @classmethod
    def _donusturulebilir_mi(cls, kaynak, hedef):
        if kaynak is None or hedef is None:
            return False
        if kaynak.c_tur() == hedef.c_tur():
            return True
        if isinstance(hedef, (GercekTur, KesirTur)) and isinstance(kaynak, (TamTur, BosTur)):
            return True
        if isinstance(hedef, DegerTur):
            return isinstance(belkisiz(kaynak), (BosTur, TamTur, GercekTur, MetinTur, BosDegerTur, DegerTur))
        if isinstance(kaynak, BosTur):
            return True
        if isinstance(hedef, BelkiTur):
            if isinstance(kaynak, BosDegerTur):
                return True
            if isinstance(kaynak, BelkiTur):
                return cls._donusturulebilir_mi(kaynak.ic_tur, hedef.ic_tur)
            return cls._donusturulebilir_mi(kaynak, hedef.ic_tur)
        return False

    def _donustur(self, kod, kaynak, hedef):
        """tam -> gerçek, T / boş -> belki[T], BosTur -> herhangi bir hedef."""
        if hedef is None or kaynak is None:
            return kod
        if isinstance(hedef, DegerTur) and not isinstance(kaynak, DegerTur):
            # CSV değeri: tam/gerçek -> sayı, metin -> metin, boş -> boş (belki: içi ya da boş)
            if isinstance(kaynak, (TamTur, BosTur)):
                return f"p_deger_sayi(p_g_tamdan({kod}))"
            if isinstance(kaynak, GercekTur):
                return f"p_deger_sayi({kod})"
            if isinstance(kaynak, MetinTur):
                return f"p_deger_metin({kod})"
            if isinstance(kaynak, BosDegerTur):
                return f"({{ (void)({kod}); p_deger_bos(); }})"
            if isinstance(kaynak, BelkiTur):
                vb = self._yeni_gecici("db")
                ic = self._donustur(f"{vb}.deger", kaynak.ic_tur, hedef)
                return f"({{ {kaynak.c_tur()} {vb} = ({kod}); {vb}.var_mi ? ({ic}) : p_deger_bos(); }})"
            raise TurCikarimHatasi(f"{kaynak} türü CSV değerine derlemede dönüştürülemiyor")
        if isinstance(kaynak, BosTur) and not isinstance(hedef, (TamTur, BosTur)):
            if isinstance(hedef, GercekTur):
                return f"p_g_tamdan({kod})"
            if isinstance(hedef, KesirTur):
                return f"p_kesir_tamdan({kod})"
            return f"({{ (void)({kod}); ({hedef.c_tur()}){self._ilk_deger(hedef)}; }})"
        if isinstance(hedef, GercekTur) and isinstance(kaynak, (TamTur, BosTur)):
            return f"p_g_tamdan({kod})"
        if isinstance(hedef, KesirTur) and isinstance(kaynak, TamTur):
            return f"p_kesir_tamdan({kod})"
        if isinstance(hedef, BelkiTur):
            h_tag = hedef.ic_tur.etiket()
            if isinstance(kaynak, BosDegerTur):
                return f"({{ (void)({kod}); ((p_belki_{h_tag}){{ .var_mi = false }}); }})"
            if isinstance(kaynak, BelkiTur):
                if kaynak.ic_tur.c_tur() == hedef.ic_tur.c_tur():
                    return kod
                vb = self._yeni_gecici("bt")
                ic = self._donustur(f"{vb}.deger", kaynak.ic_tur, hedef.ic_tur)
                return f"({{ {kaynak.c_tur()} {vb} = ({kod}); {vb}.var_mi ? ((p_belki_{h_tag}){{ .var_mi = true, .deger = {ic} }}) : ((p_belki_{h_tag}){{ .var_mi = false }}); }})"
            ic = self._donustur(kod, kaynak, hedef.ic_tur)
            return f"((p_belki_{h_tag}){{ .var_mi = true, .deger = ({ic}) }})"
        return kod

    @staticmethod
    def _tur_tr_adi(tur):
        if isinstance(tur, (TamTur, GercekTur)): return "sayı"
        if isinstance(tur, MetinTur): return "metin"
        if isinstance(tur, MantikTur): return "mantık"
        if isinstance(tur, ListeTur): return "dizi"
        if isinstance(tur, (SozlukTur, KayitSozlukTur)): return "sözlük"
        if isinstance(tur, KumeTur): return "küme"
        if isinstance(tur, IslevTur): return "işlev"
        if isinstance(tur, KalipTur): return f"hücre<{tur.gorunen_ad}>"
        if isinstance(tur, BosDegerTur): return "boş"
        return "değer"

    def _belki_ac(self, kod, tur, mesaj, ipucu, satir, sutun):
        """BelkiTur(T) değerini açar; boş ise yorumlayıcı iletisiyle tuzak atar."""
        if not isinstance(tur, BelkiTur):
            return kod
        vb = self._yeni_gecici("ba")
        m = c_egitim_metin_kacir(mesaj)
        ip = f'"{c_egitim_metin_kacir(ipucu)}"' if ipucu else "NULL"
        return (
            f'({{ {tur.c_tur()} {vb} = ({kod}); '
            f'if (!{vb}.var_mi) p_egitim_tuzak("Çalışma Zamanı Hatası", "{m}", {satir}, {sutun}, {ip}); '
            f'{vb}.deger; }})'
        )

    def _g_sabit(self, deger, dugum=None):
        """Gerçek sayı sabiti. Ondalık arka uçta Decimal'in kesin katsayısı ve üssü (yorumlayıcıdaki gibi
        yazıldığı haliyle: 3.0 -> katsayı 30, üs -1); double arka uçta en yakın double."""
        if not self.ondalik:
            import math
            f = float(deger)
            if not math.isfinite(f):
                raise TurCikarimHatasi("gerçek sayı sabiti double aralığına sığmıyor", satir=getattr(dugum, "satir", None))
            return repr(f)
        d = deger if isinstance(deger, Decimal) else Decimal(str(deger))
        isaret, rakamlar, us = d.as_tuple()
        if not isinstance(us, int):
            raise TurCikarimHatasi("özel ondalık sabit (sonsuz/NaN) derlemede desteklenmiyor", satir=getattr(dugum, "satir", None))
        if us > 999999 or us < -999999:
            raise TurCikarimHatasi("ondalık sabit üssü derleme sınırını aşıyor", satir=getattr(dugum, "satir", None))
        katsayi = int("".join(str(r) for r in rakamlar) or "0")
        if katsayi >= 10 ** 38:
            raise TurCikarimHatasi("38 basamaktan uzun ondalık sabit derlemede desteklenmiyor", satir=getattr(dugum, "satir", None))
        k0, k1 = katsayi % (10 ** 19), katsayi // (10 ** 19)
        return f"((p_sayi){{.t = 0, .k = {{{k0}ULL, {k1}ULL}}, .us = {us}, .tur = 1, .isaret = {isaret}}})"

    @staticmethod
    def _sarmala(on, ifade):
        return f"({{ {on} {ifade}; }})" if on else ifade

    def _yerel_mi(self, ad):
        return self.aktif_islev is not None and ad in self.aktif_islev.yerel_turler

    def _c_ad(self, ad):
        """Değişkenin bu bağlamdaki C adı. Modül düzeyindeki bir adı 'değişken' ile gölgeleyen yerel ayrı ad
        alır (küresel de erişilebilir kalsın: yerel atanmadan önce yorumlayıcı küreseli okur)."""
        if ad in self.ic_adlar:
            return c_ad_donustur(ad)
        o = self.aktif_islev
        if o is not None and ad in self.tc.golge_adlari.get(o.ad, ()):
            return c_ad_donustur(ad) + "__y"
        return c_ad_donustur(ad)

    def _bayrak_adi(self, ad):
        """Adın bu bağlamdaki 'atandı' bayrağı; bayraksız değişkende None."""
        if ad in self.ic_adlar:
            return None
        if self._yerel_mi(ad):
            if ad in self.tc.yerel_bayrak.get(self.aktif_islev.ad, ()):
                return self._c_ad(ad) + "__a"
            return None
        if ad in self.tc.kuresel_bayrak:
            return c_ad_donustur(ad) + "__a"
        return None

    def _nitelik_yok_kodu(self, kb, kalip_tur, alici_kodu, ad, satir, sutun, sonuc_tur):
        """Kalıpta olmayan ad okunuyor ya da çağrılıyor: yorumlayıcının nitelik hatası (alıcı önce hesaplanır).
        Kurucuda sonradan eklenen alanı olan kalıpta ipucunu (öneri + örnekteki adlar) çalışma anı kurar; yoksa sabittir."""
        a_kac = c_egitim_metin_kacir(ad)
        if kb.kurucu_alan_adlari:
            vo = self._yeni_gecici("ko")
            return (f'({{ {kalip_tur.c_tur()} {vo} = {alici_kodu}; '
                    f'p_{kalip_tur.etiket()}_eksik_alan({vo}, "{a_kac}", {satir}, {sutun}); {self._ilk_deger(sonuc_tur)}; }})')
        mesaj = c_egitim_metin_kacir(f"'{kb.gorunen_ad}' nesnesinde '{ad}' adında bir özellik veya metot bulunamadı.")
        ipucu = c_egitim_metin_kacir(nitelik_bulunamadi_ipucu(ad, list(kb.tum_alan_adlari) + list(kb.metotlar)))
        return (f'({{ (void)({alici_kodu}); p_egitim_tuzak("Çalışma Zamanı Hatası", "{mesaj}", {satir}, {sutun}, "{ipucu}"); '
                f'{self._ilk_deger(sonuc_tur)}; }})')

    @staticmethod
    def _islev_degil_konumu(e):
        """'bir işlev değildir' hatasının konumu: zincir çağrısında (a()ince(f)) işleyicinin, öteki çağrılarda çağrının
        (yorumlayıcıdaki gibi)."""
        if getattr(e, "zincir_isleyici_cagrisi", False):
            return e.hedef.satir, e.hedef.sutun
        return e.satir, e.sutun

    def _belki_islev_degeri_cagri(self, e, hedef_d, hedef_turu, args, ufcs_sira):
        """Boş olabilen işlev değerinin çağrısı (f(x), x.f(), a()ince(f)). Yorumlayıcı hedefi okuyunca çağrılabilir mi
        diye bakar, argümanları ancak ondan sonra değerlendirir: boş denetimi argümanlardan önce yapılır (argümanların
        yan etkileri ve hataları görünmez). x.f()'de alıcı ondan da önce hesaplanır; f boşsa yorumlayıcı UFCS'ye geçmez,
        alıcının nitelik hatasını verir (_alici_nitelik_tuzagi)."""
        hedef_ic = hedef_turu.ic_tur
        parcalar = []
        if ufcs_sira:
            alici_d = args[0]
            at = self._tur(alici_d)
            va = self._yeni_gecici("ua")
            parcalar.append(f"{at.c_tur()} {va} = ({self._ifade_uret(alici_d)});")
            ad = e.hedef.nitelik
            # f boşsa yorumlayıcı ortaklık adında (x_daş) ortaklık çağrısına, 'eklen'de tanımsız ad hatasına geçer
            tuzak = None if ortaklik_koku(ad) is not None or ad == "eklen" else self._alici_nitelik_tuzagi(e, alici_d, va, at)
            if tuzak is None:
                raise TurCikarimHatasi(
                    f"boş olabilen '{ad}' işlev değerinin '.{ad}()' biçiminde çağrısı bu alıcıyla derlemede desteklenmiyor",
                    satir=e.satir,
                )
            vb = self._yeni_gecici("ba")
            parcalar.append(f"{hedef_turu.c_tur()} {vb} = ({self._ifade_uret(hedef_d)});")
            parcalar.append(f"if (!{vb}.var_mi) {{ {tuzak} }}")
            hk_kod = f"{vb}.deger"
            alici_arg = [self._donustur(va, at, hedef_ic.param_turleri[0])]
            kalan = list(zip(args[1:], hedef_ic.param_turleri[1:]))
        else:
            if isinstance(hedef_d, DegiskenDugumu):
                g_ad = getattr(hedef_d, "cagri_gorunen_ad", None) or self.tc.degisken_gorunen_adlari.get(hedef_d.ad, hedef_d.ad)
                ipucu = islev_degil_ipucu(g_ad)  # yerleşik adlı değişken (uzunluk = boş) yerleşiği örter
            else:
                # Yorumlayıcı: nitelikte niteliğin adı, öteki ifadelerde (l[0](), g()()) 'işlev'
                g_ad = hedef_d.nitelik if isinstance(hedef_d, NitelikErisimDugumu) else "işlev"
                ipucu = islev_degil_ipucu()
            S, C = self._islev_degil_konumu(e)
            hk_kod = self._belki_ac(self._ifade_uret(hedef_d), hedef_turu, f"'{g_ad}' bir işlev değildir (boş türünde).",
                                    ipucu, S, C)
            alici_arg = []
            kalan = list(zip(args, hedef_ic.param_turleri))
        vfn = self._yeni_gecici("f")
        parcalar.append(f"{hedef_ic.c_tur()} {vfn} = ({hk_kod});")
        on, kodlar = self._sirala([(a, self._ifade_uret(a, pt), pt) for a, pt in kalan])
        if on:
            parcalar.append(on)
        cagri_args = [f"{vfn}->ortam"] + alici_arg + kodlar
        return f"({{ {' '.join(parcalar)} {vfn}->fn({', '.join(cagri_args)}); }})"

    def _alici_nitelik_tuzagi(self, e, alici_d, va, at, deger_konumu=False):
        """x.ad(...) çağrısında ad ne x'in niteliği ne de çağrılabilir bir değer (tanımsız ya da boş işlev değeri):
        yorumlayıcı argümanlara geçmeden alıcının nitelik hatasını x.ad'ın konumunda verir (calisma.nitelik_al; sözlükte
        nokta çağrısının kendi iletisi). va: alıcının değerini tutan geçici, at: türü. deger_konumu: x.ad değer olarak
        okunuyor (a()ince(x.ad)): sözlükte nokta erişiminin iletisi. Döndürülen C deyimi tuzak atar; iletisi derleme
        anında kurulamayan alıcıda None."""
        ad = e.hedef.nitelik
        S, C = e.hedef.satir, e.hedef.sutun

        def tuzak(mesaj, ipucu=None):
            ip = f'"{c_egitim_metin_kacir(ipucu)}"' if ipucu else "NULL"
            return f'p_egitim_tuzak("Çalışma Zamanı Hatası", "{c_egitim_metin_kacir(mesaj)}", {S}, {C}, {ip});'

        def erisilemez(t_ad):
            return tuzak(f"'{t_ad}' nesnesinde nitelik erişimi yapılamaz.")

        def dolu(t, kod):
            if isinstance(t, KalipTur):
                kb = self.tc.kalip_bilgileri[t.ad]
                return f"(void)({self._nitelik_yok_kodu(kb, t, kod, ad, S, C, MantikTur())});"
            if isinstance(t, (SozlukTur, KayitSozlukTur)):
                alici_adi = (self.tc.degisken_gorunen_adlari.get(alici_d.ad, alici_d.ad)
                             if isinstance(alici_d, DegiskenDugumu) else "sözlük")
                if deger_konumu:
                    # yorumlayici._ziyaret_NitelikErisimDugumu
                    return tuzak(f'Sözlükte nokta erişimi desteklenmiyor; {alici_adi}["{ad}"] yaz.',
                                 "Nokta erişimi yalnızca kalıp alanları, metotlar ve modüller içindir.")
                return tuzak(f'Sözlükte nokta erişimi desteklenmiyor; {alici_adi}["{ad}"](...) yaz.',
                             "Sözlükte nokta çağrısı yalnızca yerleşik veya tanımlı işlevler (UFCS) içindir.")
            if isinstance(t, KesirTur):
                # Kesir değerin tür adı çalışma anında belli olur (tam sayı tutuyorsa 'sayı')
                return f"if (({kod}).q) {{ {erisilemez('kesir')} }} else {{ {erisilemez('sayı')} }}"
            if isinstance(t, DegerTur):
                # CSV değeri: çalışma anında boş, sayı ya da metin (p_deger_tur_adi)
                return (f"if (({kod}).tur == P_D_BOS) {{ {erisilemez('boş')} }} "
                        f"else if (({kod}).tur == P_D_SAYI) {{ {erisilemez('sayı')} }} else {{ {erisilemez('metin')} }}")
            t_ad = self._tur_adi_sabiti(t)
            return None if t_ad is None else erisilemez(t_ad)

        if isinstance(at, BelkiTur):
            ic = dolu(at.ic_tur, f"{va}.deger")
            return None if ic is None else f"if (!{va}.var_mi) {{ {erisilemez('boş')} }} else {{ {ic} }}"
        return dolu(at, va)

    def _tanimsiz_tuzak(self, dugum, satir, sutun):
        mesaj = c_egitim_metin_kacir(getattr(dugum, "tanimsiz_mesaj", "") or "")
        ipucu = getattr(dugum, "tanimsiz_ipucu", None)
        ip = f'"{c_egitim_metin_kacir(ipucu)}"' if ipucu else "NULL"
        return f'p_egitim_tuzak("Çalışma Zamanı Hatası", "{mesaj}", {satir}, {sutun}, {ip})'

    def _kutulu_yerel_mi(self, ad):
        return self.aktif_kisa is None and self.aktif_islev is not None and ad in self.aktif_islev.kutulu_yereller

    def _kisa_dis_bayrakli_mi(self, kisa_ornegi, ad):
        dis_fn = self.tc._dis_islev_ornegi(kisa_ornegi)
        if dis_fn is None:
            return False
        return ad in dis_fn.kutulu_yereller and ad in self.tc.yerel_bayrak.get(dis_fn.ad, ())

    def _kutu_isaretcisi(self, ad):
        """Mevcut bağlamda kutulu 'ad' değişkeninin C işaretçi ifadesi (kapanış ortamını doldururken)."""
        if ad in self.kutulu_ic_adlar:
            return c_ad_donustur(ad)
        if self.aktif_kisa is not None:
            if ad in self.aktif_kisa.kutulu_paramlar:
                return c_ad_donustur(ad)
            if ad in self.aktif_kisa.yakalananlar:
                return f"_ortam->{c_ad_donustur(ad)}"
        return self._c_ad(ad)

    def _kutu_bayrak_isaretcisi(self, ad):
        if self.aktif_kisa is not None and ad in self.aktif_kisa.yakalananlar:
            return f"_ortam->{c_ad_donustur(ad)}__a"
        return self._c_ad(ad) + "__a"

    def _hazir_tuzak_kodu(self, dugum):
        """Koşullu/geç yüklenen modül henüz başlatılmadıysa yorumlayıcının tanımsız ad tuzağını üretir."""
        hk = getattr(dugum, "modul_hazir_kontrol", None)
        if hk is None:
            return ""
        hazir_ad, _gorunen_ad, _cagri_mi = hk
        mesaj = c_egitim_metin_kacir(getattr(dugum, "modul_hazir_mesaj", "") or "")
        ipucu = getattr(dugum, "modul_hazir_ipucu", None)
        ip = f'"{c_egitim_metin_kacir(ipucu)}"' if ipucu else "NULL"
        satir = getattr(dugum, "satir", 0) or 0
        sutun = getattr(dugum, "sutun", 0) or 0
        return f'if (!{c_ad_donustur(hazir_ad)}) p_egitim_tuzak("Çalışma Zamanı Hatası", "{mesaj}", {satir}, {sutun}, {ip}); '

    def _okuma_kodu(self, e):
        ad = e.ad
        hz = self._hazir_tuzak_kodu(e)
        ys = getattr(e, "yerlesik_sabit_deger", None)
        if ys is not None:
            return self._g_sabit(ys, e)
        # Adlı kullanıcı işlevinin değer olarak kullanımı (uygula(iki_kat, 5))
        adli_fn = getattr(e, "adli_islev_hedef", None)
        if adli_fn is not None:
            it = self._tur(e)
            expr = f"(&p_islev_nesne_{c_ad_parcasi(adli_fn.ad)}__{it.etiket()})"
            return f"({{ {hz}{expr}; }})" if hz else expr
        if ad in self.ic_adlar:
            c = c_ad_donustur(ad)
            return f"(*{c})" if ad in self.kutulu_ic_adlar else c
        if self.aktif_kisa is not None:
            if ad in self.aktif_kisa.dugum.parametreler:
                c = c_ad_donustur(ad)
                return f"(*{c})" if ad in self.aktif_kisa.kutulu_paramlar else c
            if ad in self.aktif_kisa.yakalananlar:
                c_alan = c_ad_donustur(ad)
                denetim = getattr(e, "okuma_denetimi", None)
                if denetim == "yerel" and self._kisa_dis_bayrakli_mi(self.aktif_kisa, ad):
                    tuzak = self._tanimsiz_tuzak(e, e.satir, e.sutun)
                    return f"({{ if (!(*(_ortam->{c_alan}__a))) {tuzak}; (*(_ortam->{c_alan})); }})"
                if denetim == "golge" and self._kisa_dis_bayrakli_mi(self.aktif_kisa, ad):
                    dis_fn = self.tc._dis_islev_ornegi(self.aktif_kisa)
                    yt = dis_fn.yerel_turler[ad]
                    kt = self.tc.global_turler.get(ad)
                    if kt is None or not self._donusturulebilir_mi(kt, yt):
                        raise TurCikarimHatasi(f"'{ad}' işlev içinde bildirilmeden önce okunuyor ve küresel '{ad}' ile türü farklı", satir=e.satir)
                    kuresel = c_ad_donustur(ad)
                    if getattr(e, "golge_kuresel_denetimi", False):
                        tuzak = self._tanimsiz_tuzak(e, e.satir, e.sutun)
                        kuresel = f"({{ if (!{kuresel}__a) {tuzak}; {kuresel}; }})"
                    return f"((*(_ortam->{c_alan}__a)) ? (*(_ortam->{c_alan})) : {self._donustur(kuresel, kt, yt)})"
                return f"(*(_ortam->{c_alan}))"
        denetim = getattr(e, "okuma_denetimi", None)
        kutulu = self._kutulu_yerel_mi(ad)
        c_okuma = f"(*{self._c_ad(ad)})" if kutulu else self._c_ad(ad)
        if denetim is None:
            return f"({{ {hz}{c_okuma}; }})" if hz else c_okuma
        tuzak = self._tanimsiz_tuzak(e, e.satir, e.sutun)
        if denetim == "tanimsiz":
            return f"({{ {tuzak}; ({self._tur(e).c_tur()}){self._ilk_deger(self._tur(e))}; }})"
        if denetim in ("yerel", "kuresel"):
            bayrak = f"(*{self._bayrak_adi(ad)})" if (denetim == "yerel" and kutulu) else self._bayrak_adi(ad)
            return f"({{ if (!{bayrak}) {tuzak}; {c_okuma}; }})"
        # golge: yerel henüz atanmadıysa küresel okunur
        yt = self.aktif_islev.yerel_turler[ad]
        kt = self.tc.global_turler.get(ad)
        if kt is None or not self._donusturulebilir_mi(kt, yt):
            raise TurCikarimHatasi(f"'{ad}' işlev içinde bildirilmeden önce okunuyor ve küresel '{ad}' ile türü farklı", satir=e.satir)
        kuresel = c_ad_donustur(ad)
        if getattr(e, "golge_kuresel_denetimi", False):
            kuresel = f"({{ if (!{kuresel}__a) {tuzak}; {kuresel}; }})"
        yerel = c_okuma
        yb = f"(*{self._c_ad(ad)}__a)" if kutulu else f"{self._c_ad(ad)}__a"
        return f"({yb} ? {yerel} : {self._donustur(kuresel, kt, yt)})"

    def _sabit_tuzak_kodu(self, ad, dugum):
        g_ad = self.tc.degisken_gorunen_adlari.get(ad, ad)
        adk = c_egitim_metin_kacir(g_ad)
        satir = getattr(dugum, "satir", 0) if dugum is not None else 0
        sutun = getattr(dugum, "sutun", 0) if dugum is not None else 0
        return (
            f'p_egitim_tuzak("Çalışma Zamanı Hatası", "\'{adk}\' bir sabittir, değeri sonradan değiştirilemez.", '
            f'{satir}, {sutun}, "Sabit olarak tanımlanan değerler sabittir.")'
        )

    def _yerel_sabit_bayragi(self, ad):
        if self.aktif_islev is not None and ad in self.tc.yerel_sabitler.get(self.aktif_islev.ad, ()):
            return f"{self._c_ad(ad)}__s"
        return None

    def _kuresel_sabit_bayragi(self, ad):
        if ad in self.tc.global_sabitler:
            return f"{c_ad_donustur(ad)}__s"
        return None

    def _golge_yazma_kodu(self, ad, deger_kodu, deger_turu, dugum, kuresel_denetimi):
        """'değişken ad' ile küreseli gölgeleyen yerele, yerel kesin bildirilmeden yazma (yorumlayıcının Ortam.ata
        kuralı): yerel bildirildiyse yerele; değilse küresele; küresel de henüz yoksa yerel oluşur."""
        kutulu = self._kutulu_yerel_mi(ad)
        c = f"(*{self._c_ad(ad)})" if kutulu else self._c_ad(ad)
        yb = f"(*{self._c_ad(ad)}__a)" if kutulu else f"{self._c_ad(ad)}__a"
        yt = self.aktif_islev.yerel_turler[ad]
        kt = self.tc.global_turler.get(ad)
        vt = deger_turu if deger_turu is not None else yt
        if kt is None or not self._donusturulebilir_mi(vt, kt) or not self._donusturulebilir_mi(vt, yt):
            raise TurCikarimHatasi(f"'{ad}' işlev içinde bildirilmeden önce atanıyor ve küresel '{ad}' ile türü farklı",
                                   satir=getattr(dugum, "satir", 0))
        v = self._yeni_gecici("v")
        kuresel = c_ad_donustur(ad)
        yerel_s = self._yerel_sabit_bayragi(ad)
        kuresel_s = self._kuresel_sabit_bayragi(ad)
        s_tuzak = self._sabit_tuzak_kodu(ad, dugum) if (yerel_s or kuresel_s) else ""
        y_denetim = f"if ({yerel_s}) {s_tuzak}; " if yerel_s else ""
        k_denetim = f"if ({kuresel_s}) {s_tuzak}; " if kuresel_s else ""
        yerel_yaz = f"{y_denetim}{c} = {self._donustur(v, vt, yt)};"
        kuresel_yaz = f"{k_denetim}{kuresel} = {self._donustur(v, vt, kt)};"
        if kuresel_denetimi:
            return (f"{{ {vt.c_tur()} {v} = {deger_kodu}; if ({yb}) {{ {yerel_yaz} }} "
                    f"else if ({kuresel}__a) {{ {kuresel_yaz} }} else {{ {yerel_yaz} {yb} = true; }} }}")
        return f"{{ {vt.c_tur()} {v} = {deger_kodu}; if ({yb}) {{ {yerel_yaz} }} else {{ {kuresel_yaz} }} }}"

    def _yazma_kodu(self, ad, deger_kodu, dugum=None, deger_turu=None):
        """Değişkene atama deyimi: bayraklıysa bayrağı da kurar; kutulu yerelse işaretçi üzerinden yazar.
        deger_turu: deger_kodu değişkenin kendi türünde değilse onun türü (yalnız gölge yazmada kullanılır)."""
        golge = getattr(dugum, "golge_yazma", None) if dugum is not None else None
        if golge and ad in golge and self._yerel_mi(ad) and ad not in self.ic_adlar:
            return self._golge_yazma_kodu(ad, deger_kodu, deger_turu, dugum, golge[ad])
        self._kapsam_uyarisi_kaydet(ad, dugum)
        kutulu = self._kutulu_yerel_mi(ad)
        c = f"(*{self._c_ad(ad)})" if kutulu else self._c_ad(ad)
        bayrak = self._bayrak_adi(ad)
        if bayrak:
            b_sol = f"(*{bayrak})" if kutulu else bayrak
            kur = f" {b_sol} = true;"
        else:
            kur = ""
        yerel_mi = self._yerel_mi(ad)
        s_flag = self._yerel_sabit_bayragi(ad) if yerel_mi else self._kuresel_sabit_bayragi(ad)
        sabit_kur = f" {s_flag} = true;" if (isinstance(dugum, DegiskenTanimDugumu) and dugum.sabit and s_flag) else ""
        sabit_denetim = f"if ({s_flag}) {self._sabit_tuzak_kodu(ad, dugum)}; " if s_flag else ""
        denetim = getattr(dugum, "kuresel_yazma_denetimi", None) if dugum is not None else None
        if denetim and ad in denetim and not yerel_mi:
            v = self._yeni_gecici("v")
            adk = c_egitim_metin_kacir(self.tc.degisken_gorunen_adlari.get(ad, ad))
            tuzak = (f'p_egitim_tuzak("Çalışma Zamanı Hatası", "Derlenmiş programda desteklenmiyor: işlev, küresel \'{adk}\' '
                     f'tanımlanmadan önce ona atama yapıyor (yorumlayıcıda bu atama işleve yerel kalır).", '
                     f'{dugum.satir}, {dugum.sutun}, "Değişkeni işlevi çağırmadan önce ana programda tanımla ya da yorumlayıcıda '
                     f'çalıştır: petek program.bal")')
            return f"{{ {self._degisken_turu(ad).c_tur()} {v} = {deger_kodu}; {sabit_denetim}if (!{c_ad_donustur(ad)}__a) {tuzak}; {c} = {v};{kur}{sabit_kur} }}"
        if sabit_denetim:
            v = self._yeni_gecici("v")
            return f"{{ {self._degisken_turu(ad).c_tur()} {v} = {deger_kodu}; {sabit_denetim}{c} = {v};{kur}{sabit_kur} }}"
        return f"{c} = {deger_kodu};{kur}{sabit_kur}"

    def _kapsam_uyarisi_kaydet(self, ad, dugum):
        """Yorumlayıcının kapsam uyarısı (calisma.kapsam_uyarisi_yaz): işlevde düz atama ('=', çoklu atama hedefi) ya da
        döngü değişkeni dıştaki küresel değişkeni değiştiriyor. Bileşik atama ve yakala değişkeni yorumlayıcıda da
        uyarmaz. Derleme sırasında bir kez yazılır (derle_egitim_cli); derlenmiş program çalışırken uyarı yazmaz."""
        if self.aktif_islev is None or dugum is None or self._yerel_mi(ad) or ad in self.ic_adlar or ad.startswith("$"):
            return
        if isinstance(dugum, AtamaDugumu):
            if dugum.islec != "=" or getattr(dugum.deger, "yakala_iletisi", False):
                return
        elif not isinstance(dugum, (IcinDugumu, HerDugumu)):
            return
        kid = getattr(getattr(self.aktif_islev, "orijinal_dugum", None), "kaynak_id", 0) or 0
        dosya = self.kaynak_dosyalari[kid][0] if kid < len(self.kaynak_dosyalari) else self.dosya_adi
        gorunen = self.tc.degisken_gorunen_adlari.get(ad, ad)
        self.kapsam_uyarilari.setdefault((dosya, dugum.satir, gorunen), None)

    def _degisken_turu(self, ad):
        """Etkin işlevin yereli varsa onun türü, yoksa küresel tür (eğitim kapsam kuralı)."""
        if self.aktif_islev is not None and ad in self.aktif_islev.yerel_turler:
            return self.aktif_islev.yerel_turler[ad]
        return self.tc.global_turler[ad]

    def _dogruluk(self, kod, tur):
        """Yorumlayıcının doğruluk kuralı: boş, 0, 0.0, "", [] yanlış; işlev ve öteki değerler doğru."""
        if isinstance(tur, MantikTur):
            return kod
        if isinstance(tur, BosDegerTur):
            return f"({{ (void)({kod}); false; }})"
        if isinstance(tur, (IslevTur, KalipTur, KayitSozlukTur)):
            return f"({{ (void)({kod}); true; }})"
        if isinstance(tur, BelkiTur):
            return f"p_belki_{tur.ic_tur.etiket()}_dolu({kod})"
        if isinstance(tur, GercekTur):
            return f"p_g_dogru({kod})"
        if isinstance(tur, KesirTur):
            return f"p_kesir_dogru({kod})"
        if isinstance(tur, DegerTur):
            return f"p_deger_dogru({kod})"
        if isinstance(tur, MetinTur):
            return f"(({kod})[0] != '\\0')"
        if isinstance(tur, ListeTur):
            return f"p_liste_{tur._oge_etiketi()}_dolu({kod})"
        if isinstance(tur, SozlukTur):
            return f"p_{tur.etiket()}_dolu({kod})"
        if isinstance(tur, KumeTur):
            return f"p_{tur.etiket()}_dolu({kod})"
        return f"(({kod}) != 0)"

    def _bos_mu_kodu(self, kod, tur):
        """yerlesik_bos_mu: boş, '', [], {} -> doğru; 0, 0.0, yanlış, işlev, dolu kapsayıcı -> yanlış."""
        if isinstance(tur, (BosDegerTur, BosTur)):
            return f"({{ (void)({kod}); true; }})"
        if isinstance(tur, (TamTur, GercekTur, KesirTur, MantikTur, IslevTur, KalipTur, KayitSozlukTur)):
            return f"({{ (void)({kod}); false; }})"
        if isinstance(tur, DegerTur):
            return f"p_deger_bos_mu({kod})"
        if isinstance(tur, MetinTur):
            return f"(({kod})[0] == '\\0')"
        if isinstance(tur, ListeTur):
            return f"(!p_liste_{tur._oge_etiketi()}_dolu({kod}))"
        if isinstance(tur, SozlukTur):
            return f"(!p_{tur.etiket()}_dolu({kod}))"
        if isinstance(tur, BelkiTur):
            vb = self._yeni_gecici("bm")
            ic = self._bos_mu_kodu(f"{vb}.deger", tur.ic_tur)
            return f"({{ {tur.c_tur()} {vb} = ({kod}); !{vb}.var_mi || ({ic}); }})"
        return f"({{ (void)({kod}); false; }})"

    def _kosul_kodu(self, e):
        if getattr(e, "kosul_baglami", False):
            c_islec = "&&" if e.islec == "ve" else "||"
            return f"({self._kosul_kodu(e.sol)} {c_islec} {self._kosul_kodu(e.sag)})"
        return self._dogruluk(self._ifade_uret(e), self._tur(e))

    def _sirala(self, ogeler):
        """ogeler: [(düğüm, kod, c_türü_kaynağı)]. Biri yan etkiliyse ya da ikisi çalışma anında durabiliyorsa
        sabit olmayan bütün işlenenler sırayla geçici değişkenlere alınır (yorumlayıcıdaki soldan sağa
        değerlendirme: hem yan etkiler hem de ilk hata aynı sırada)."""
        kodlar = [k for _d, k, _t in ogeler]
        if len(ogeler) < 2:
            return "", kodlar
        yan_etkili = any(yan_etkili_mi(d) for d, _k, _t in ogeler)
        durabilir = sum(1 for d, _k, _t in ogeler if not sira_serbest_mi(d))
        if not yan_etkili and durabilir < 2:
            return "", kodlar
        on = []
        for i, (d, k, t) in enumerate(ogeler):
            if self._sabit_mi(d):
                continue
            v = self._yeni_gecici("s")
            on.append(f"{t.c_tur()} {v} = {k};")
            kodlar[i] = v
        return " ".join(on), kodlar

    def _tam_kodu(self, e, mesaj, konum, bos_mesaj=None):
        """Tam sayı beklenen yerdeki ifade; belki ise boş mu, gerçekse tam değerli mi denetlenir."""
        t = self._tur(e)
        kod = self._ifade_uret(e)
        if isinstance(t, BelkiTur):
            kod = self._belki_ac(kod, t, bos_mesaj or mesaj, None, konum.satir, konum.sutun)
            t = t.ic_tur
        if isinstance(t, GercekTur):
            return f'p_g_tam_yap({kod}, "{c_egitim_metin_kacir(mesaj)}", {konum.satir}, {konum.sutun})'
        return kod

    # ------------------------------------------------------------------
    # Dinamik iç içe liste / belki[T] türleri ve liste eşitliği
    # ------------------------------------------------------------------

    def _dinamik_turleri_topla(self):
        """Programda kullanılan bütün belki[T], işlev ve temel dışı liste türlerini içten dışa (post-order) döndürür."""
        sirali = []
        gorulen = set()
        gorulen_kalip = set()

        def kaydet(tur):
            if isinstance(tur, BelkiTur):
                kaydet(tur.ic_tur)
                anahtar = ("belki", tur.etiket())
                if anahtar not in gorulen:
                    gorulen.add(anahtar)
                    sirali.append(("belki", tur))
            elif isinstance(tur, ListeTur):
                et = tur.eleman_turu
                kaydet(et)
                if not isinstance(et, (TamTur, GercekTur, MantikTur, MetinTur, BosTur)):
                    anahtar = ("liste", tur.etiket())
                    if anahtar not in gorulen:
                        gorulen.add(anahtar)
                        sirali.append(("liste", tur))
            elif isinstance(tur, KumeTur):
                kaydet(ListeTur(tur.hucre))  # list(küme) görüntüsü: p_kume_*_listeye
                anahtar = ("kume", tur.etiket())
                if anahtar not in gorulen:
                    gorulen.add(anahtar)
                    sirali.append(("kume", tur))
            elif isinstance(tur, KayitSozlukTur):
                anahtar = ("kayit", tur.etiket())
                if anahtar not in gorulen:
                    gorulen.add(anahtar)
                    sirali.append(("kayit", tur))
            elif isinstance(tur, SozlukTur):
                kaydet(tur.anahtar_turu)
                kaydet(tur.deger_turu)
                anahtar = ("sozluk", tur.etiket())
                if anahtar not in gorulen:
                    gorulen.add(anahtar)
                    sirali.append(("sozluk", tur))
            elif isinstance(tur, IslevTur):
                for pt in tur.param_turleri:
                    kaydet(pt)
                kaydet(tur.donus_turu)
                anahtar = ("islev", tur.etiket())
                if anahtar not in gorulen:
                    gorulen.add(anahtar)
                    sirali.append(("islev", tur))
            elif isinstance(tur, KalipTur):
                if tur.ad not in gorulen_kalip and tur.ad in self.tc.kalip_bilgileri:
                    gorulen_kalip.add(tur.ad)
                    for ft in self.tc.kalip_bilgileri[tur.ad].alan_turleri.values():
                        kaydet(ft)

        def ast_gez(n):
            if n is None:
                return
            if isinstance(n, Dugum):
                kaydet(getattr(n, "cikarilan_tur", None))
                kaydet(getattr(n, "bilesik_tur", None))
                kaydet(getattr(n, "hedef_islev_turu", None))
                for alan in dir(n):
                    if alan.startswith("_") or alan in (
                        "cikarilan_tur", "bilesik_tur", "secilen_ornek", "kisa_ornegi",
                        "adli_islev_hedef", "hedef_islev_turu", "ufcs_islev_hedef",
                        "hedef_kalip", "bagli_metot_hedef",
                    ):
                        continue
                    deger = getattr(n, alan, None)
                    if not callable(deger):
                        ast_gez(deger)
            elif isinstance(n, (list, tuple)):
                for x in n:
                    ast_gez(x)
            elif isinstance(n, dict):
                for x in n.values():
                    ast_gez(x)

        for kb in self.tc.kalip_bilgileri.values():
            if kb.ad in self.tc.kullanilan_kaliplar:
                kaydet(KalipTur(kb.ad, kb))
        for t in self.tc.global_turler.values():
            kaydet(t)
        for ornek in self.tc.islev_ornekleri.values():
            for t in ornek.param_turleri:
                kaydet(t)
            kaydet(ornek.donus_turu)
            for t in ornek.yerel_turler.values():
                kaydet(t)
            for alanlar in ornek.notlar.values():
                kaydet(alanlar.get("cikarilan_tur"))
                kaydet(alanlar.get("bilesik_tur"))
                kaydet(alanlar.get("hedef_islev_turu"))
        for ko in self.tc.kisa_ornekleri.values():
            kaydet(ko.imza)
            for t in ko.yakalananlar.values():
                kaydet(t)
            for alanlar in ko.notlar.values():
                kaydet(alanlar.get("cikarilan_tur"))
                kaydet(alanlar.get("bilesik_tur"))
                kaydet(alanlar.get("hedef_islev_turu"))
        for _fn, _o, it in self.tc.adli_islev_referanslari.values():
            kaydet(it)
        for _kb, _fn, _o, it in self.tc.bagli_metot_referanslari.values():
            kaydet(it)
        ast_gez(self.ast)
        return sirali

    def _kayit_c_tanimi(self, kayit_tur):
        """Sabit anahtarlı sistem sözlüğü (dosya_bilgisi, komut_sonucu) için C struct ve sözlük yardımcıları."""
        tag = kayit_tur.etiket()
        ad = f"p_{tag}"
        alan_decl = "\n".join(f"    {t.c_tur()} {c_ad};" for _, c_ad, t in kayit_tur.alanlar)
        esit_parca = []
        met_parca = ['    p_my_ekle(&m, "{");']
        icerir_parca = []
        anah_ekle = []
        for i, (tr_ad, c_ad, t) in enumerate(kayit_tur.alanlar):
            if i:
                met_parca.append('    p_my_ekle(&m, ", ");')
            k_kac = c_egitim_metin_kacir(tr_ad)
            met_parca.append(f'    p_my_metin_temsil(&m, "{k_kac}");')
            met_parca.append('    p_my_ekle(&m, ": ");')
            met_parca.append("    " + self._eleman_metin_yapici_kodu("m", f"v->{c_ad}", t))
            icerir_parca.append(f'strcmp(k, "{k_kac}") == 0')
            anah_ekle.append(f'    p_liste_metin_ekle(r, "{k_kac}");')
            if isinstance(t, MetinTur):
                esit_parca.append(f"strcmp(a->{c_ad}, b->{c_ad}) == 0")
            elif isinstance(t, GercekTur):
                esit_parca.append(f"p_g_esit(a->{c_ad}, b->{c_ad})")
            else:
                esit_parca.append(f"(a->{c_ad} == b->{c_ad})")
        met_parca.append('    p_my_ekle(&m, "}");')
        return f"""typedef struct {ad} {{
{alan_decl}
}} {ad};

static const char* p_egitim_metin_donustur_{tag}({ad} *v) {{
    if (!v) return "{{}}";
    p_metin_yapici m = {{0}};
{chr(10).join(met_parca)}
    return m.veri ? m.veri : "{{}}";
}}

static inline void p_egitim_yazdir_{tag}({ad} *v) {{
    fputs(p_egitim_metin_donustur_{tag}(v), stdout);
}}

static inline bool {ad}_esit({ad} *a, {ad} *b) {{
    if (a == b) return true;
    if (!a || !b) return false;
    return {' && '.join(esit_parca)};
}}

static inline {ad}* {ad}_kopya({ad} *v) {{
    if (!v) return NULL;
    {ad} *r = ({ad}*)p_egitim_arena_alloc(sizeof({ad}));
    *r = *v;
    return r;
}}

static inline bool {ad}_icerir(const char *k) {{
    return k && ({' || '.join(icerir_parca)});
}}

static p_liste_metin* {ad}_anahtarlar(void) {{
    p_liste_metin *r = p_liste_metin_yeni({len(kayit_tur.alanlar)});
{chr(10).join(anah_ekle)}
    return r;
}}"""

    @staticmethod
    def _islev_c_tanimi(islev_tur):
        """Bir birinci sınıf işlev / kapanış türü (p_islev_*) için C struct ve yazdırma yardımcıları."""
        tag = islev_tur.etiket()
        ad = f"p_{tag}"
        donus_c = islev_tur.donus_turu.c_tur()
        p_tipleri = ["void *"] + [pt.c_tur() for pt in islev_tur.param_turleri]
        return f"""typedef struct {ad} {{
    {donus_c} (*fn)({', '.join(p_tipleri)});
    void *ortam;
    const char *temsil;
    const void *kimlik;
}} {ad};

static inline void p_egitim_yazdir_{tag}({ad} *f) {{
    fputs(f && f->temsil ? f->temsil : "<işlev>", stdout);
}}

static inline const char* p_egitim_metin_donustur_{tag}({ad} *f) {{
    return f && f->temsil ? f->temsil : "<işlev>";
}}"""

    @staticmethod
    def _anahtar_hash_kodu(ifade, tur):
        if isinstance(tur, (TamTur, BosTur)):
            return f"p_egitim_hash_tam({ifade})"
        if isinstance(tur, GercekTur):
            return f"p_egitim_hash_gercek({ifade})"
        if isinstance(tur, KesirTur):
            return f"p_egitim_hash_kesir({ifade})"
        if isinstance(tur, DegerTur):
            return f"p_egitim_hash_deger({ifade})"
        if isinstance(tur, MetinTur):
            return f"p_egitim_hash_str({ifade})"
        if isinstance(tur, MantikTur):
            return f"p_egitim_hash_mantik({ifade})"
        if isinstance(tur, BosDegerTur):
            return f"p_egitim_hash_bos({ifade})"
        if isinstance(tur, KalipTur):
            return f"p_egitim_hash_tam((int64_t)(uintptr_t)({ifade}))"
        if isinstance(tur, BelkiTur):
            ic_h = CEgitimUretici._anahtar_hash_kodu(f"({ifade}).deger", tur.ic_tur)
            return f"(({ifade}).var_mi ? ({ic_h}) : 0x9e3779b97f4a7c15ULL)"
        return f"p_egitim_hash_tam((int64_t)({ifade}))"

    @staticmethod
    def _eleman_yazdir_kodu(ifade, tur):
        if isinstance(tur, MetinTur):
            return f"p_egitim_yazdir_metin_temsil({ifade});"
        if isinstance(tur, DegerTur):
            return f"if (({ifade}).tur == P_D_METIN) p_egitim_yazdir_metin_temsil(({ifade}).m); else p_egitim_yazdir_deger({ifade});"
        if isinstance(tur, BelkiTur) and isinstance(tur.ic_tur, MetinTur):
            return f'if (!({ifade}).var_mi) fputs("boş", stdout); else p_egitim_yazdir_metin_temsil(({ifade}).deger);'
        return f"p_egitim_yazdir_{tur.etiket()}({ifade});"

    @staticmethod
    def _eleman_metin_yapici_kodu(m_ad, ifade, tur):
        if isinstance(tur, MetinTur):
            return f"p_my_metin_temsil(&{m_ad}, {ifade});"
        if isinstance(tur, DegerTur):
            return (f"if (({ifade}).tur == P_D_METIN) p_my_metin_temsil(&{m_ad}, ({ifade}).m); "
                    f"else p_my_ekle(&{m_ad}, p_egitim_metin_donustur_deger({ifade}));")
        if isinstance(tur, BelkiTur) and isinstance(tur.ic_tur, MetinTur):
            return f'if (!({ifade}).var_mi) p_my_ekle(&{m_ad}, "boş"); else p_my_metin_temsil(&{m_ad}, ({ifade}).deger);'
        return f"p_my_ekle(&{m_ad}, p_egitim_metin_donustur_{tur.etiket()}({ifade}));"

    @staticmethod
    def _anahtar_metin_kodu(ifade, tur):
        """metne(anahtar) biçimi (sözlük anahtar-yok hata iletileri için): metin olduğu gibi, öteki türler yazdır biçiminde."""
        if isinstance(tur, MetinTur):
            return ifade
        if isinstance(tur, BelkiTur):
            ic = CEgitimUretici._anahtar_metin_kodu(f"({ifade}).deger", tur.ic_tur)
            return f'(({ifade}).var_mi ? ({ic}) : "boş")'
        return f"p_egitim_metin_donustur_{tur.etiket()}({ifade})"

    def _belki_sozluk_bos_sira_tuzak(self, vk, a_tur, satir, sutun):
        """calisma.sira_al(boş, k) hata sırası: önce k tamsayı mı diye bakar, sonra boş erişimi der."""
        bos_erisim = f'p_egitim_tuzak("Çalışma Zamanı Hatası", "boş türünde indeks erişimi yapılamaz.", {satir}, {sutun}, "İndeks erişimi listeler, metinler ve sözlükler için desteklenir.");'
        if isinstance(a_tur, (TamTur, BosTur)):
            return bos_erisim
        if isinstance(a_tur, GercekTur):
            return f'(void)p_g_tam_yap({vk}, "İndeks bir tamsayı olmalıdır, sayı verildi.", {satir}, {sutun}); {bos_erisim}'
        if isinstance(a_tur, BelkiTur):
            ic = self._belki_sozluk_bos_sira_tuzak(f"({vk}).deger", a_tur.ic_tur, satir, sutun)
            return f'if (!({vk}).var_mi) p_egitim_tuzak("Çalışma Zamanı Hatası", "İndeks bir tamsayı olmalıdır, boş verildi.", {satir}, {sutun}, NULL); else {{ {ic} }}'
        ad = self._tur_tr_adi(a_tur)
        return f'p_egitim_tuzak("Çalışma Zamanı Hatası", "İndeks bir tamsayı olmalıdır, {ad} verildi.", {satir}, {sutun}, NULL);'

    def _sozluk_c_tanimi(self, soz_tur):
        """Sıralı kompakt karma tablo (p_sozluk_<A>__v_<D>) için C struct ve temel işlemler."""
        a_eff = TamTur() if isinstance(soz_tur.anahtar_turu, BosTur) else soz_tur.anahtar_turu
        d_eff = TamTur() if isinstance(soz_tur.deger_turu, BosTur) else soz_tur.deger_turu
        tag = soz_tur.etiket()
        ad = f"p_{tag}"
        girdi = f"p_sg_{tag}"
        a_c, d_c = a_eff.c_tur(), d_eff.c_tur()
        hash_c = self._anahtar_hash_kodu("key", a_eff)
        hash_g = self._anahtar_hash_kodu("s->girdiler[i].anahtar", a_eff)
        esit_c = self._ikili_kod("==", "s->girdiler[gi].anahtar", a_eff, "key", a_eff, 0, 0)
        a_yaz = self._eleman_yazdir_kodu("s->girdiler[i].anahtar", a_eff)
        d_yaz = self._eleman_yazdir_kodu("s->girdiler[i].deger", d_eff)
        a_met = self._eleman_metin_yapici_kodu("m", "s->girdiler[i].anahtar", a_eff)
        d_met = self._eleman_metin_yapici_kodu("m", "s->girdiler[i].deger", d_eff)
        a_str = self._anahtar_metin_kodu("key", a_eff)
        return f"""typedef struct {girdi} {{
    bool dolu;
    {a_c} anahtar;
    {d_c} deger;
}} {girdi};

typedef struct {ad} {{
    int64_t uzunluk;
    int64_t girdi_sayisi;
    int64_t girdi_kap;
    {girdi} *girdiler;
    int64_t tablo_kap;
    int64_t *tablo;
    uint64_t surum;
}} {ad};

static inline {ad}* {ad}_yeni(int64_t ilk_kap) {{
    int64_t tkap = 8;
    while (tkap < ilk_kap * 2) tkap *= 2;
    {ad} *s = ({ad}*)p_egitim_arena_alloc(sizeof({ad}));
    s->uzunluk = 0;
    s->girdi_sayisi = 0;
    s->girdi_kap = ilk_kap > 8 ? ilk_kap : 8;
    s->girdiler = ({girdi}*)p_egitim_arena_alloc((size_t)s->girdi_kap * sizeof({girdi}));
    s->tablo_kap = tkap;
    s->tablo = (int64_t*)p_egitim_arena_alloc_atomik((size_t)tkap * sizeof(int64_t));
    for (int64_t i = 0; i < tkap; i++) s->tablo[i] = -1;
    s->surum = 0;
    return s;
}}

static void {ad}_rehash({ad} *s, int64_t yeni_kap) {{
    int64_t w = 0;
    for (int64_t i = 0; i < s->girdi_sayisi; i++) {{
        if (s->girdiler[i].dolu) {{
            if (w != i) s->girdiler[w] = s->girdiler[i];
            w++;
        }}
    }}
    s->girdi_sayisi = w;
    int64_t *yeni = (int64_t*)p_egitim_arena_alloc_atomik((size_t)yeni_kap * sizeof(int64_t));
    for (int64_t i = 0; i < yeni_kap; i++) yeni[i] = -1;
    uint64_t maske = (uint64_t)(yeni_kap - 1);
    for (int64_t i = 0; i < s->girdi_sayisi; i++) {{
        uint64_t sl = ({hash_g}) & maske;
        while (yeni[sl] >= 0) sl = (sl + 1) & maske;
        yeni[sl] = i;
    }}
    s->tablo = yeni;
    s->tablo_kap = yeni_kap;
}}

static int64_t {ad}_bul_slot({ad} *s, {a_c} key) {{
    if (!s || s->uzunluk == 0) return -1;
    uint64_t maske = (uint64_t)(s->tablo_kap - 1);
    uint64_t sl = ({hash_c}) & maske;
    for (int64_t adim = 0; adim < s->tablo_kap; adim++) {{
        int64_t gi = s->tablo[sl];
        if (gi == -1) return -1;
        if (gi >= 0 && ({esit_c})) return gi;
        sl = (sl + 1) & maske;
    }}
    return -1;
}}

static inline bool {ad}_var_mi({ad} *s, {a_c} key) {{
    return {ad}_bul_slot(s, key) >= 0;
}}

static void {ad}_yaz({ad} *s, {a_c} key, {d_c} val) {{
    if (!s) return;
    uint64_t maske = (uint64_t)(s->tablo_kap - 1);
    uint64_t sl = ({hash_c}) & maske;
    int64_t ilk_sil = -1;
    for (int64_t adim = 0; adim < s->tablo_kap; adim++) {{
        int64_t gi = s->tablo[sl];
        if (gi == -1) {{
            uint64_t hedef = ilk_sil >= 0 ? (uint64_t)ilk_sil : sl;
            if (s->girdi_sayisi >= s->girdi_kap) {{
                int64_t yk = s->girdi_kap * 2;
                {girdi} *yg = ({girdi}*)p_egitim_arena_alloc((size_t)yk * sizeof({girdi}));
                memcpy(yg, s->girdiler, (size_t)s->girdi_sayisi * sizeof({girdi}));
                s->girdiler = yg;
                s->girdi_kap = yk;
            }}
            int64_t yeni_gi = s->girdi_sayisi++;
            s->girdiler[yeni_gi].dolu = true;
            s->girdiler[yeni_gi].anahtar = key;
            s->girdiler[yeni_gi].deger = val;
            s->tablo[hedef] = yeni_gi;
            s->uzunluk++;
            s->surum++;
            if ((s->girdi_sayisi + 1) * 10 >= s->tablo_kap * 6) {{
                int64_t yeni_kap = s->tablo_kap * 2;
                if (s->uzunluk * 4 < s->tablo_kap) yeni_kap = s->tablo_kap;
                {ad}_rehash(s, yeni_kap);
            }}
            return;
        }}
        if (gi == -2) {{
            if (ilk_sil < 0) ilk_sil = (int64_t)sl;
        }} else if ({esit_c}) {{
            s->girdiler[gi].deger = val;
            return;
        }}
        sl = (sl + 1) & maske;
    }}
}}

static const char* {ad}_mevcut_anahtarlar_ipucu({ad} *s) {{
    p_metin_yapici m = {{0}};
    p_my_ekle(&m, "Mevcut anahtarlar: [");
    bool ilk = true;
    for (int64_t i = 0; s && i < s->girdi_sayisi; i++) {{
        if (!s->girdiler[i].dolu) continue;
        if (!ilk) p_my_ekle(&m, ", ");
        ilk = false;
        {a_met}
    }}
    p_my_ekle(&m, "]");
    return m.veri;
}}

static {d_c} {ad}_oku({ad} *s, {a_c} key, int satir, int sutun) {{
    int64_t gi = {ad}_bul_slot(s, key);
    if (gi < 0) {{
        p_metin_yapici msg = {{0}};
        p_my_ekle(&msg, "Sözlükte '");
        p_my_ekle(&msg, {a_str});
        p_my_ekle(&msg, "' anahtarı bulunamadı.");
        p_egitim_tuzak("Çalışma Zamanı Hatası", msg.veri, satir, sutun, {ad}_mevcut_anahtarlar_ipucu(s));
    }}
    return s->girdiler[gi].deger;
}}

static {d_c} {ad}_cikar({ad} *s, {a_c} key, int satir, int sutun) {{
    if (s && s->uzunluk > 0) {{
        uint64_t maske = (uint64_t)(s->tablo_kap - 1);
        uint64_t sl = ({hash_c}) & maske;
        for (int64_t adim = 0; adim < s->tablo_kap; adim++) {{
            int64_t gi = s->tablo[sl];
            if (gi == -1) break;
            if (gi >= 0 && ({esit_c})) {{
                {d_c} val = s->girdiler[gi].deger;
                s->girdiler[gi].dolu = false;
                s->tablo[sl] = -2;
                s->uzunluk--;
                s->surum++;
                return val;
            }}
            sl = (sl + 1) & maske;
        }}
    }}
    p_metin_yapici msg = {{0}};
    p_my_ekle(&msg, "Sözlükte '");
    p_my_ekle(&msg, {a_str});
    p_my_ekle(&msg, "' anahtarı bulunamadı.");
    p_egitim_tuzak("Çalışma Zamanı Hatası", msg.veri, satir, sutun, {ad}_mevcut_anahtarlar_ipucu(s));
}}

static inline bool {ad}_dolu({ad} *s) {{ return s && s->uzunluk > 0; }}

static const char* p_egitim_metin_donustur_{tag}({ad} *s) {{
    p_yazdir_gir();
    p_metin_yapici m = {{0}};
    p_my_ekle(&m, "{{");
    bool ilk = true;
    for (int64_t i = 0; s && i < s->girdi_sayisi; i++) {{
        if (!s->girdiler[i].dolu) continue;
        if (!ilk) p_my_ekle(&m, ", ");
        ilk = false;
        {a_met}
        p_my_ekle(&m, ": ");
        {d_met}
    }}
    p_my_ekle(&m, "}}");
    p_yazdir_cik();
    return m.veri;
}}

static void p_egitim_yazdir_{tag}({ad} *s) {{
    fputs(p_egitim_metin_donustur_{tag}(s), stdout);
}}"""

    def _kume_c_tanimi(self, kume_tur):
        """Ekleme sıralı karma küme (p_kume_<Ö>): calisma.Kume (Python dict anahtarları) ile aynı sıra, eşitlik ve yazım."""
        e_eff = TamTur() if isinstance(kume_tur.eleman_turu, BosTur) else kume_tur.eleman_turu
        et = e_eff.etiket()
        ad = f"p_kume_{et}"
        girdi = f"p_kg_{et}"
        e_c = e_eff.c_tur()
        hash_x = self._anahtar_hash_kodu("x", e_eff)
        hash_g = self._anahtar_hash_kodu("s->girdiler[i].oge", e_eff)
        esit_c = self._ikili_kod("==", "s->girdiler[gi].oge", e_eff, "x", e_eff, 0, 0)
        o_met = self._eleman_metin_yapici_kodu("m", "s->girdiler[i].oge", e_eff)
        return f"""typedef struct {girdi} {{
    bool dolu;
    {e_c} oge;
}} {girdi};

typedef struct {ad} {{
    int64_t uzunluk;
    int64_t girdi_sayisi;
    int64_t girdi_kap;
    {girdi} *girdiler;
    int64_t tablo_kap;
    int64_t *tablo;
}} {ad};

static {ad}* {ad}_yeni(int64_t ilk_kap) {{
    int64_t tkap = 8;
    while (tkap < ilk_kap * 2) tkap *= 2;
    {ad} *s = ({ad}*)p_egitim_arena_alloc(sizeof({ad}));
    s->uzunluk = 0;
    s->girdi_sayisi = 0;
    s->girdi_kap = ilk_kap > 8 ? ilk_kap : 8;
    s->girdiler = ({girdi}*)p_egitim_arena_alloc((size_t)s->girdi_kap * sizeof({girdi}));
    s->tablo_kap = tkap;
    s->tablo = (int64_t*)p_egitim_arena_alloc_atomik((size_t)tkap * sizeof(int64_t));
    for (int64_t i = 0; i < tkap; i++) s->tablo[i] = -1;
    return s;
}}

static void {ad}_rehash({ad} *s, int64_t yeni_kap) {{
    int64_t w = 0;
    for (int64_t i = 0; i < s->girdi_sayisi; i++) {{
        if (s->girdiler[i].dolu) {{
            if (w != i) s->girdiler[w] = s->girdiler[i];
            w++;
        }}
    }}
    s->girdi_sayisi = w;
    int64_t *yeni = (int64_t*)p_egitim_arena_alloc_atomik((size_t)yeni_kap * sizeof(int64_t));
    for (int64_t i = 0; i < yeni_kap; i++) yeni[i] = -1;
    uint64_t maske = (uint64_t)(yeni_kap - 1);
    for (int64_t i = 0; i < s->girdi_sayisi; i++) {{
        uint64_t sl = ({hash_g}) & maske;
        while (yeni[sl] >= 0) sl = (sl + 1) & maske;
        yeni[sl] = i;
    }}
    s->tablo = yeni;
    s->tablo_kap = yeni_kap;
}}

/* x'in tablo yuvası: bulunursa *gi_cik girdi dizini, değilse -1 (eklenecek yuva döner) */
static uint64_t {ad}_yuva({ad} *s, {e_c} x, int64_t *gi_cik) {{
    uint64_t maske = (uint64_t)(s->tablo_kap - 1);
    uint64_t sl = ({hash_x}) & maske;
    int64_t ilk_sil = -1;
    for (int64_t adim = 0; adim < s->tablo_kap; adim++) {{
        int64_t gi = s->tablo[sl];
        if (gi == -1) break;
        if (gi == -2) {{
            if (ilk_sil < 0) ilk_sil = (int64_t)sl;
        }} else if ({esit_c}) {{
            *gi_cik = gi;
            return sl;
        }}
        sl = (sl + 1) & maske;
    }}
    *gi_cik = -1;
    return ilk_sil >= 0 ? (uint64_t)ilk_sil : sl;
}}

static inline bool {ad}_var_mi({ad} *s, {e_c} x) {{
    if (!s || s->uzunluk == 0) return false;
    int64_t gi;
    (void){ad}_yuva(s, x, &gi);
    return gi >= 0;
}}

/* Kume.ekle: varsa dokunmaz (ilk eklenen öğe ve sırası kalır) */
static void {ad}_ekle({ad} *s, {e_c} x) {{
    int64_t gi;
    uint64_t sl = {ad}_yuva(s, x, &gi);
    if (gi >= 0) return;
    if (s->girdi_sayisi >= s->girdi_kap) {{
        int64_t yk = s->girdi_kap * 2;
        {girdi} *yg = ({girdi}*)p_egitim_arena_alloc((size_t)yk * sizeof({girdi}));
        memcpy(yg, s->girdiler, (size_t)s->girdi_sayisi * sizeof({girdi}));
        s->girdiler = yg;
        s->girdi_kap = yk;
    }}
    int64_t yeni_gi = s->girdi_sayisi++;
    s->girdiler[yeni_gi].dolu = true;
    s->girdiler[yeni_gi].oge = x;
    s->tablo[sl] = yeni_gi;
    s->uzunluk++;
    if ((s->girdi_sayisi + 1) * 10 >= s->tablo_kap * 6) {{
        int64_t yeni_kap = s->tablo_kap * 2;
        if (s->uzunluk * 4 < s->tablo_kap) yeni_kap = s->tablo_kap;
        {ad}_rehash(s, yeni_kap);
    }}
}}

static bool {ad}_sil({ad} *s, {e_c} x) {{
    if (!s || s->uzunluk == 0) return false;
    int64_t gi;
    uint64_t sl = {ad}_yuva(s, x, &gi);
    if (gi < 0) return false;
    s->girdiler[gi].dolu = false;
    s->tablo[sl] = -2;
    s->uzunluk--;
    return true;
}}

static inline bool {ad}_dolu({ad} *s) {{ return s && s->uzunluk > 0; }}

/* list(küme): ekleme sırasıyla anlık görüntü */
static p_liste_{et}* {ad}_listeye({ad} *s) {{
    p_liste_{et} *l = p_liste_{et}_yeni(s && s->uzunluk > 0 ? s->uzunluk : 1);
    for (int64_t i = 0; s && i < s->girdi_sayisi; i++) if (s->girdiler[i].dolu) p_liste_{et}_ekle(l, s->girdiler[i].oge);
    return l;
}}

static {ad}* {ad}_kopya({ad} *s) {{
    {ad} *r = {ad}_yeni(s ? s->uzunluk : 0);
    for (int64_t i = 0; s && i < s->girdi_sayisi; i++) if (s->girdiler[i].dolu) {ad}_ekle(r, s->girdiler[i].oge);
    return r;
}}

/* Kume.__eq__: aynı sayıda öğe ve A'nın her öğesi B'de */
static bool {ad}_esit({ad} *a, {ad} *b) {{
    if ((a ? a->uzunluk : 0) != (b ? b->uzunluk : 0)) return false;
    for (int64_t i = 0; a && i < a->girdi_sayisi; i++) if (a->girdiler[i].dolu && !{ad}_var_mi(b, a->girdiler[i].oge)) return false;
    return true;
}}

/* kesişim (fark = false: fark), A'daki sırayla */
static {ad}* {ad}_suz({ad} *a, {ad} *b, bool kesisim) {{
    {ad} *r = {ad}_yeni(8);
    for (int64_t i = 0; a && i < a->girdi_sayisi; i++)
        if (a->girdiler[i].dolu && {ad}_var_mi(b, a->girdiler[i].oge) == kesisim) {ad}_ekle(r, a->girdiler[i].oge);
    return r;
}}

static bool {ad}_alt_kume_mi({ad} *a, {ad} *b) {{
    for (int64_t i = 0; a && i < a->girdi_sayisi; i++) if (a->girdiler[i].dolu && !{ad}_var_mi(b, a->girdiler[i].oge)) return false;
    return true;
}}

static const char* p_egitim_metin_donustur_kume_{et}({ad} *s) {{
    if (!s || s->uzunluk == 0) return "küme()";
    p_yazdir_gir();
    p_metin_yapici m = {{0}};
    p_my_ekle(&m, "{{");
    bool ilk = true;
    for (int64_t i = 0; i < s->girdi_sayisi; i++) {{
        if (!s->girdiler[i].dolu) continue;
        if (!ilk) p_my_ekle(&m, ", ");
        ilk = false;
        {o_met}
    }}
    p_my_ekle(&m, "}}");
    p_yazdir_cik();
    return m.veri;
}}

static void p_egitim_yazdir_kume_{et}({ad} *s) {{
    fputs(p_egitim_metin_donustur_kume_{et}(s), stdout);
}}"""

    def _belki_c_tanimi(self, belki_tur):
        """Bir belki[T] türü için C struct, doğruluk, yazdırma ve metin dönüşüm yardımcıları."""
        ic = belki_tur.ic_tur
        tag = ic.etiket()
        ct = ic.c_tur()
        ad = f"p_belki_{tag}"
        dolu_ic = self._dogruluk("v.deger", ic)
        return f"""typedef struct {ad} {{
    bool var_mi;
    {ct} deger;
}} {ad};

static inline bool {ad}_dolu({ad} v) {{ return v.var_mi && ({dolu_ic}); }}

static inline void p_egitim_yazdir_belki_{tag}({ad} v) {{
    if (!v.var_mi) fputs("boş", stdout);
    else p_egitim_yazdir_{tag}(v.deger);
}}

static inline const char* p_egitim_metin_donustur_belki_{tag}({ad} v) {{
    if (!v.var_mi) return "boş";
    return p_egitim_metin_donustur_{tag}(v.deger);
}}"""

    @staticmethod
    def _ic_liste_c_tanimi(liste_tur):
        """Bir dinamik liste türü (örn. liste[liste[tam]], liste[belki[tam]], liste[boş]) için C struct ve işlemler."""
        elem = liste_tur.eleman_turu
        tag = elem.etiket()
        ct = elem.c_tur()
        ad = f"p_liste_{tag}"
        belki_metin = isinstance(elem, BelkiTur) and isinstance(elem.ic_tur, MetinTur)
        if belki_metin:
            yaz_satir = 'if (!l->elemanlar[i].var_mi) fputs("boş", stdout); else p_egitim_yazdir_metin_temsil(l->elemanlar[i].deger);'
            met_satir = 'if (!l->elemanlar[i].var_mi) p_my_ekle(&m, "boş"); else p_my_metin_temsil(&m, l->elemanlar[i].deger);'
        elif isinstance(elem, DegerTur):
            yaz_satir = CEgitimUretici._eleman_yazdir_kodu("l->elemanlar[i]", elem)
            met_satir = CEgitimUretici._eleman_metin_yapici_kodu("m", "l->elemanlar[i]", elem)
        else:
            yaz_satir = f"p_egitim_yazdir_{tag}(l->elemanlar[i]);"
            met_satir = f"p_my_ekle(&m, p_egitim_metin_donustur_{tag}(l->elemanlar[i]));"
        return f"""typedef struct {ad} {{
    int64_t kapasite;
    int64_t uzunluk;
    {ct} *elemanlar;
}} {ad};

static inline {ad}* {ad}_yeni(int64_t ilk_kapasite) {{
    {ad} *l = ({ad}*)p_egitim_arena_alloc(sizeof({ad}));
    l->kapasite = ilk_kapasite > 0 ? ilk_kapasite : 8;
    l->uzunluk = 0;
    l->elemanlar = ({ct}*)p_egitim_arena_alloc((size_t)l->kapasite * sizeof({ct}));
    return l;
}}

static inline {ad}* {ad}_ekle({ad} *l, {ct} val) {{
    if (!l) l = {ad}_yeni(8);
    if (l->uzunluk >= l->kapasite) {{
        int64_t yeni_kap = l->kapasite == 0 ? 8 : l->kapasite * 2;
        {ct} *yeni_elemanlar = ({ct}*)p_egitim_arena_alloc((size_t)yeni_kap * sizeof({ct}));
        if (l->uzunluk > 0) memcpy(yeni_elemanlar, l->elemanlar, (size_t)l->uzunluk * sizeof({ct}));
        l->elemanlar = yeni_elemanlar;
        l->kapasite = yeni_kap;
    }}
    l->elemanlar[l->uzunluk++] = val;
    return l;
}}

static inline {ct} {ad}_indeks_oku({ad} *l, int64_t idx, int satir, int sutun) {{
    int64_t uz = l ? l->uzunluk : 0;
    int64_t pos = idx >= 0 ? idx : (uz + idx);
    if (pos < 0 || pos >= uz) {{
        char msg[256], ipucu[256];
        snprintf(msg, sizeof(msg), "İndeks sınırların dışında: %" PRId64, idx);
        if (uz == 0) snprintf(ipucu, sizeof(ipucu), "Dizi boş, hiç eleman yok.");
        else snprintf(ipucu, sizeof(ipucu), "Uzunluk %" PRId64 "; geçerli indeksler 0 ile %" PRId64 " arası (sondan: -1 ile -%" PRId64 ").", uz, uz - 1, uz);
        p_egitim_tuzak("Çalışma Zamanı Hatası", msg, satir, sutun, ipucu);
    }}
    return l->elemanlar[pos];
}}

static inline void {ad}_indeks_yaz({ad} *l, int64_t idx, {ct} val, int satir, int sutun) {{
    int64_t uz = l ? l->uzunluk : 0;
    int64_t pos = idx >= 0 ? idx : (uz + idx);
    if (pos < 0 || pos >= uz) {{
        char msg[256], ipucu[256];
        snprintf(msg, sizeof(msg), "Liste boyutu aşıldı: indeks %" PRId64, idx);
        if (uz == 0) snprintf(ipucu, sizeof(ipucu), "Dizi boş, hiç eleman yok.");
        else snprintf(ipucu, sizeof(ipucu), "Uzunluk %" PRId64 "; geçerli indeksler 0 ile %" PRId64 " arası (sondan: -1 ile -%" PRId64 ").", uz, uz - 1, uz);
        p_egitim_tuzak("Çalışma Zamanı Hatası", msg, satir, sutun, ipucu);
    }}
    l->elemanlar[pos] = val;
}}

static inline {ct} {ad}_cikar({ad} *l, int64_t idx, int satir, int sutun) {{
    int64_t pos = p_egitim_cikar_konumu(l ? l->uzunluk : 0, idx, satir, sutun);
    {ct} val = l->elemanlar[pos];
    for (int64_t i = pos; i < l->uzunluk - 1; i++) l->elemanlar[i] = l->elemanlar[i + 1];
    l->uzunluk--;
    return val;
}}

static inline bool {ad}_dolu({ad} *l) {{ return l && l->uzunluk > 0; }}

static const char* p_egitim_metin_donustur_liste_{tag}({ad} *l) {{
    p_yazdir_gir();
    p_metin_yapici m = {{0}};
    p_my_ekle(&m, "[");
    for (int64_t i = 0; l && i < l->uzunluk; i++) {{
        if (i > 0) p_my_ekle(&m, ", ");
        {met_satir}
    }}
    p_my_ekle(&m, "]");
    p_yazdir_cik();
    return m.veri;
}}

static void p_egitim_yazdir_liste_{tag}({ad} *l) {{
    fputs(p_egitim_metin_donustur_liste_{tag}(l), stdout);
}}"""

    def _liste_esitlik_fonk_iste(self, st, gt, satir=0, sutun=0):
        """İki liste türü arasında değer eşitliği yapan yardımcı C fonksiyonunu kaydedip adını döndürür."""
        s_tag, g_tag = st.etiket(), gt.etiket()
        anahtar = (s_tag, g_tag)
        fn_adi = f"p_liste_esit_{s_tag}__{g_tag}"
        if anahtar in self.liste_esit_fonklar:
            return fn_adi
        se, ge = st.eleman_turu, gt.eleman_turu
        ayni_c = st.c_tur() == gt.c_tur()
        # Biri hiç doldurulmamış boş liste ([] -> BosTur) ve ötekinin C öğe türü farklıysa (örn. [] == [[1]]),
        # kaynak kesinlikle 0 uzunlukludur; uzunluk eşitliği yeterlidir.
        bos_farkli = (
            (isinstance(se, BosTur) and not isinstance(ge, (BosTur, TamTur, GercekTur, KesirTur)))
            or (isinstance(ge, BosTur) and not isinstance(se, (BosTur, TamTur, GercekTur, KesirTur)))
        )
        if bos_farkli:
            self.esit_prototipleri.append(f"static bool {fn_adi}({st.c_tur()} a, {gt.c_tur()} b);")
            kod = (
                f"static bool {fn_adi}({st.c_tur()} a, {gt.c_tur()} b) {{\n"
                f"    int64_t na = a ? a->uzunluk : 0;\n"
                f"    int64_t nb = b ? b->uzunluk : 0;\n"
                f"    return na == nb;\n"
                f"}}"
            )
            self.liste_esit_fonklar[anahtar] = kod
            return fn_adi

        se_eff = TamTur() if isinstance(se, BosTur) else se
        ge_eff = TamTur() if isinstance(ge, BosTur) else ge
        self.liste_esit_fonklar[anahtar] = ""
        self.esit_prototipleri.append(f"static bool {fn_adi}({st.c_tur()} a, {gt.c_tur()} b);")
        elem_esit = self._ikili_kod("==", "a->elemanlar[i]", se_eff, "b->elemanlar[i]", ge_eff, satir, sutun)
        satirlar = [f"static bool {fn_adi}({st.c_tur()} a, {gt.c_tur()} b) {{"]
        if ayni_c:
            satirlar.append("    if (a == b) return true;")
        satirlar += [
            "    int64_t na = a ? a->uzunluk : 0;",
            "    int64_t nb = b ? b->uzunluk : 0;",
            "    if (na != nb) return false;",
            f"    for (int64_t i = 0; i < na; i++) if (!({elem_esit})) return false;",
            "    return true;",
            "}",
        ]
        self.liste_esit_fonklar[anahtar] = "\n".join(satirlar)
        return fn_adi

    def _sozluk_esitlik_fonk_iste(self, st, gt, satir=0, sutun=0):
        """İki sözlük türü arasında sıradan bağımsız değer eşitliği yapan C fonksiyonunu kaydedip adını döndürür."""
        s_tag, g_tag = st.etiket(), gt.etiket()
        anahtar = ("sozluk", s_tag, g_tag)
        fn_adi = f"p_sozluk_esit_{s_tag}__{g_tag}"
        if anahtar in self.liste_esit_fonklar:
            return fn_adi
        sa, sd = st.anahtar_turu, st.deger_turu
        ga, gd = gt.anahtar_turu, gt.deger_turu
        ayni_c = st.c_tur() == gt.c_tur()
        bos_farkli = (
            (isinstance(sa, BosTur) and not isinstance(ga, (BosTur, TamTur, GercekTur, KesirTur)))
            or (isinstance(ga, BosTur) and not isinstance(sa, (BosTur, TamTur, GercekTur, KesirTur)))
            or (isinstance(sd, BosTur) and not isinstance(gd, (BosTur, TamTur, GercekTur, KesirTur)))
            or (isinstance(gd, BosTur) and not isinstance(sd, (BosTur, TamTur, GercekTur, KesirTur)))
        )
        if bos_farkli:
            self.esit_prototipleri.append(f"static bool {fn_adi}({st.c_tur()} a, {gt.c_tur()} b);")
            self.liste_esit_fonklar[anahtar] = (
                f"static bool {fn_adi}({st.c_tur()} a, {gt.c_tur()} b) {{\n"
                f"    int64_t na = a ? a->uzunluk : 0;\n"
                f"    int64_t nb = b ? b->uzunluk : 0;\n"
                f"    return na == nb;\n"
                f"}}"
            )
            return fn_adi
        sa_eff = TamTur() if isinstance(sa, BosTur) else sa
        sd_eff = TamTur() if isinstance(sd, BosTur) else sd
        ga_eff = TamTur() if isinstance(ga, BosTur) else ga
        gd_eff = TamTur() if isinstance(gd, BosTur) else gd
        self.liste_esit_fonklar[anahtar] = ""
        self.esit_prototipleri.append(f"static bool {fn_adi}({st.c_tur()} a, {gt.c_tur()} b);")
        # Anahtar türlerini kayıpsız dönüşüm yönünde O(n) ara (tam->gerçek, T->belki[T], belki[tam]->gerçek)
        if self._donusturulebilir_mi(sa_eff, ga_eff):
            k_ara = self._donustur("a->girdiler[i].anahtar", sa_eff, ga_eff)
            d_esit = self._ikili_kod("==", "a->girdiler[i].deger", sd_eff, "b->girdiler[gi].deger", gd_eff, satir, sutun)
            dongu = [
                "    for (int64_t i = 0; i < a->girdi_sayisi; i++) {",
                "        if (!a->girdiler[i].dolu) continue;",
                f"        int64_t gi = p_{g_tag}_bul_slot(b, {k_ara});",
                "        if (gi < 0) return false;",
                f"        if (!({d_esit})) return false;",
                "    }",
            ]
        elif self._donusturulebilir_mi(ga_eff, sa_eff):
            k_ara = self._donustur("b->girdiler[i].anahtar", ga_eff, sa_eff)
            d_esit = self._ikili_kod("==", "a->girdiler[gi].deger", sd_eff, "b->girdiler[i].deger", gd_eff, satir, sutun)
            dongu = [
                "    for (int64_t i = 0; i < b->girdi_sayisi; i++) {",
                "        if (!b->girdiler[i].dolu) continue;",
                f"        int64_t gi = p_{s_tag}_bul_slot(a, {k_ara});",
                "        if (gi < 0) return false;",
                f"        if (!({d_esit})) return false;",
                "    }",
            ]
        elif isinstance(sa_eff, BelkiTur) and self._donusturulebilir_mi(sa_eff.ic_tur, ga_eff):
            k_ara = self._donustur("a->girdiler[i].anahtar.deger", sa_eff.ic_tur, ga_eff)
            d_esit = self._ikili_kod("==", "a->girdiler[i].deger", sd_eff, "b->girdiler[gi].deger", gd_eff, satir, sutun)
            dongu = [
                "    for (int64_t i = 0; i < a->girdi_sayisi; i++) {",
                "        if (!a->girdiler[i].dolu) continue;",
                "        if (!a->girdiler[i].anahtar.var_mi) return false;",
                f"        int64_t gi = p_{g_tag}_bul_slot(b, {k_ara});",
                "        if (gi < 0) return false;",
                f"        if (!({d_esit})) return false;",
                "    }",
            ]
        elif isinstance(ga_eff, BelkiTur) and self._donusturulebilir_mi(ga_eff.ic_tur, sa_eff):
            k_ara = self._donustur("b->girdiler[i].anahtar.deger", ga_eff.ic_tur, sa_eff)
            d_esit = self._ikili_kod("==", "a->girdiler[gi].deger", sd_eff, "b->girdiler[i].deger", gd_eff, satir, sutun)
            dongu = [
                "    for (int64_t i = 0; i < b->girdi_sayisi; i++) {",
                "        if (!b->girdiler[i].dolu) continue;",
                "        if (!b->girdiler[i].anahtar.var_mi) return false;",
                f"        int64_t gi = p_{s_tag}_bul_slot(a, {k_ara});",
                "        if (gi < 0) return false;",
                f"        if (!({d_esit})) return false;",
                "    }",
            ]
        else:
            dongu = ["    return false;"]
        satirlar = [f"static bool {fn_adi}({st.c_tur()} a, {gt.c_tur()} b) {{"]
        if ayni_c:
            satirlar.append("    if (a == b) return true;")
        satirlar += [
            "    int64_t na = a ? a->uzunluk : 0;",
            "    int64_t nb = b ? b->uzunluk : 0;",
            "    if (na != nb) return false;",
            "    if (na == 0) return true;",
        ] + dongu + ["    return true;", "}"]
        self.liste_esit_fonklar[anahtar] = "\n".join(satirlar)
        return fn_adi

    def _kalip_esit_fonk_iste(self, kt, satir=0, sutun=0):
        """Aynı kalıptan iki örnek arasında yapısal değer eşitliği yapan C fonksiyonunu kaydedip adını döndürür."""
        tag = kt.etiket()
        anahtar = ("kalip", tag)
        fn_adi = f"p_kalip_esit_{tag}"
        if anahtar in self.liste_esit_fonklar:
            return fn_adi
        kb = kt.bilgi or self.tc.kalip_bilgileri[kt.ad]
        c_tur = kt.c_tur()
        self.liste_esit_fonklar[anahtar] = ""
        self.esit_prototipleri.append(f"static bool {fn_adi}({c_tur} a, {c_tur} b);")
        ops = set(kb.kurucu_alan_adlari)
        satirlar = [
            f"static bool {fn_adi}({c_tur} a, {c_tur} b) {{",
            "    if (a == b) return true;",
            "    if (!a || !b) return false;",
            f'    P_YIGIN_DENETLE("==", {satir}, {sutun});',
        ]
        for alan in kb.tum_alan_adlari:
            c_a = c_ad_parcasi(alan)
            ft = kb.alan_turleri[alan]
            esit_c = self._ikili_kod("==", f"a->a_{c_a}", ft, f"b->a_{c_a}", ft, satir, sutun)
            if alan in ops:
                satirlar.append(f"    if (a->var_{c_a} != b->var_{c_a}) return false;")
                satirlar.append(f"    if (a->var_{c_a} && !({esit_c})) return false;")
            else:
                satirlar.append(f"    if (!({esit_c})) return false;")
        satirlar += ["    return true;", "}"]
        self.liste_esit_fonklar[anahtar] = "\n".join(satirlar)
        return fn_adi

    # ------------------------------------------------------------------
    # Kalıp (struct, oluşturucu, yazdırma, bağlı metot) üretimi
    # ------------------------------------------------------------------

    @staticmethod
    def _kalip_on_bildirim(kb):
        tag = KalipTur(kb.ad, kb).etiket()
        ad = f"p_{tag}"
        return (
            f"typedef struct {ad} {ad};\n"
            f"static void p_egitim_yazdir_{tag}({ad} *o);\n"
            f"static const char* p_egitim_metin_donustur_{tag}({ad} *o);"
        )

    @staticmethod
    def _kalip_struct_tanimi(kb):
        tag = KalipTur(kb.ad, kb).etiket()
        ad = f"p_{tag}"
        ops = set(kb.kurucu_alan_adlari)
        uyeler = []
        for alan in kb.tum_alan_adlari:
            c_a = c_ad_parcasi(alan)
            ft = kb.alan_turleri[alan]
            if alan in ops:
                uyeler.append(f"    bool var_{c_a};")
            uyeler.append(f"    {ft.c_tur()} a_{c_a};")
        if not uyeler:
            uyeler.append("    uint8_t _bos;")
        return f"struct {ad} {{\n" + "\n".join(uyeler) + "\n};"

    def _kalip_yardimcilari_tanimi(self, kb):
        tag = KalipTur(kb.ad, kb).etiket()
        ad = f"p_{tag}"
        ops = set(kb.kurucu_alan_adlari)
        k_ad_kac = c_egitim_metin_kacir(kb.gorunen_ad)

        met_sat = [
            f"static const char* p_egitim_metin_donustur_{tag}({ad} *o) {{",
            "    p_yazdir_gir();",
            "    p_metin_yapici m = {0};",
            f'    p_my_ekle(&m, "{k_ad_kac}(");',
            "    bool ilk = true;",
            "    (void)ilk;",
        ]
        for alan in kb.tum_alan_adlari:
            c_a = c_ad_parcasi(alan)
            a_kac = c_egitim_metin_kacir(alan)
            ft = kb.alan_turleri[alan]
            m_val = self._eleman_metin_yapici_kodu("m", f"o->a_{c_a}", ft)
            kosul = f"if (o && o->var_{c_a})" if alan in ops else "if (o)"
            met_sat.append(f'    {kosul} {{ if (!ilk) p_my_ekle(&m, ", "); ilk = false; p_my_ekle(&m, "{a_kac}="); {m_val} }}')
        met_sat += ['    p_my_ekle(&m, ")");', "    (void)o;", "    p_yazdir_cik();", "    return m.veri;", "}"]
        yaz_sat = [
            f"static void p_egitim_yazdir_{tag}({ad} *o) {{",
            f"    fputs(p_egitim_metin_donustur_{tag}(o), stdout);",
            "}",
        ]

        parcalar = ["\n".join(met_sat), "\n".join(yaz_sat)]
        if ops:
            parcalar.append(self._nitelik_onerisi_islevi(kb, ad, ops))
            eksik = [
                f"static P_NORETURN void {ad}_eksik_alan({ad} *o, const char *alan_adi, int satir, int sutun) {{",
                "    p_metin_yapici msg = {0};",
                f'    p_my_ekle(&msg, "\'{k_ad_kac}\' nesnesinde \'");',
                "    p_my_ekle(&msg, alan_adi);",
                '    p_my_ekle(&msg, "\' adında bir özellik veya metot bulunamadı.");',
                "    p_metin_yapici ip = {0};",
                f"    const char *oneri = {ad}_nitelik_onerisi(o, alan_adi);",
                '    if (oneri) { p_my_ekle(&ip, "Acaba \'"); p_my_ekle(&ip, oneri); p_my_ekle(&ip, "\' mı demek istedin? "); }',
                '    p_my_ekle(&ip, "Mevcut özellikler: [");',
                "    bool ilk = true;",
                "    (void)ilk; (void)o;",
            ]
            for alan in kb.tum_alan_adlari:
                c_a = c_ad_parcasi(alan)
                a_kac = c_egitim_metin_kacir(alan)
                kosul = f"if (o && o->var_{c_a})" if alan in ops else "if (o)"
                eksik.append(f'    {kosul} {{ if (!ilk) p_my_ekle(&ip, ", "); ilk = false; p_my_metin_temsil(&ip, "{a_kac}"); }}')
            for m_ad in kb.metotlar:
                m_kac = c_egitim_metin_kacir(m_ad)
                eksik.append(f'    {{ if (!ilk) p_my_ekle(&ip, ", "); ilk = false; p_my_metin_temsil(&ip, "{m_kac}"); }}')
            eksik += [
                '    p_my_ekle(&ip, "]");',
                '    p_egitim_tuzak("Çalışma Zamanı Hatası", msg.veri, satir, sutun, ip.veri);',
                "}",
            ]
            parcalar.append("\n".join(eksik))
        return "\n\n".join(parcalar)

    @staticmethod
    def _nitelik_onerisi_islevi(kb, ad, ops):
        """Kurucuda sonradan eklenen alanı olan kalıbın çalışma anı önerisi: örnekte bulunan adlar arasında
        hata.en_yakin_aday'ın seçeceği ad (en_yakin_aday_sirasi: derleme anında sıralanmış adaylar; ilk bulunan
        ve Türkçe harfli ikizi bulunmayan seçilir). Adlar: kurucu alanları ve programda okunan ama kalıpta olmayanlar."""
        tum = list(kb.tum_alan_adlari) + list(kb.metotlar)

        def var_kosulu(a):
            return f"(o && o->var_{c_ad_parcasi(a)})" if a in ops else None

        sat = [f"static const char *{ad}_nitelik_onerisi({ad} *o, const char *alan_adi) {{", "    (void)o; (void)alan_adi;"]
        for aranan in list(dict.fromkeys(list(kb.kurucu_alan_adlari) + list(kb.eksik_adlari))):
            sat.append(f'    if (strcmp(alan_adi, "{c_egitim_metin_kacir(aranan)}") == 0) {{')
            for aday, ikizler in en_yakin_aday_sirasi(aranan, [a for a in tum if a != aranan]):
                if any(var_kosulu(t) is None for t in ikizler):
                    continue  # Türkçe harfli ikizi her örnekte var: bu yazım hiç önerilmez
                kosullar = [k for k in [var_kosulu(aday)] + [f"!{var_kosulu(t)}" for t in ikizler] if k]
                donus = f'return "{c_egitim_metin_kacir(aday)}";'
                if not kosullar:
                    sat.append(f"        {donus}")
                    break
                sat.append(f"        if ({' && '.join(kosullar)}) {donus}")
            else:
                sat.append("        return NULL;")
            sat.append("    }")
        sat += ["    return NULL;", "}"]
        return "\n".join(sat)

    def _kalip_yeni_fonk_uret(self, kb):
        tag = KalipTur(kb.ad, kb).etiket()
        ad = f"p_{tag}"
        eski_islev, eski_kisa, eski_gir = self.aktif_islev, self.aktif_kisa, self.girinti
        self.aktif_islev = None
        self.aktif_kisa = None
        self.girinti = 1
        satirlar = [
            f"static {ad}* {ad}_yeni(void) {{",
        ]
        if self.cok_dosyali:
            satirlar.append(
                f"    const p_kaynak_baglam _p_eski_kyn = p_kaynak_degistir(&p_egitim_kaynaklar[{kb.kaynak_id}]);"
            )
        satirlar += [
            f"    {ad} *o = ({ad}*)p_egitim_arena_alloc(sizeof({ad}));",
            "    memset(o, 0, sizeof(*o));",
            f"    {ad} *pu_bu = o; {ad} *pu_kendisi = o; (void)pu_bu; (void)pu_kendisi;",
        ]
        eklenen_ic = ["bu", "kendisi"]
        self.ic_adlar.extend(eklenen_ic)
        tanimli_yerel = set()
        try:
            for alan_ad, deger_d, _stmt, _bt in kb.bildirilen_alanlar:
                ft = kb.alan_turleri[alan_ad]
                c_alan = c_ad_donustur(alan_ad)
                c_parca = c_ad_parcasi(alan_ad)
                val_kod = self._ifade_uret(deger_d, ft) if deger_d is not None else self._ilk_deger(ft)
                if alan_ad not in tanimli_yerel:
                    satirlar.append(f"    {ft.c_tur()} {c_alan} = {val_kod}; (void){c_alan};")
                    tanimli_yerel.add(alan_ad)
                    self.ic_adlar.append(alan_ad)
                    eklenen_ic.append(alan_ad)
                else:
                    satirlar.append(f"    {c_alan} = {val_kod};")
                satirlar.append(f"    o->a_{c_parca} = {c_alan};")
        finally:
            for _ in eklenen_ic:
                self.ic_adlar.pop()
            self.aktif_islev, self.aktif_kisa, self.girinti = eski_islev, eski_kisa, eski_gir
        if self.cok_dosyali:
            satirlar.append("    p_kaynak_geri_yukle(_p_eski_kyn);")
        satirlar += ["    return o;", "}"]
        return "\n".join(satirlar)

    def _bagli_metot_trampoline_uret(self, kb, fn_m, ornek, it):
        tag = it.etiket()
        k_tag = KalipTur(kb.ad, kb).etiket()
        tramp = f"p_bm_tramp_{c_ad_parcasi(kb.ad)}__{c_ad_parcasi(fn_m.ad)}__{tag}"
        params = ["void *_ortam_raw"]
        arg_c = [f"(p_{k_tag}*)_ortam_raw"]
        for i, (pt_it, pt_ornek) in enumerate(zip(it.param_turleri, ornek.param_turleri[1:])):
            params.append(f"{pt_it.c_tur()} _a{i}")
            arg_c.append(self._donustur(f"_a{i}", pt_it, pt_ornek))
        cagri = f"{ornek.c_fonk_adi}({', '.join(arg_c)})"
        donus = self._donustur(cagri, ornek.donus_turu, it.donus_turu)
        return (
            f"static {it.donus_turu.c_tur()} {tramp}({', '.join(params)}) {{\n"
            f"    return {donus};\n"
            f"}}"
        )

    # ------------------------------------------------------------------
    # Program ve işlevler
    # ------------------------------------------------------------------

    def uret(self):
        for (ad, etiketler), ornek in self.tc.islev_ornekleri.items():
            ornek.c_fonk_adi = "p_fn_" + c_ad_parcasi(ad) + ("__" + "__".join(etiketler) if etiketler else "")

        kullanilan_kbler = [kb for kb in self.tc.kalip_bilgileri.values() if kb.ad in self.tc.kullanilan_kaliplar]

        # Kalıp oluşturucularını, işlev/kısa işlev gövdelerini ve main'i üret (bu sırada eşitlik yardımcıları da toplanır)
        kalip_yeni_govdeleri = []
        for kb in kullanilan_kbler:
            kalip_yeni_govdeleri.append(self._kalip_yeni_fonk_uret(kb))
            kalip_yeni_govdeleri.append("")

        islev_govdeleri = []
        for ornek in self.tc.islev_ornekleri.values():
            islev_govdeleri.append(self._islev_govdesi_uret(ornek))
            islev_govdeleri.append("")

        kisa_govdeleri = []
        for ko in self.tc.kisa_ornekleri.values():
            kisa_govdeleri.append(self._kisa_islev_govdesi_uret(ko))
            kisa_govdeleri.append("")

        main_satirlar = ["int main(int argc, char **argv) {", "    p_egitim_argc = argc;",
                         "    p_egitim_argv = argv;", "    p_bellek_baslat();",
                         "    p_yigin_baslat(P_YIGIN_ADRESI());"]
        self.girinti = 1
        self.aktif_islev = None
        self.aktif_kisa = None
        for d in self.ast.deyimler:
            if not isinstance(d, (IslevTanimDugumu, KalipTanimDugumu)):
                kod = self._deyim_uret(d)
                if kod:
                    main_satirlar.append(kod)
        main_satirlar.append(f"\n{self._bosluk()}p_egitim_arena_free_all();")
        main_satirlar.append(f"{self._bosluk()}return 0;")
        main_satirlar.append("}\n")

        # Aşama 3.2b: çağrılarda kullanılan varsayılan parametre ifadeleri (tanım ortamında, küresel bağlamda)
        varsayilan_prototipleri, varsayilan_govdeleri = self._varsayilan_thunk_govdeleri_uret()

        c_cikti = []

        # Meta Veriler (çok dosyalı modül bağlamları dahil)
        for k_idx, (k_dosya, k_satirlar) in enumerate(self.kaynak_dosyalari):
            c_cikti.append(f"static const char *p_egitim_kaynak_{k_idx}_satirlari[] = {{")
            for sat in k_satirlar:
                c_cikti.append(f'    "{c_egitim_metin_kacir(sat)}",')
            if not k_satirlar:
                c_cikti.append('    ""')
            c_cikti.append("};")
        if self.cok_dosyali:
            c_cikti.append("static const p_kaynak_baglam p_egitim_kaynaklar[] = {")
            for k_idx, (k_dosya, k_satirlar) in enumerate(self.kaynak_dosyalari):
                c_cikti.append(
                    f'    {{ "{c_egitim_metin_kacir(k_dosya)}", p_egitim_kaynak_{k_idx}_satirlari, {len(k_satirlar)} }},'
                )
            c_cikti.append("};")
        ana_dosya_meta = self.kaynak_dosyalari[0][0]
        c_cikti.append(f'const char *p_egitim_dosya_adi = "{c_egitim_metin_kacir(ana_dosya_meta)}";')
        c_cikti.append("const char **p_egitim_kaynak_satirlari = p_egitim_kaynak_0_satirlari;")
        c_cikti.append(f"int p_egitim_kaynak_satir_sayisi = {len(self.satirlar)};\n")

        # Kalıp ön bildirimleri (dinamik belki/liste/sözlük/işlev türleri kalıp işaretçilerini kullanabilsin)
        if kullanilan_kbler:
            c_cikti.append("/* Kalıp Ön Bildirimleri */")
            for kb in kullanilan_kbler:
                c_cikti.append(self._kalip_on_bildirim(kb))
            c_cikti.append("")

        # Dinamik tür tanımları (belki[T], işlev, sözlük ve temel dışı listeler, içten dışa sırada)
        dinamik_turler = self._dinamik_turleri_topla()
        if dinamik_turler:
            c_cikti.append("/* Dinamik Liste, Sözlük, Belki ve İşlev Türleri */")
            for kind, tur in dinamik_turler:
                if kind == "belki":
                    c_cikti.append(self._belki_c_tanimi(tur))
                elif kind == "islev":
                    c_cikti.append(self._islev_c_tanimi(tur))
                elif kind == "kayit":
                    c_cikti.append(self._kayit_c_tanimi(tur))
                elif kind == "sozluk":
                    c_cikti.append(self._sozluk_c_tanimi(tur))
                elif kind == "kume":
                    c_cikti.append(self._kume_c_tanimi(tur))
                else:
                    c_cikti.append(self._ic_liste_c_tanimi(tur))
                c_cikti.append("")

        # Kalıp yapı tanımları ve yazdırma/hata yardımcıları
        if kullanilan_kbler:
            c_cikti.append("/* Kalıp Yapı Tanımları ve Yardımcıları */")
            for kb in kullanilan_kbler:
                c_cikti.append(self._kalip_struct_tanimi(kb))
                c_cikti.append("")
            for kb in kullanilan_kbler:
                c_cikti.append(self._kalip_yardimcilari_tanimi(kb))
                c_cikti.append("")

        # Kapanış ortam yapıları
        ortamlar = [self._ortam_struct_uret(ko) for ko in self.tc.kisa_ornekleri.values() if ko.yakalananlar]
        if ortamlar:
            c_cikti.append("/* Kapanış Ortamları */")
            for o_kod in ortamlar:
                c_cikti.append(o_kod)
                c_cikti.append("")

        # Eşitlik yardımcıları (liste, sözlük, kalıp; döngüsel türler için ön bildirimler önce)
        if self.liste_esit_fonklar:
            c_cikti.append("/* Eşitlik Yardımcıları */")
            if self.esit_prototipleri:
                c_cikti.extend(self.esit_prototipleri)
                c_cikti.append("")
            for fn_kod in self.liste_esit_fonklar.values():
                if fn_kod:
                    c_cikti.append(fn_kod)
                    c_cikti.append("")

        # Aşama 3.1b+ yardımcıları (sıralama, harf tabloları, dosya, zaman, derin kopya): yalnız kullanılanlar
        if self.ek_yardimcilar or self.kopya_prototipleri:
            c_cikti.append("/* Ek Çalışma Zamanı Yardımcıları */")
            if "kopya_memo" in self.ek_yardimcilar:
                c_cikti.append(self.ek_yardimcilar["kopya_memo"])
                c_cikti.append("")
            if self.kopya_prototipleri:
                c_cikti.extend(self.kopya_prototipleri)
                c_cikti.append("")
            for y_ad, fn_kod in self.ek_yardimcilar.items():
                if y_ad == "kopya_memo" or not fn_kod:
                    continue
                c_cikti.append(fn_kod)
                c_cikti.append("")

        # Küresel değişkenler dosya düzeyinde: işlevler de erişebilsin (eğitim kapsam kuralı)
        for ad, tur in self.tc.global_turler.items():
            c_cikti.append(f"static {tur.c_tur()} {c_ad_donustur(ad)} = {self._ilk_deger(tur)};")
            if ad in self.tc.kuresel_bayrak:
                c_cikti.append(f"static bool {c_ad_donustur(ad)}__a = false;")
            if ad in self.tc.global_sabitler:
                c_cikti.append(f"static bool {c_ad_donustur(ad)}__s = false;")
        c_cikti.append("")

        # Kalıp Oluşturucu ve İşlev Prototipleri
        for kb in kullanilan_kbler:
            k_ad = f"p_{KalipTur(kb.ad, kb).etiket()}"
            c_cikti.append(f"static {k_ad}* {k_ad}_yeni(void);")
        for ornek in self.tc.islev_ornekleri.values():
            imza, _kopyalar = self._imza_ve_kopyalar(ornek)
            c_cikti.append(imza + ";")
        for ko in self.tc.kisa_ornekleri.values():
            c_cikti.append(self._kisa_imza(ko)[0] + ";")
        c_cikti.extend(varsayilan_prototipleri)
        c_cikti.append("")

        # Değer olarak geçilen adlı işlev ve bağlı metot trampoline'ları
        if self.tc.adli_islev_referanslari:
            c_cikti.append("/* Değer Olarak Geçilen Adlı İşlev Sarmalayıcıları */")
            gorulen_kimlik = set()
            for fn, _o, _it in self.tc.adli_islev_referanslari.values():
                fp = c_ad_parcasi(fn.ad)
                if fp not in gorulen_kimlik:
                    gorulen_kimlik.add(fp)
                    c_cikti.append(f"static const char p_kimlik_{fp} = 0;")
            for fn, ornek, it in self.tc.adli_islev_referanslari.values():
                c_cikti.append(self._adli_trampoline_uret(fn, ornek, it))
                c_cikti.append("")
        if self.tc.bagli_metot_referanslari:
            c_cikti.append("/* Bağlı Metot Sarmalayıcıları */")
            for kb, fn_m, ornek, it in self.tc.bagli_metot_referanslari.values():
                c_cikti.append(self._bagli_metot_trampoline_uret(kb, fn_m, ornek, it))
                c_cikti.append("")

        # Kalıp Oluşturucuları, İşlev Gövdeleri, Kısa İşlev Gövdeleri ve main
        c_cikti.extend(varsayilan_govdeleri)
        c_cikti.extend(kalip_yeni_govdeleri)
        c_cikti.extend(kisa_govdeleri)
        c_cikti.extend(islev_govdeleri)
        c_cikti.extend(main_satirlar)
        govde = "\n".join(c_cikti)
        # Gerçek sayı kullanmayan program libmpdec'e bağlanmaz (double arka ucu orada hiç kullanılmaz)
        gercek_var = re.search(r"\bp_(?:g_|sayi\b|gercek|(?:(?:liste|belki)_)+gercek|islev_\w*gercek|sozluk_\w*gercek|egitim_\w*gercek|deger\b)|\bP_G_SIFIR\b", govde) is not None
        self.mpdec_gerekir = self.ondalik and gercek_var
        # Kesir çalışma anı yalnız kesir kullanan programa eklenir (liste/sözlük tanımlarından önce gerekir)
        kesir_kodu = ""
        if re.search(r"\bp_kesir", govde):
            kesir_kodu = C_KESIR + (C_KESIR_GERCEK_ONDALIK if self.mpdec_gerekir else C_KESIR_GERCEK_DOUBLE) \
                + C_KESIR_GERCEK_ORTAK + "\n"
        deger_kodu = c_deger_calisma_ani() + "\n" if re.search(r"\bp_deger\b", govde) else ""
        return c_egitim_baslik(ondalik=self.mpdec_gerekir) + "\n" + kesir_kodu + deger_kodu + govde

    def _ortam_struct_uret(self, ko):
        alanlar = []
        for ad, tur in ko.yakalananlar.items():
            c_ad = c_ad_donustur(ad)
            alanlar.append(f"    {tur.c_tur()} *{c_ad};")
            if self._kisa_dis_bayrakli_mi(ko, ad):
                alanlar.append(f"    bool *{c_ad}__a;")
        return f"typedef struct {ko.c_ortam_adi} {{\n" + "\n".join(alanlar) + f"\n}} {ko.c_ortam_adi};"

    def _kisa_imza(self, ko):
        it = ko.imza
        donus_c = it.donus_turu.c_tur()
        params = ["void *_ortam_raw"]
        kopyalar = []
        for p_ad, p_tur in zip(ko.dugum.parametreler, it.param_turleri):
            c_ad = c_ad_donustur(p_ad)
            if p_ad in ko.kutulu_paramlar:
                params.append(f"{p_tur.c_tur()} {c_ad}__p")
                kopyalar.append(f"{p_tur.c_tur()} *{c_ad} = ({p_tur.c_tur()}*)p_egitim_arena_alloc(sizeof({p_tur.c_tur()})); *{c_ad} = {c_ad}__p;")
            else:
                params.append(f"{p_tur.c_tur()} {c_ad}")
        return f"static {donus_c} {ko.c_fonk_adi}({', '.join(params)})", kopyalar

    def _kisa_islev_govdesi_uret(self, ko):
        for dugum, alanlar in ko.notlar.items():
            for alan, deger in alanlar.items():
                setattr(dugum, alan, deger)
        eski_islev = self.aktif_islev
        eski_kisa = self.aktif_kisa
        eski_dene = self.dene_yigini
        self.aktif_islev = self.tc._dis_islev_ornegi(ko)
        self.aktif_kisa = ko
        self.dene_yigini = []
        self.girinti = 1
        imza, kopyalar = self._kisa_imza(ko)
        satirlar = [imza + " {"]
        if ko.yakalananlar:
            satirlar.append(f"    {ko.c_ortam_adi} *_ortam = ({ko.c_ortam_adi}*)_ortam_raw;")
            satirlar.append("    (void)_ortam;")
        else:
            satirlar.append("    (void)_ortam_raw;")
        for k in kopyalar:
            satirlar.append(f"    {k}")
        if self.cok_dosyali:
            k_id = getattr(ko.dugum, "kaynak_id", 0)
            satirlar.append(f"    const p_kaynak_baglam _p_eski_kyn = p_kaynak_degistir(&p_egitim_kaynaklar[{k_id}]);")
        satirlar.append(f'    P_YIGIN_DENETLE("isimsiz", {ko.dugum.satir or 0}, {ko.dugum.sutun or 0});')
        try:
            donus_kod = self._ifade_uret(ko.dugum.govde, ko.imza.donus_turu)
        finally:
            self.dene_yigini = eski_dene
        if self.cok_dosyali:
            satirlar.append(f"    {ko.imza.donus_turu.c_tur()} _kr = {donus_kod};")
            satirlar.append("    p_kaynak_geri_yukle(_p_eski_kyn);")
            satirlar.append("    return _kr;")
        else:
            satirlar.append(f"    return {donus_kod};")
        satirlar.append("}")
        self.aktif_islev = eski_islev
        self.aktif_kisa = eski_kisa
        return "\n".join(satirlar)

    def _adli_trampoline_uret(self, fn, ornek, it):
        tag = it.etiket()
        fn_parca = c_ad_parcasi(fn.ad)
        tramp_adi = f"p_tramp_{fn_parca}__{tag}"
        nesne_adi = f"p_islev_nesne_{fn_parca}__{tag}"
        params = ["void *_ortam_raw"]
        arg_c = []
        for i, (pt_it, pt_ornek) in enumerate(zip(it.param_turleri, ornek.param_turleri)):
            params.append(f"{pt_it.c_tur()} _a{i}")
            arg_c.append(self._donustur(f"_a{i}", pt_it, pt_ornek))
        cagri = f"{ornek.c_fonk_adi}({', '.join(arg_c)})"
        donus = self._donustur(cagri, ornek.donus_turu, it.donus_turu)
        fn_gorunen = getattr(fn, "gorunen_ad", None) or fn.ad
        temsil = c_egitim_metin_kacir(f"<işlev {fn_gorunen}({', '.join(fn.parametreler)})>")
        return (
            f"static {it.donus_turu.c_tur()} {tramp_adi}({', '.join(params)}) {{\n"
            f"    (void)_ortam_raw;\n"
            f"    return {donus};\n"
            f"}}\n"
            f"static p_{tag} {nesne_adi} = {{ .fn = {tramp_adi}, .ortam = NULL, .temsil = \"{temsil}\", .kimlik = &p_kimlik_{fn_parca} }};"
        )

    @staticmethod
    def _volatile_tur(c_tur, volatile_mi):
        if not volatile_mi:
            return c_tur
        return f"{c_tur} volatile" if c_tur.rstrip().endswith("*") else f"volatile {c_tur}"

    def _imza_ve_kopyalar(self, ornek, volatile_adlar=()):
        """C imzası örneğin anahtar türleriyle kurulur; gövdede genişleyen ya da kapanış tarafından yakalanan
        parametreler ayrı adla alınıp yerel kopyaya / arena kutusuna alınır. volatile_adlar: dene gövdesinde atanan
        parametreler (setjmp/longjmp kuralı) volatile yerel kopyaya alınır."""
        donus_c = ornek.donus_turu.c_tur()
        param_list, kopyalar = [], []
        for p_ad, p_tur in zip(ornek.param_adlari, ornek.param_turleri):
            yerel = ornek.yerel_turler.get(p_ad, p_tur)
            c_ad = c_ad_donustur(p_ad)
            kutulu = p_ad in ornek.kutulu_yereller
            if kutulu:
                param_list.append(f"{p_tur.c_tur()} {c_ad}__p")
                kopyalar.append(
                    f"{yerel.c_tur()} *{c_ad} = ({yerel.c_tur()}*)p_egitim_arena_alloc(sizeof({yerel.c_tur()})); "
                    f"*{c_ad} = {self._donustur(c_ad + '__p', p_tur, yerel)};"
                )
            elif p_tur.c_tur() == yerel.c_tur() and p_ad not in volatile_adlar:
                param_list.append(f"{p_tur.c_tur()} {c_ad}")
            else:
                v_tur = self._volatile_tur(yerel.c_tur(), p_ad in volatile_adlar)
                param_list.append(f"{p_tur.c_tur()} {c_ad}__p")
                kopyalar.append(f"{v_tur} {c_ad} = {self._donustur(c_ad + '__p', p_tur, yerel)}; (void){c_ad};")
        params_str = ", ".join(param_list) if param_list else "void"
        return f"static {donus_c} {ornek.c_fonk_adi}({params_str})", kopyalar

    def _islev_govdesi_uret(self, ornek):
        for dugum, alanlar in ornek.notlar.items():
            for alan, deger in alanlar.items():
                setattr(dugum, alan, deger)
        self.aktif_islev = ornek
        self.aktif_kisa = None
        self.girinti = 1
        fn = ornek.orijinal_dugum
        # setjmp/longjmp (C11 7.13.2.1): dene gövdesinde değişen otomatik yereller longjmp sonrası belirsiz olmasın
        dene_degisenler = self._dene_icinde_atananlar(fn.govde)
        imza, kopyalar = self._imza_ve_kopyalar(ornek, volatile_adlar=dene_degisenler)
        fn_gorunen = getattr(fn, "gorunen_ad", None) or fn.ad
        satirlar = [imza + " {"]
        if self.cok_dosyali:
            k_id = getattr(fn, "kaynak_id", 0)
            satirlar.append(
                f"{self._bosluk()}const p_kaynak_baglam _p_eski_kyn = p_kaynak_degistir(&p_egitim_kaynaklar[{k_id}]);"
            )
        satirlar.append(f'{self._bosluk()}P_YIGIN_DENETLE("{c_egitim_metin_kacir(fn_gorunen)}", {fn.satir or 0}, {fn.sutun or 0});')
        for k in kopyalar:
            satirlar.append(f"{self._bosluk()}{k}")
        params_set = set(ornek.param_adlari)
        bayrakli = self.tc.yerel_bayrak.get(ornek.ad, set())
        sabitler = self.tc.yerel_sabitler.get(ornek.ad, set())
        for ad, tur in ornek.yerel_turler.items():
            if ad not in params_set:
                c_ad = self._c_ad(ad)
                if ad == ornek.ek_kendisi:
                    ilk_p = ornek.param_adlari[0]
                    ilk_val = f"(*{c_ad_donustur(ilk_p)})" if ilk_p in ornek.kutulu_yereller else c_ad_donustur(ilk_p)
                    if ad in ornek.kutulu_yereller:
                        satirlar.append(
                            f"{self._bosluk()}{tur.c_tur()} *{c_ad} = ({tur.c_tur()}*)p_egitim_arena_alloc(sizeof({tur.c_tur()})); "
                            f"*{c_ad} = {ilk_val}; (void){c_ad};"
                        )
                    else:
                        satirlar.append(f"{self._bosluk()}{tur.c_tur()} {c_ad} = {ilk_val}; (void){c_ad};")
                    continue
                if ad in ornek.kutulu_yereller:
                    satirlar.append(
                        f"{self._bosluk()}{tur.c_tur()} *{c_ad} = ({tur.c_tur()}*)p_egitim_arena_alloc(sizeof({tur.c_tur()})); "
                        f"*{c_ad} = {self._ilk_deger(tur)};"
                    )
                    if ad in bayrakli:
                        satirlar.append(
                            f"{self._bosluk()}bool *{c_ad}__a = (bool*)p_egitim_arena_alloc_atomik(sizeof(bool)); *{c_ad}__a = false;"
                        )
                else:
                    v_tur = self._volatile_tur(tur.c_tur(), ad in dene_degisenler)
                    vol = "volatile " if ad in dene_degisenler else ""
                    satirlar.append(f"{self._bosluk()}{v_tur} {c_ad} = {self._ilk_deger(tur)}; (void){c_ad};")
                    if ad in bayrakli:
                        satirlar.append(f"{self._bosluk()}{vol}bool {c_ad}__a = false;")
                if ad in sabitler:
                    vol = "volatile " if ad in dene_degisenler else ""
                    satirlar.append(f"{self._bosluk()}{vol}bool {c_ad}__s = false; (void){c_ad}__s;")
            elif ad in sabitler:
                c_ad = self._c_ad(ad)
                satirlar.append(f"{self._bosluk()}bool {c_ad}__s = false; (void){c_ad}__s;")
        for d in fn.govde:
            kod = self._deyim_uret(d)
            if kod:
                satirlar.append(kod)
        if self.cok_dosyali:
            satirlar.append(f"{self._bosluk()}p_kaynak_geri_yukle(_p_eski_kyn);")
        satirlar.append(f"{self._bosluk()}return {self._ilk_deger(ornek.donus_turu)};")
        satirlar.append("}")
        self.aktif_islev = None
        return "\n".join(satirlar)

    # ------------------------------------------------------------------
    # Deyimler
    # ------------------------------------------------------------------

    def _govde_uret(self, deyimler, satirlar):
        self.girinti += 1
        for stmt in deyimler or ():
            k = self._deyim_uret(stmt)
            if k:
                satirlar.append(k)
        self.girinti -= 1

    _DONGU_DEYIMLERI = (IkenDugumu, OlanaKadarDugumu, KezTekrarlaDugumu, SurekliTekrarlaDugumu, IcinDugumu, HerDugumu)

    @staticmethod
    def _dene_icinde_atananlar(govde):
        """setjmp/longjmp kuralı: dene gövdesinde veya 'olmazsa' içeren işlevde değişip longjmp sonrası okunabilen
        otomatik yereller volatile olmalı."""
        adlar = set()
        olmazsa_var = [False]

        def ifade_olmazsa_tara(dugum):
            if dugum is None or olmazsa_var[0]:
                return
            if isinstance(dugum, OlmazsaDugumu):
                olmazsa_var[0] = True
                return
            if isinstance(dugum, KisaIslevDugumu):
                return
            for attr in dir(dugum):
                if attr.startswith("_"):
                    continue
                val = getattr(dugum, attr, None)
                if isinstance(val, Dugum):
                    ifade_olmazsa_tara(val)
                elif isinstance(val, (list, tuple)):
                    for item in val:
                        if isinstance(item, Dugum):
                            ifade_olmazsa_tara(item)
                        elif isinstance(item, (list, tuple)):
                            for sub in item:
                                if isinstance(sub, Dugum):
                                    ifade_olmazsa_tara(sub)

        def gez(deyimler):
            for d in deyimler or ():
                if not olmazsa_var[0]:
                    ifade_olmazsa_tara(d)
                if isinstance(d, DeneDugumu):
                    adlar.update(TurCikarici._atanan_adlari_topla(d.dene_govde))
                    gez(d.dene_govde)
                    gez(d.yakala_govde)
                elif isinstance(d, EgerDugumu):
                    gez(d.govde)
                    for _k, g in d.degilse_egerler or ():
                        gez(g)
                    gez(d.degilse_govde)
                elif isinstance(d, CEgitimUretici._DONGU_DEYIMLERI):
                    gez(d.govde)
                elif isinstance(d, SecimDugumu):
                    for _v, g in d.durumlar or ():
                        gez(g)
                    gez(d.varsayilan)
                elif isinstance(d, ModulBlokDugumu):
                    gez(d.govde)

        gez(govde)
        if olmazsa_var[0]:
            adlar.update(TurCikarici._atanan_adlari_topla(govde))
        return adlar

    def _deyim_uret(self, d):
        """Deyim üretimi; döngülerde derinlik izlenir: dene içinden kır/devam yalnız o döngüde açılan dene çerçevelerini
        kapatır, döndür işlevde açık bütün çerçeveleri."""
        if isinstance(d, self._DONGU_DEYIMLERI):
            self.dongu_derinligi += 1
            try:
                return self._deyim_uret_ham(d)
            finally:
                self.dongu_derinligi -= 1
        return self._deyim_uret_ham(d)

    def _deyim_uret_ham(self, d):
        if d is None:
            return ""
        b = self._bosluk()

        if isinstance(d, ModulBlokDugumu):
            satirlar = [f"{b}{{"]
            vk = self._yeni_gecici("kb")
            if self.cok_dosyali:
                satirlar.append(
                    f"{b}    const p_kaynak_baglam {vk} = p_kaynak_degistir(&p_egitim_kaynaklar[{d.kaynak_id}]);"
                )
            self._govde_uret(d.govde, satirlar)
            if self.cok_dosyali:
                satirlar.append(f"{b}    p_kaynak_geri_yukle({vk});")
            satirlar.append(f"{b}}}")
            return "\n".join(satirlar)

        if isinstance(d, TuzakDugumu):
            hz = self._hazir_tuzak_kodu(d)
            ip = f'"{c_egitim_metin_kacir(d.ipucu)}"' if d.ipucu else "NULL"
            tuzak = (
                f'p_egitim_tuzak("{c_egitim_metin_kacir(d.tur_adi)}", '
                f'"{c_egitim_metin_kacir(d.mesaj)}", {d.satir or 0}, {d.sutun or 0}, {ip});'
            )
            return f"{b}{{ {hz}{tuzak} }}" if hz else f"{b}{tuzak}"

        if isinstance(d, DeneDugumu):
            # Yorumlayıcı: denetim akışı ve zaman aşımı dışındaki her hata yakalanır; yakala değişkenine hatanın iletisi
            # Ortam.ata (düz atama) ile bağlanır; yakala gövdesi aynı kapsamda çalışır
            vc = self._yeni_gecici("dc")
            satirlar = [
                f"{b}{{",
                f"{b}    p_dene_cerceve {vc};",
                f"{b}    {vc}.onceki = p_dene_ust;",
                f"{b}    {vc}.dosya_adi = p_egitim_dosya_adi;",
                f"{b}    {vc}.kaynak_satirlari = p_egitim_kaynak_satirlari;",
                f"{b}    {vc}.kaynak_satir_sayisi = p_egitim_kaynak_satir_sayisi;",
                f"{b}    p_dene_ust = &{vc};",
                f"{b}    if (setjmp({vc}.nokta) == 0) {{",
            ]
            self.dene_yigini.append((vc, self.dongu_derinligi))
            self.girinti += 1
            try:
                self._govde_uret(d.dene_govde, satirlar)
            finally:
                self.dene_yigini.pop()
                self.girinti -= 1
            satirlar.append(f"{b}        p_dene_ust = {vc}.onceki;")
            satirlar.append(f"{b}    }} else {{")
            eski_ileti = self.aktif_yakala_iletisi
            self.aktif_yakala_iletisi = "p_dene_ileti"
            self.girinti += 2
            try:
                k = self._deyim_uret(yakala_atamasi(d))
                if k:
                    satirlar.append(k)
            finally:
                self.aktif_yakala_iletisi = eski_ileti
                self.girinti -= 2
            self.girinti += 1
            try:
                self._govde_uret(d.yakala_govde, satirlar)
            finally:
                self.girinti -= 1
            satirlar.append(f"{b}    }}")
            satirlar.append(f"{b}}}")
            return "\n".join(satirlar)

        if isinstance(d, DegiskenTanimDugumu):
            hedef_tur = self._degisken_turu(d.ad)
            val_kod = self._ifade_uret(d.deger, hedef_tur) if d.deger is not None else self._ilk_deger(hedef_tur)
            return f"{b}{self._yazma_kodu(d.ad, val_kod, d)}"

        if isinstance(d, AtamaDugumu):
            if isinstance(d.hedef, DegiskenDugumu):
                ad = d.hedef.ad
                hz = self._hazir_tuzak_kodu(d.hedef)
                hedef_tur = self._degisken_turu(ad)
                golge = ad in (getattr(d, "golge_yazma", None) or {})
                if d.islec == "=":
                    if golge:
                        yaz = self._yazma_kodu(ad, self._ifade_uret(d.deger), d, deger_turu=self._tur(d.deger))
                    else:
                        yaz = self._yazma_kodu(ad, self._ifade_uret(d.deger, hedef_tur), d)
                else:
                    gecici = IkiTerimliIslemDugumu(d.hedef, d.islec[:-1], d.deger, satir=d.satir, sutun=d.sutun)
                    gecici.cikarilan_tur = getattr(d, "bilesik_tur", hedef_tur)
                    if golge:
                        yaz = self._yazma_kodu(ad, self._ifade_uret(gecici), d, deger_turu=self._tur(gecici))
                    else:
                        yaz = self._yazma_kodu(ad, self._ifade_uret(gecici, hedef_tur), d)
                return f"{b}{{ {hz}{yaz} }}" if hz else f"{b}{yaz}"
            if isinstance(d.hedef, IndeksErisimDugumu):
                return self._indeks_atama_uret(d)
            if isinstance(d.hedef, NitelikErisimDugumu):
                return self._nitelik_atama_uret(d)

        if isinstance(d, EgerDugumu):
            satirlar = [f"{b}if ({self._kosul_kodu(d.kosul)}) {{"]
            self._govde_uret(d.govde, satirlar)
            for k_dugum, g_dugumler in d.degilse_egerler:
                satirlar.append(f"{b}}} else if ({self._kosul_kodu(k_dugum)}) {{")
                self._govde_uret(g_dugumler, satirlar)
            if d.degilse_govde:
                satirlar.append(f"{b}}} else {{")
                self._govde_uret(d.degilse_govde, satirlar)
            satirlar.append(f"{b}}}")
            return "\n".join(satirlar)

        if isinstance(d, IkenDugumu):
            satirlar = [f"{b}while ({self._kosul_kodu(d.kosul)}) {{"]
            self._govde_uret(d.govde, satirlar)
            satirlar.append(f"{b}}}")
            return "\n".join(satirlar)

        if isinstance(d, OlanaKadarDugumu):
            satirlar = [f"{b}while (!({self._kosul_kodu(d.kosul)})) {{"]
            self._govde_uret(d.govde, satirlar)
            satirlar.append(f"{b}}}")
            return "\n".join(satirlar)

        if isinstance(d, KezTekrarlaDugumu):
            var_i = self._yeni_gecici("i")
            var_n = self._yeni_gecici("n")
            adet = self._tam_kodu(d.adet, "Tekrar sayısı tam sayı olmalı.", d)
            satirlar = [
                f"{b}int64_t {var_n} = {adet};",
                f"{b}for (int64_t {var_i} = 0; {var_i} < {var_n}; {var_i}++) {{",
            ]
            self._govde_uret(d.govde, satirlar)
            satirlar.append(f"{b}}}")
            return "\n".join(satirlar)

        if isinstance(d, SurekliTekrarlaDugumu):
            satirlar = [f"{b}while (1) {{"]
            self._govde_uret(d.govde, satirlar)
            satirlar.append(f"{b}}}")
            return "\n".join(satirlar)

        if isinstance(d, IcinDugumu):
            # Yorumlayıcı: başlangıç, bitiş, adım sırayla değerlendirilir; hepsi tam değerli olmalı; adım 0 olamaz.
            mesaj = "Döngü aralık değerleri tamsayı olmalıdır."
            vb, vt, va, vk, vs = (self._yeni_gecici(x) for x in ("bas", "bit", "adim", "k", "son"))
            satirlar = [
                f"{b}int64_t {vb} = {self._tam_kodu(d.baslangic, mesaj, d)};",
                f"{b}int64_t {vt} = {self._tam_kodu(d.bitis, mesaj, d)};",
                f"{b}int64_t {va} = {self._tam_kodu(d.adim, mesaj, d) if d.adim is not None else '1'};",
                f'{b}if ({va} == 0) p_egitim_tuzak("Çalışma Zamanı Hatası", "Döngü adımı 0 olamaz.", {d.satir}, {d.sutun}, NULL);',
                # Gizli sayaç: döngü bitince değişken son değeri taşır; gövdedeki atama yinelemeyi bozmaz.
                # Taşmada (sınır INT64'e dayanırsa) döngü biter; 'devam' artırma kısmını atlamaz.
                f"{b}bool {vs} = false;",
                f"{b}for (int64_t {vk} = {vb}; !{vs} && ({va} > 0 ? {vk} <= {vt} : {vk} >= {vt}); {vs} = __builtin_add_overflow({vk}, {va}, &{vk})) {{",
                f"{b}    {self._yazma_kodu(d.degisken_adi, self._donustur(vk, TamTur(), self._degisken_turu(d.degisken_adi)), d)}",
            ]
            self._govde_uret(d.govde, satirlar)
            satirlar.append(f"{b}}}")
            return "\n".join(satirlar)

        if isinstance(d, HerDugumu) and isinstance(belkisiz(self._tur(d.dizi_ifadesi)), SozlukTur):
            kol_tur = self._tur(d.dizi_ifadesi)
            kol_ic = belkisiz(kol_tur)
            kol_kodu = self._ifade_uret(d.dizi_ifadesi)
            if isinstance(kol_tur, BelkiTur):
                kol_kodu = self._belki_ac(kol_kodu, kol_tur, "'boş' üzerinde döngü kurulamaz.", "'her' döngüsü yalnızca liste, sözlük, küme veya metinler üzerinde çalışır.", d.satir, d.sutun)
            var_s, var_idx, var_ver = self._yeni_gecici("soz"), self._yeni_gecici("idx"), self._yeni_gecici("ver")
            soz_tuzak = f'p_egitim_tuzak("Çalışma Zamanı Hatası", "Döngü sırasında sözlük boyutu değiştirilemez.", {d.satir}, {d.sutun}, NULL)'
            satirlar = [
                f"{b}{kol_ic.c_tur()} {var_s} = {kol_kodu};",
                f"{b}uint64_t {var_ver} = {var_s} ? {var_s}->surum : 0;",
                f"{b}for (int64_t {var_idx} = 0; {var_s} != NULL && ({var_s}->surum != {var_ver} ? ({soz_tuzak}, false) : {var_idx} < {var_s}->girdi_sayisi); {var_idx}++) {{",
                f"{b}    if (!{var_s}->girdiler[{var_idx}].dolu) continue;",
            ]
            ak = self._donustur(f"{var_s}->girdiler[{var_idx}].anahtar", kol_ic.anahtar_turu, self._degisken_turu(d.degisken_adi))
            satirlar.append(f"{b}    {self._yazma_kodu(d.degisken_adi, ak, d)} (void){self._c_ad(d.degisken_adi)};")
            if d.degisken_adi2:
                dk = self._donustur(f"{var_s}->girdiler[{var_idx}].deger", kol_ic.deger_turu, self._degisken_turu(d.degisken_adi2))
                satirlar.append(f"{b}    {self._yazma_kodu(d.degisken_adi2, dk, d)} (void){self._c_ad(d.degisken_adi2)};")
            self._govde_uret(d.govde, satirlar)
            satirlar.append(f"{b}}}")
            return "\n".join(satirlar)

        if isinstance(d, HerDugumu) and isinstance(belkisiz(self._tur(d.dizi_ifadesi)), MetinTur):
            # Metin üzerinde harf harf yineleme (0 tabanlı indeks)
            kol_tur = self._tur(d.dizi_ifadesi)
            kol_kodu = self._ifade_uret(d.dizi_ifadesi)
            if isinstance(kol_tur, BelkiTur):
                kol_kodu = self._belki_ac(kol_kodu, kol_tur, "'boş' üzerinde döngü kurulamaz.", "'her' döngüsü yalnızca liste, sözlük, küme veya metinler üzerinde çalışır.", d.satir, d.sutun)
            var_m, var_n, var_idx = self._yeni_gecici("mtn"), self._yeni_gecici("n"), self._yeni_gecici("idx")
            satirlar = [
                f"{b}const char *{var_m} = {kol_kodu};",
                f"{b}int64_t {var_n} = p_egitim_metin_uzunluk({var_m});",
                f"{b}for (int64_t {var_idx} = 0; {var_idx} < {var_n}; {var_idx}++) {{",
            ]
            karakter = f"p_egitim_metin_indeks({var_m}, {var_idx}, {d.satir}, {d.sutun})"
            if d.degisken_adi2:
                satirlar.append(f"{b}    {self._yazma_kodu(d.degisken_adi, self._donustur(var_idx, TamTur(), self._degisken_turu(d.degisken_adi)), d)}")
                satirlar.append(f"{b}    {self._yazma_kodu(d.degisken_adi2, self._donustur(karakter, MetinTur(), self._degisken_turu(d.degisken_adi2)), d)}")
            else:
                satirlar.append(f"{b}    {self._yazma_kodu(d.degisken_adi, self._donustur(karakter, MetinTur(), self._degisken_turu(d.degisken_adi)), d)}")
            self._govde_uret(d.govde, satirlar)
            satirlar.append(f"{b}}}")
            return "\n".join(satirlar)

        if isinstance(d, HerDugumu):
            kol_tur = self._tur(d.dizi_ifadesi)
            kol_ic = belkisiz(kol_tur)
            if isinstance(kol_ic, BosTur):
                atla = [f"(void)({self._ifade_uret(d.dizi_ifadesi)});", f"(void){self._c_ad(d.degisken_adi)};"]
                if d.degisken_adi2:
                    atla.append(f"(void){self._c_ad(d.degisken_adi2)};")
                return f"{b}{{ {' '.join(atla)} }}"
            kol_kodu = self._ifade_uret(d.dizi_ifadesi)
            if isinstance(kol_tur, BelkiTur):
                kol_kodu = self._belki_ac(kol_kodu, kol_tur, "'boş' üzerinde döngü kurulamaz.", "'her' döngüsü yalnızca liste, sözlük, küme veya metinler üzerinde çalışır.", d.satir, d.sutun)
            if isinstance(kol_ic, KumeTur):
                kol_kodu = f"p_{kol_ic.etiket()}_listeye({kol_kodu})"
                kol_ic = ListeTur(kol_ic.hucre)
            var_lst, var_idx = self._yeni_gecici("lst"), self._yeni_gecici("idx")
            # Canlı yineleme (yorumlayıcıdaki iter(liste) gibi): döngüde eklenen/çıkarılan öğeler görünür.
            satirlar = [
                f"{b}{kol_ic.c_tur()} {var_lst} = {kol_kodu};",
                f"{b}for (int64_t {var_idx} = 0; {var_lst} != NULL && {var_idx} < {var_lst}->uzunluk; {var_idx}++) {{",
            ]
            if d.degisken_adi2:
                satirlar.append(f"{b}    {self._yazma_kodu(d.degisken_adi, self._donustur(var_idx, TamTur(), self._degisken_turu(d.degisken_adi)), d)}")
                eleman = self._donustur(f"{var_lst}->elemanlar[{var_idx}]", kol_ic.eleman_turu, self._degisken_turu(d.degisken_adi2))
                satirlar.append(f"{b}    {self._yazma_kodu(d.degisken_adi2, eleman, d)}")
            else:
                eleman = self._donustur(f"{var_lst}->elemanlar[{var_idx}]", kol_ic.eleman_turu, self._degisken_turu(d.degisken_adi))
                satirlar.append(f"{b}    {self._yazma_kodu(d.degisken_adi, eleman, d)}")
            self._govde_uret(d.govde, satirlar)
            satirlar.append(f"{b}}}")
            return "\n".join(satirlar)

        if isinstance(d, SecimDugumu):
            hedef_tur = self._tur(d.hedef)
            var_sec = self._yeni_gecici("sec")
            satirlar = [f"{b}{hedef_tur.c_tur()} {var_sec} = {self._ifade_uret(d.hedef)};"]
            ilk = True
            for val_dugum, govde_stmts in d.durumlar:
                vt = self._tur(val_dugum)
                vk = self._ifade_uret(val_dugum)
                kosul_c = self._ikili_kod("==", var_sec, hedef_tur, vk, vt, d.satir, d.sutun)
                satirlar.append(f"{b}{'' if ilk else '} else '}if ({kosul_c}) {{")
                ilk = False
                self._govde_uret(govde_stmts, satirlar)
            if d.varsayilan:
                satirlar.append(f"{b}{{" if ilk else f"{b}}} else {{")
                self._govde_uret(d.varsayilan, satirlar)
            if not ilk or d.varsayilan:
                satirlar.append(f"{b}}}")
            return "\n".join(satirlar)

        if isinstance(d, DondurDugumu):
            ornek = self.aktif_islev
            # dene içinden dönüş: önce değer (hatası hâlâ yakalanır), sonra işlevde açık bütün dene çerçeveleri kapanır
            kyn_cik = "p_kaynak_geri_yukle(_p_eski_kyn); " if self.cok_dosyali else ""
            cik = (f"p_dene_ust = {self.dene_yigini[0][0]}.onceki; " if self.dene_yigini else "") + kyn_cik
            if ornek.kurucu_mu:
                if d.deger is not None:
                    return f"{b}{{ (void)({self._ifade_uret(d.deger)}); {cik}return ((uint8_t)0); }}"
                return f"{b}{{ {cik}return ((uint8_t)0); }}"
            if d.deger is not None:
                if cik:
                    vr = self._yeni_gecici("dr")
                    return (f"{b}{{ {ornek.donus_turu.c_tur()} {vr} = {self._ifade_uret(d.deger, ornek.donus_turu)}; "
                            f"{cik}return {vr}; }}")
                return f"{b}return {self._ifade_uret(d.deger, ornek.donus_turu)};"
            return f"{b}{{ {cik}return {self._ilk_deger(ornek.donus_turu)}; }}"

        if isinstance(d, (KirDugumu, DevamDugumu)):
            # dene içinden kır/devam: yalnız bu döngünün içinde açılan dene çerçeveleri kapanır
            anahtar = "break" if isinstance(d, KirDugumu) else "continue"
            ic = [vc for vc, taban in self.dene_yigini if taban >= self.dongu_derinligi]
            if ic:
                return f"{b}{{ p_dene_ust = {ic[0]}.onceki; {anahtar}; }}"
            return f"{b}{anahtar};"

        if isinstance(d, IfadeDeyimiDugumu):
            if isinstance(d.ifade, IslevCagrisiDugumu) and getattr(d.ifade, "cagri_turu", None) == "yerlesik_yazdir":
                return self._yazdir_uret(d.ifade)
            if isinstance(d.ifade, EngelliCagriDugumu):
                kosul_kod = self._kosul_kodu(d.ifade.kosul)
                ic_cagri = d.ifade.cagri
                if isinstance(ic_cagri, IslevCagrisiDugumu) and getattr(ic_cagri, "cagri_turu", None) == "yerlesik_yazdir":
                    self.girinti += 1
                    govde_kod = self._yazdir_uret(ic_cagri)
                    self.girinti -= 1
                else:
                    govde_kod = f"{b}    (void)({self._ifade_uret(ic_cagri)});"
                return f"{b}if (!({kosul_kod})) {{\n{govde_kod}\n{b}}}"
            return f"{b}(void)({self._ifade_uret(d.ifade)});"

        raise TurCikarimHatasi(f"bu deyim için C üretilemedi ({type(d).__name__})", satir=getattr(d, "satir", None))

    def _nitelik_atama_uret(self, d):
        b = self._bosluk()
        hedef_tur = self._tur(d.hedef.hedef)
        hedef_ic = belkisiz(hedef_tur)
        if isinstance(hedef_ic, BosTur):
            return f"{b}{{ (void)({self._ifade_uret(d.hedef.hedef)}); (void)({self._ifade_uret(d.deger)}); }}"
        kb = self.tc.kalip_bilgileri[hedef_ic.ad]
        alan = d.hedef.nitelik
        c_alan = c_ad_parcasi(alan)
        alan_tur = kb.alan_turleri[alan]
        ops = alan in kb.kurucu_alan_adlari
        k_tag = hedef_ic.etiket()
        h_kod = self._ifade_uret(d.hedef.hedef)
        if d.islec == "=":
            v_kod = self._ifade_uret(d.deger, alan_tur)
            if isinstance(hedef_tur, BelkiTur):
                vb, vv = self._yeni_gecici("kb"), self._yeni_gecici("v")
                var_sat = f" {vb}.deger->var_{c_alan} = true;" if ops else ""
                return "\n".join([
                    f"{b}{{",
                    f"{b}    {hedef_tur.c_tur()} {vb} = {h_kod};",
                    f"{b}    {alan_tur.c_tur()} {vv} = {v_kod};",
                    f'{b}    if (!{vb}.var_mi) p_egitim_tuzak("Çalışma Zamanı Hatası", "\'boş\' nesnesine nitelik ataması yapılamaz.", {d.satir}, {d.sutun}, NULL);',
                    f"{b}    {vb}.deger->a_{c_alan} = {vv};{var_sat}",
                    f"{b}}}",
                ])
            vo, vv = self._yeni_gecici("ko"), self._yeni_gecici("v")
            var_sat = f" {vo}->var_{c_alan} = true;" if ops else ""
            return "\n".join([
                f"{b}{{",
                f"{b}    {hedef_ic.c_tur()} {vo} = {h_kod};",
                f"{b}    {alan_tur.c_tur()} {vv} = {v_kod};",
                f"{b}    {vo}->a_{c_alan} = {vv};{var_sat}",
                f"{b}}}",
            ])
        vo, ve, vv = self._yeni_gecici("ko"), self._yeni_gecici("e"), self._yeni_gecici("v")
        sag_tur = self._tur(d.deger)
        sonuc_tur = getattr(d, "bilesik_tur", alan_tur)
        islem = self._ikili_kod(d.islec[:-1], ve, alan_tur, vv, sag_tur, d.satir, d.sutun, sonuc_tur)
        if isinstance(hedef_tur, BelkiTur):
            h_kod = self._belki_ac(h_kod, hedef_tur, "'boş' nesnesinde nitelik erişimi yapılamaz.", None, d.satir, d.sutun)
        satirlar = [
            f"{b}{{",
            f"{b}    {hedef_ic.c_tur()} {vo} = {h_kod};",
        ]
        if ops:
            a_kac = c_egitim_metin_kacir(alan)
            satirlar.append(f'{b}    if (!{vo}->var_{c_alan}) p_{k_tag}_eksik_alan({vo}, "{a_kac}", {d.satir}, {d.sutun});')
        satirlar += [
            f"{b}    {alan_tur.c_tur()} {ve} = {vo}->a_{c_alan};",
            f"{b}    {sag_tur.c_tur()} {vv} = {self._ifade_uret(d.deger)};",
            f"{b}    {vo}->a_{c_alan} = {self._donustur(islem, sonuc_tur, alan_tur)};",
            f"{b}}}",
        ]
        return "\n".join(satirlar)

    def _indeks_atama_uret(self, d):
        b = self._bosluk()
        liste_tur = self._tur(d.hedef.hedef)
        liste_ic = belkisiz(liste_tur)
        if isinstance(liste_ic, SozlukTur):
            soz_tag = liste_ic.etiket()
            a_tur, d_tur = liste_ic.anahtar_turu, liste_ic.deger_turu
            s_kod = self._ifade_uret(d.hedef.hedef)
            k_kod = self._ifade_uret(d.hedef.indeks, a_tur)
            if d.islec == "=":
                v_kod = self._ifade_uret(d.deger, d_tur)
                if isinstance(liste_tur, BelkiTur):
                    vs_b, vk, vv = self._yeni_gecici("sb"), self._yeni_gecici("k"), self._yeni_gecici("v")
                    return "\n".join([
                        f"{b}{{",
                        f"{b}    {liste_tur.c_tur()} {vs_b} = {s_kod};",
                        f"{b}    {a_tur.c_tur()} {vk} = {k_kod};",
                        f"{b}    {d_tur.c_tur()} {vv} = {v_kod};",
                        f'{b}    if (!{vs_b}.var_mi) p_egitim_tuzak("Çalışma Zamanı Hatası", "Yalnızca liste veya sözlük elemanlarına atama yapılabilir (boş verilemez).", {d.satir}, {d.sutun}, NULL);',
                        f"{b}    p_{soz_tag}_yaz({vs_b}.deger, {vk}, {vv});",
                        f"{b}}}",
                    ])
                on, (s_kod, k_kod, v_kod) = self._sirala([(d.hedef.hedef, s_kod, liste_ic), (d.hedef.indeks, k_kod, a_tur), (d.deger, v_kod, d_tur)])
                cagri = f"p_{soz_tag}_yaz({s_kod}, {k_kod}, {v_kod});"
                return f"{b}{{ {on} {cagri} }}" if on else f"{b}{cagri}"
            vs_soz, vk, vgi, ve, vv = (self._yeni_gecici(x) for x in ("sz", "k", "gi", "e", "v"))
            sag_tur = self._tur(d.deger)
            sonuc_tur = getattr(d, "bilesik_tur", d_tur)
            islem = self._ikili_kod(d.islec[:-1], ve, d_tur, vv, sag_tur, d.satir, d.sutun, sonuc_tur)
            a_str = self._anahtar_metin_kodu(vk, a_tur)
            isl_kac = c_egitim_metin_kacir(d.islec)
            satirlar = [f"{b}{{"]
            if isinstance(liste_tur, BelkiTur):
                vs_b = self._yeni_gecici("sb")
                satirlar += [
                    f"{b}    {liste_tur.c_tur()} {vs_b} = {s_kod};",
                    f"{b}    {a_tur.c_tur()} {vk} = {k_kod};",
                    f"{b}    if (!{vs_b}.var_mi) {{ {self._belki_sozluk_bos_sira_tuzak(vk, a_tur, d.satir, d.sutun)} }}",
                    f"{b}    {liste_ic.c_tur()} {vs_soz} = {vs_b}.deger;",
                ]
            else:
                satirlar += [
                    f"{b}    {liste_ic.c_tur()} {vs_soz} = {s_kod};",
                    f"{b}    {a_tur.c_tur()} {vk} = {k_kod};",
                ]
            satirlar += [
                f"{b}    int64_t {vgi} = p_{soz_tag}_bul_slot({vs_soz}, {vk});",
                f'{b}    if ({vgi} < 0) {{ p_metin_yapici _msg = {{0}}; p_my_ekle(&_msg, "\'"); p_my_ekle(&_msg, {a_str}); p_my_ekle(&_msg, "\' anahtarı sözlükte bulunmadığından \'{isl_kac}\' işlemi yapılamaz."); p_egitim_tuzak("Çalışma Zamanı Hatası", _msg.veri, {d.satir}, {d.sutun}, NULL); }}',
                f"{b}    {d_tur.c_tur()} {ve} = {vs_soz}->girdiler[{vgi}].deger;",
                f"{b}    {sag_tur.c_tur()} {vv} = {self._ifade_uret(d.deger)};",
                f"{b}    p_{soz_tag}_yaz({vs_soz}, {vk}, {self._donustur(islem, sonuc_tur, d_tur)});",
                f"{b}}}",
            ]
            return "\n".join(satirlar)
        if isinstance(liste_ic, BosTur):
            hk = self._ifade_uret(d.hedef.hedef)
            ik = self._tam_kodu(d.hedef.indeks, "İndeks bir tamsayı olmalıdır.", d, bos_mesaj="İndeks bir tamsayı olmalıdır, boş verildi.")
            vk = self._ifade_uret(d.deger)
            return f"{b}{{ (void)({hk}); (void)({ik}); (void)({vk}); }}"
        elem = liste_ic.eleman_turu if isinstance(liste_ic, ListeTur) else TamTur()
        tag = elem.etiket()
        l_kod = self._ifade_uret(d.hedef.hedef)
        if isinstance(liste_tur, BelkiTur):
            l_kod = self._belki_ac(l_kod, liste_tur, "Yalnızca liste veya sözlük elemanlarına atama yapılabilir (boş verilemez).", None, d.satir, d.sutun)
        if d.islec == "=":
            idx = self._tam_kodu(d.hedef.indeks, "İndeks bir tamsayı olmalıdır.", d, bos_mesaj="İndeks bir tamsayı olmalıdır, boş verildi.")
            v_kod = self._ifade_uret(d.deger, elem)
            on, (l_kod, idx, v_kod) = self._sirala([(d.hedef.hedef, l_kod, liste_ic), (d.hedef.indeks, idx, TamTur()), (d.deger, v_kod, elem)])
            cagri = f"p_liste_{tag}_indeks_yaz({l_kod}, {idx}, {v_kod}, {d.satir}, {d.sutun});"
            return f"{b}{{ {on} {cagri} }}" if on else f"{b}{cagri}"
        # l[i] op= v: liste ve sıra bir kez; eski değer sağ taraftan önce okunur (D4)
        idx = self._tam_kodu(d.hedef.indeks, "İndeks bir tamsayı olmalıdır, sayı verildi.", d, bos_mesaj="İndeks bir tamsayı olmalıdır, boş verildi.")
        vl, vi, ve, vs = (self._yeni_gecici(x) for x in ("l", "i", "e", "s"))
        sag_tur = self._tur(d.deger)
        sonuc_tur = getattr(d, "bilesik_tur", elem)
        islem = self._ikili_kod(d.islec[:-1], ve, elem, vs, sag_tur, d.satir, d.sutun, sonuc_tur)
        return "\n".join([
            f"{b}{{",
            f"{b}    {liste_ic.c_tur()} {vl} = {l_kod};",
            f"{b}    int64_t {vi} = {idx};",
            f"{b}    {elem.c_tur()} {ve} = p_liste_{tag}_indeks_oku({vl}, {vi}, {d.satir}, {d.sutun});",
            f"{b}    {sag_tur.c_tur()} {vs} = {self._ifade_uret(d.deger)};",
            f"{b}    p_liste_{tag}_indeks_yaz({vl}, {vi}, {self._donustur(islem, sonuc_tur, elem)}, {d.satir}, {d.sutun});",
            f"{b}}}",
        ])

    def _yazdir_uret(self, dugum):
        # Yorumlayıcıdaki gibi önce bütün argümanlar soldan sağa değerlendirilir, sonra yazılır: argümandaki
        # bir işlevin çıktısı satırı bölmez, listeyi değiştiren bir çağrı aynı satırdaki listeyi doğru gösterir.
        b = self._bosluk()
        raw_args = self._cagri_argumanlari(dugum)
        if not raw_args:
            return f"{b}p_egitim_yazdir_satir_sonu();"
        satirlar = [f"{b}{{"]
        gecici = []
        for arg in raw_args:
            t = self._tur(arg)
            v = self._yeni_gecici("y")
            satirlar.append(f"{b}    {t.c_tur()} {v} = {self._ifade_uret(arg)};")
            gecici.append((v, t))
        for i, (v, t) in enumerate(gecici):
            if i:
                satirlar.append(f"{b}    p_egitim_yazdir_bosluk();")
            satirlar.append(f"{b}    p_egitim_yazdir_{t.etiket()}({v});")
        satirlar.append(f"{b}    p_egitim_yazdir_satir_sonu();")
        satirlar.append(f"{b}}}")
        return "\n".join(satirlar)

    # ------------------------------------------------------------------
    # İfadeler
    # ------------------------------------------------------------------

    def _ifade_uret(self, e, beklenen_tur=None):
        if e is None:
            return "0"
        return self._donustur(self._ifade_uret_ham(e), self._tur(e), beklenen_tur)

    def _belki_ikili_kod(self, islec, sk, st, gk, gt, satir, sutun, sonuc_tur):
        """En az biri BelkiTur olan iki işlenende boşluk denetimi (yorumlayıcı mesajıyla) + iç işlem."""
        va, vb = self._yeni_gecici("ba"), self._yeni_gecici("bb")
        st_ic, gt_ic = belkisiz(st), belkisiz(gt)
        s_belki, g_belki = isinstance(st, BelkiTur), isinstance(gt, BelkiTur)
        # Kesir değerin tür adı çalışma anında belli olur (tam sayı tutuyorsa 'sayı'): iletide yer tutucu, sonra seçim
        s_k = (f"{va}.deger.q" if s_belki else f"{va}.q") if isinstance(st_ic, KesirTur) else None
        g_k = (f"{vb}.deger.q" if g_belki else f"{vb}.q") if isinstance(gt_ic, KesirTur) else None
        s_ad = "\x01S\x01" if s_k else self._tur_tr_adi(st_ic)
        g_ad = "\x01G\x01" if g_k else self._tur_tr_adi(gt_ic)
        parcalar = [f"{st.c_tur()} {va} = ({sk});", f"{gt.c_tur()} {vb} = ({gk});"]
        if islec in ("<", "<=", ">", ">="):
            if s_belki and g_belki:
                parcalar.append(
                    f'if (!{va}.var_mi && !{vb}.var_mi) p_egitim_tuzak("Çalışma Zamanı Hatası", '
                    f'"\'boş\' türündeki değerler büyüklük/küçüklük olarak karşılaştırılamaz.", {satir}, {sutun}, NULL);'
                )
            if s_belki:
                parcalar.append(
                    f'if (!{va}.var_mi) p_egitim_tuzak("Çalışma Zamanı Hatası", '
                    f'"Farklı türler karşılaştırılamaz: \'boş\' ve \'{g_ad}\'.", {satir}, {sutun}, NULL);'
                )
            if g_belki:
                parcalar.append(
                    f'if (!{vb}.var_mi) p_egitim_tuzak("Çalışma Zamanı Hatası", '
                    f'"Farklı türler karşılaştırılamaz: \'{s_ad}\' ve \'boş\'.", {satir}, {sutun}, NULL);'
                )
        elif islec == "+":
            ipucu_top = '"Metin ve sayıları birleştirmek için \'metin()\' işlevini kullanabilirsin."'
            ipucu_mtn = '"Metne çevirmek için metin(...) kullan ya da değeri metnin içine yaz: \\"Yaş: {yaş}\\""'
            if s_belki and g_belki:
                parcalar.append(
                    f'if (!{va}.var_mi && !{vb}.var_mi) p_egitim_tuzak("Çalışma Zamanı Hatası", '
                    f'"\'boş\' ile \'boş\' toplanamaz.", {satir}, {sutun}, {ipucu_top});'
                )
            if s_belki:
                if isinstance(gt_ic, MetinTur):
                    parcalar.append(f'if (!{va}.var_mi) p_egitim_tuzak("Çalışma Zamanı Hatası", "Metin ile boş doğrudan toplanamaz.", {satir}, {sutun}, {ipucu_mtn});')
                else:
                    parcalar.append(f'if (!{va}.var_mi) p_egitim_tuzak("Çalışma Zamanı Hatası", "\'boş\' ile \'{g_ad}\' toplanamaz.", {satir}, {sutun}, {ipucu_top});')
            if g_belki:
                if isinstance(st_ic, MetinTur):
                    parcalar.append(f'if (!{vb}.var_mi) p_egitim_tuzak("Çalışma Zamanı Hatası", "Metin ile boş doğrudan toplanamaz.", {satir}, {sutun}, {ipucu_mtn});')
                else:
                    parcalar.append(f'if (!{vb}.var_mi) p_egitim_tuzak("Çalışma Zamanı Hatası", "\'{s_ad}\' ile \'boş\' toplanamaz.", {satir}, {sutun}, {ipucu_top});')
        elif islec == "*":
            if s_belki and g_belki:
                parcalar.append(f'if (!{va}.var_mi && !{vb}.var_mi) p_egitim_tuzak("Çalışma Zamanı Hatası", "\'boş\' ile \'boş\' çarpılamaz.", {satir}, {sutun}, NULL);')
            if s_belki:
                parcalar.append(f'if (!{va}.var_mi) p_egitim_tuzak("Çalışma Zamanı Hatası", "\'boş\' ile \'{g_ad}\' çarpılamaz.", {satir}, {sutun}, NULL);')
            if g_belki:
                parcalar.append(f'if (!{vb}.var_mi) p_egitim_tuzak("Çalışma Zamanı Hatası", "\'{s_ad}\' ile \'boş\' çarpılamaz.", {satir}, {sutun}, NULL);')
        else:
            # -, /, //, %, ^
            if s_belki and g_belki:
                parcalar.append(
                    f'if (!{va}.var_mi && !{vb}.var_mi) p_egitim_tuzak("Çalışma Zamanı Hatası", '
                    f'"\'{islec}\' işlemi yalnızca sayılar arasında yapılabilir (\'boş\' ve \'boş\' verildi).", {satir}, {sutun}, NULL);'
                )
            if s_belki:
                parcalar.append(
                    f'if (!{va}.var_mi) p_egitim_tuzak("Çalışma Zamanı Hatası", '
                    f'"\'{islec}\' işlemi yalnızca sayılar arasında yapılabilir (\'boş\' ve \'{g_ad}\' verildi).", {satir}, {sutun}, NULL);'
                )
            if g_belki:
                parcalar.append(
                    f'if (!{vb}.var_mi) p_egitim_tuzak("Çalışma Zamanı Hatası", '
                    f'"\'{islec}\' işlemi yalnızca sayılar arasında yapılabilir (\'{s_ad}\' ve \'boş\' verildi).", {satir}, {sutun}, NULL);'
                )
        for yer, kosul in (("\x01S\x01", s_k), ("\x01G\x01", g_k)):
            if kosul is not None:
                desen = re.compile(r'"(?:[^"\\]|\\.)*' + yer + r'(?:[^"\\]|\\.)*"')
                parcalar = [desen.sub(lambda m, y=yer, k=kosul: f'({k} ? {m.group(0).replace(y, "kesir")} : {m.group(0).replace(y, "sayı")})', p)
                            for p in parcalar]
        sk_ic = f"{va}.deger" if s_belki else va
        gk_ic = f"{vb}.deger" if g_belki else vb
        ic_kod = self._ikili_kod(islec, sk_ic, st_ic, gk_ic, gt_ic, satir, sutun, sonuc_tur)
        return f"({{ {' '.join(parcalar)} {ic_kod}; }})"

    def _ikili_kod(self, islec, sk, st, gk, gt, satir, sutun, sonuc_tur=None):
        """İşlenen kodları hazır (yan etkisiz ya da geçici) ikili işlem; her işlenen kodu bir kez geçer."""
        if isinstance(st, DegerTur) or isinstance(gt, DegerTur):
            return self._deger_ikili_kod(islec, sk, st, gk, gt, satir, sutun, sonuc_tur)
        if islec in ("==", "!="):
            if self.tc._kesin_ayrik_mi(st, gt):
                # Türleri kesin ayrık ('1 == "a"'): yorumlayıcıdaki gibi hata değil, her zaman yanlış; işlenenler hesaplanır
                return f"({{ (void)({sk}); (void)({gk}); {'false' if islec == '==' else 'true'}; }})"
            if (isinstance(st, BosTur) and not isinstance(gt, (BosTur, TamTur, GercekTur, KesirTur))) or (
                isinstance(gt, BosTur) and not isinstance(st, (BosTur, TamTur, GercekTur, KesirTur))
            ):
                sonuc = "true" if islec == "!=" else "false"
                return f"({{ (void)({sk}); (void)({gk}); {sonuc}; }})"
            if isinstance(st, BosDegerTur) and isinstance(gt, BosDegerTur):
                return f"({{ (void)({sk}); (void)({gk}); {'true' if islec == '==' else 'false'}; }})"
            if isinstance(st, BosDegerTur) and isinstance(gt, BelkiTur):
                return f"({{ (void)({sk}); {'!' if islec == '==' else ''}({gk}).var_mi; }})"
            if isinstance(st, BelkiTur) and isinstance(gt, BosDegerTur):
                va = self._yeni_gecici("eq")
                return f"({{ {st.c_tur()} {va} = ({sk}); (void)({gk}); {'!' if islec == '==' else ''}{va}.var_mi; }})"
            if isinstance(st, BosDegerTur) or isinstance(gt, BosDegerTur):
                return f"({{ (void)({sk}); (void)({gk}); {'false' if islec == '==' else 'true'}; }})"
            if isinstance(st, BelkiTur) and isinstance(gt, BelkiTur):
                va, vb = self._yeni_gecici("ea"), self._yeni_gecici("eb")
                ic = self._ikili_kod("==", f"{va}.deger", st.ic_tur, f"{vb}.deger", gt.ic_tur, satir, sutun)
                esit = f"({{ {st.c_tur()} {va} = ({sk}); {gt.c_tur()} {vb} = ({gk}); (!{va}.var_mi && !{vb}.var_mi) ? true : (({va}.var_mi && {vb}.var_mi) ? ({ic}) : false); }})"
                return esit if islec == "==" else f"(!({esit}))"
            if isinstance(st, BelkiTur):
                va, vb = self._yeni_gecici("ea"), self._yeni_gecici("eb")
                ic = self._ikili_kod("==", f"{va}.deger", st.ic_tur, vb, gt, satir, sutun)
                esit = f"({{ {st.c_tur()} {va} = ({sk}); {gt.c_tur()} {vb} = ({gk}); {va}.var_mi && ({ic}); }})"
                return esit if islec == "==" else f"(!({esit}))"
            if isinstance(gt, BelkiTur):
                va, vb = self._yeni_gecici("ea"), self._yeni_gecici("eb")
                ic = self._ikili_kod("==", va, st, f"{vb}.deger", gt.ic_tur, satir, sutun)
                esit = f"({{ {st.c_tur()} {va} = ({sk}); {gt.c_tur()} {vb} = ({gk}); {vb}.var_mi && ({ic}); }})"
                return esit if islec == "==" else f"(!({esit}))"

        if isinstance(st, BelkiTur) or isinstance(gt, BelkiTur):
            return self._belki_ikili_kod(islec, sk, st, gk, gt, satir, sutun, sonuc_tur)

        if isinstance(st, KesirTur) or isinstance(gt, KesirTur):
            return self._kesir_ikili_kod(islec, sk, st, gk, gt, satir, sutun)

        if islec in ("==", "!=", "<", "<=", ">", ">="):
            if (isinstance(st, BosTur) and not isinstance(gt, (BosTur, TamTur, GercekTur, KesirTur))) or (
                isinstance(gt, BosTur) and not isinstance(st, (BosTur, TamTur, GercekTur, KesirTur))
            ):
                sonuc = "true" if islec == "!=" else "false"
                return f"({{ (void)({sk}); (void)({gk}); {sonuc}; }})"
            if isinstance(st, ListeTur) and isinstance(gt, ListeTur):
                fn = self._liste_esitlik_fonk_iste(st, gt, satir, sutun)
                return f"{fn}({sk}, {gk})" if islec == "==" else f"(!{fn}({sk}, {gk}))"
            if isinstance(st, KayitSozlukTur) and isinstance(gt, KayitSozlukTur):
                if st.ad == gt.ad:
                    fn = f"p_{st.etiket()}_esit"
                    return f"{fn}({sk}, {gk})" if islec == "==" else f"(!{fn}({sk}, {gk}))"
                return f"({{ (void)({sk}); (void)({gk}); {'false' if islec == '==' else 'true'}; }})"
            if isinstance(st, SozlukTur) and isinstance(gt, SozlukTur):
                fn = self._sozluk_esitlik_fonk_iste(st, gt, satir, sutun)
                return f"{fn}({sk}, {gk})" if islec == "==" else f"(!{fn}({sk}, {gk}))"
            if isinstance(st, KumeTur) and isinstance(gt, KumeTur):
                if st.etiket() != gt.etiket():  # tür çıkarımı iki kümenin öğe hücrelerini birleştirir
                    raise TurCikarimHatasi(f"farklı öğe türlü kümeler karşılaştırılamaz: {st} ve {gt}", satir=satir)
                fn = f"p_{st.etiket()}_esit"
                return f"{fn}({sk}, {gk})" if islec == "==" else f"(!{fn}({sk}, {gk}))"
            if isinstance(st, IslevTur) and isinstance(gt, IslevTur):
                va, vb = self._yeni_gecici("fa"), self._yeni_gecici("fb")
                esit = f"({{ {st.c_tur()} {va} = ({sk}); {gt.c_tur()} {vb} = ({gk}); ({va} && {vb}) ? ({va}->kimlik == {vb}->kimlik) : ((const void*){va} == (const void*){vb}); }})"
                return esit if islec == "==" else f"(!({esit}))"
            if isinstance(st, KalipTur) and isinstance(gt, KalipTur):
                if st.ad == gt.ad:
                    fn = self._kalip_esit_fonk_iste(st, satir, sutun)
                    return f"{fn}({sk}, {gk})" if islec == "==" else f"(!{fn}({sk}, {gk}))"
                return f"({{ (void)({sk}); (void)({gk}); {'false' if islec == '==' else 'true'}; }})"
            if isinstance(st, MetinTur) and isinstance(gt, MetinTur):
                if islec in ("==", "!="):
                    return f"(strcmp({sk}, {gk}) {islec} 0)"
                return f"(p_egitim_metin_karsilastir({sk}, {gk}, {satir}, {sutun}) {islec} 0)"
            if isinstance(st, GercekTur) or isinstance(gt, GercekTur):
                g = GercekTur()
                a, b = self._donustur(sk, st, g), self._donustur(gk, gt, g)
                if islec == "==":
                    return f"p_g_esit({a}, {b})"
                if islec == "!=":
                    return f"(!p_g_esit({a}, {b}))"
                return f"(p_g_karsilastir({a}, {b}) {islec} 0)"
            return f"({sk} {islec} {gk})"

        iki_tam = isinstance(st, (TamTur, BosTur)) and isinstance(gt, (TamTur, BosTur))
        g = GercekTur()
        if islec == "+":
            if isinstance(st, ListeTur) and isinstance(gt, ListeTur):
                return self._liste_birlestir_kodu(sk, st, gk, gt, sonuc_tur or st)
            if isinstance(st, MetinTur) and isinstance(gt, MetinTur):
                return f"p_egitim_metin_birlestir({sk}, {gk})"
            if iki_tam:
                return f"p_egitim_topla_tam({sk}, {gk}, {satir}, {sutun})"
            return f"p_g_topla({self._donustur(sk, st, g)}, {self._donustur(gk, gt, g)}, {satir}, {sutun})"
        if islec == "-":
            if iki_tam:
                return f"p_egitim_cikar_tam({sk}, {gk}, {satir}, {sutun})"
            return f"p_g_cikar({self._donustur(sk, st, g)}, {self._donustur(gk, gt, g)}, {satir}, {sutun})"
        if islec == "*":
            if isinstance(st, MetinTur):
                return f"p_egitim_metin_tekrarla({sk}, {gk}, {satir}, {sutun})"
            if isinstance(gt, MetinTur):
                return f"p_egitim_metin_tekrarla({gk}, {sk}, {satir}, {sutun})"
            if iki_tam:
                return f"p_egitim_carp_tam({sk}, {gk}, {satir}, {sutun})"
            return f"p_g_carp({self._donustur(sk, st, g)}, {self._donustur(gk, gt, g)}, {satir}, {sutun})"
        if islec == "/":
            return f"p_g_bol({self._donustur(sk, st, g)}, {self._donustur(gk, gt, g)}, {satir}, {sutun})"
        if islec == "//":
            if iki_tam:
                return f"p_egitim_tam_bol_tam({sk}, {gk}, {satir}, {sutun})"
            return f"p_g_tam_bol({self._donustur(sk, st, g)}, {self._donustur(gk, gt, g)}, {satir}, {sutun})"
        if islec == "%":
            if iki_tam:
                return f"p_egitim_mod_tam({sk}, {gk}, {satir}, {sutun})"
            return f"p_g_mod({self._donustur(sk, st, g)}, {self._donustur(gk, gt, g)}, {satir}, {sutun})"
        if islec == "**":
            if iki_tam and not isinstance(sonuc_tur, GercekTur):
                return f"p_egitim_us_tam({sk}, {gk}, {satir}, {sutun})"
            return f"p_g_us({self._donustur(sk, st, g)}, {self._donustur(gk, gt, g)}, {satir}, {sutun})"
        raise TurCikarimHatasi(f"'{islec}' işleci için C üretilemedi", satir=satir)

    def _deger_ikili_kod(self, islec, sk, st, gk, gt, satir, sutun, sonuc_tur):
        """CSV değeri içeren işlem: iki işlenen p_deger'e çevrilir, calisma.islem çalışma anında izlenir."""
        d = DegerTur()
        a, b = self._donustur(sk, st, d), self._donustur(gk, gt, d)
        if islec == "==":
            return f"p_deger_esit({a}, {b})"
        if islec == "!=":
            return f"(!p_deger_esit({a}, {b}))"
        kars = {"<": 7, "<=": 8, ">": 9, ">=": 10}.get(islec)
        if kars is not None:
            return f"p_deger_kars({a}, {kars}, {b}, {satir}, {sutun})"
        op = {"+": 0, "-": 1, "*": 2, "/": 3, "//": 4, "%": 5, "**": 6}.get(islec)
        if op is None:
            raise TurCikarimHatasi(f"'{islec}' işleci CSV değeriyle derlenemedi", satir=satir)
        r = f"p_deger_islem({a}, {op}, {b}, {satir}, {sutun})"
        if isinstance(sonuc_tur, GercekTur):
            return f"({r}).s"
        if isinstance(sonuc_tur, MetinTur):
            return f"({r}).m"
        if isinstance(sonuc_tur, TamTur):
            return f'p_g_tam_yap(({r}).s, "", {satir}, {sutun})'
        return r

    def _kesir_ikili_kod(self, islec, sk, st, gk, gt, satir, sutun):
        """calisma._kesir_islem: kesir ile tam/kesir kesin (kesir; '//' tam), kesir ile gerçek: karşılaştırma kesin,
        aritmetik _kesir_ondalik ile gerçek sayıda. İşlenen kodları hazır (yan etkisiz ya da geçici)."""
        g, k = GercekTur(), KesirTur()
        if isinstance(st, GercekTur) or isinstance(gt, GercekTur):
            if islec in ("==", "!=", "<", "<=", ">", ">="):
                if isinstance(st, KesirTur):
                    c = f"p_g_kesir_karsilastir({sk}, {self._donustur(gk, gt, g)})"
                else:
                    c = f"(-p_g_kesir_karsilastir({gk}, {self._donustur(sk, st, g)}))"
                return f"({c} {islec} 0)"
            a = f"p_g_kesirden({sk}, {satir}, {sutun})" if isinstance(st, KesirTur) else self._donustur(sk, st, g)
            b = f"p_g_kesirden({gk}, {satir}, {sutun})" if isinstance(gt, KesirTur) else self._donustur(gk, gt, g)
            kod = self._ikili_kod(islec, a, g, b, g, satir, sutun, g)
            g_kod, k_kod = (gk, sk) if isinstance(st, KesirTur) else (sk, gk)
            if islec == "//":
                # Sonuç iki yolda da tam sayı; gerçek terim yorumlayıcıda tam sayıysa orada kesin kesir tabanı alınır
                # ((-6 / 3) // kesir(1, 3) → -6; 28 basamaklı ondalık bölme -7 verirdi)
                gk_kesir = f"p_g_kesire({g_kod}, {satir}, {sutun})"
                kesin = (f"p_kesir_tam_bol({k_kod}, {gk_kesir}, {satir}, {sutun})" if isinstance(st, KesirTur)
                         else f"p_kesir_tam_bol({gk_kesir}, {k_kod}, {satir}, {sutun})")
                return f"(p_g_kesin_tam_bol_mu({g_kod}, {k_kod}) ? {kesin} : {kod})"  # '//' derlemede de tam (int64)
            # Gerçek terim yorumlayıcıda tam sayıysa sonuç orada kesir olurdu: önce sonuç (yorumlayıcının hataları), sonra denetim
            us_kesirde = "true" if islec == "**" and isinstance(gt, KesirTur) else "false"
            v = self._yeni_gecici("kf")
            return (f"({{ {g.c_tur()} {v} = {kod}; p_g_kesir_farki_denetle({g_kod}, {k_kod}, {us_kesirde}, {satir}, {sutun}); "
                    f"{v}; }})")
        if islec == "**":
            # taban kesir, üs tam (tam/kesir tabana kesir üs tür çıkarımında reddedilir)
            return f"p_kesir_us({sk}, {gk}, {satir}, {sutun})"
        a = self._donustur(sk, st, k)
        b = self._donustur(gk, gt, k)
        if islec == "==":
            return f"p_kesir_esit({a}, {b})"
        if islec == "!=":
            return f"(!p_kesir_esit({a}, {b}))"
        if islec in ("<", "<=", ">", ">="):
            return f"(p_kesir_karsilastir({a}, {b}) {islec} 0)"
        fn = {"+": "p_kesir_topla", "-": "p_kesir_cikar", "*": "p_kesir_carp", "/": "p_kesir_bol",
              "//": "p_kesir_tam_bol", "%": "p_kesir_mod"}.get(islec)
        if fn is None:
            raise TurCikarimHatasi(f"'{islec}' işleci kesirle derlenemedi", satir=satir)
        return f"{fn}({a}, {b}, {satir}, {sutun})"

    def _ve_veya_uret(self, e):
        st, gt, sonuc = self._tur(e.sol), self._tur(e.sag), self._tur(e)
        c_islec = "&&" if e.islec == "ve" else "||"
        if isinstance(st, MantikTur) and isinstance(gt, MantikTur):
            return f"({self._ifade_uret(e.sol)} {c_islec} {self._ifade_uret(e.sag)})"
        v = self._yeni_gecici("vv")
        sk = self._ifade_uret(e.sol, sonuc)
        gk = self._ifade_uret(e.sag, sonuc)
        kosul = self._dogruluk(v, sonuc)
        if e.islec == "ve":
            return f"({{ {sonuc.c_tur()} {v} = {sk}; {kosul} ? ({gk}) : {v}; }})"
        return f"({{ {sonuc.c_tur()} {v} = {sk}; {kosul} ? {v} : ({gk}); }})"

    def _liste_birlestir_kodu(self, sk, st, gk, gt, sonuc):
        r_tag = sonuc._oge_etiketi()
        r_elem = sonuc.eleman_turu
        va, vb, vr, vi = (self._yeni_gecici(x) for x in ("a", "b", "r", "i"))
        parcalar = [
            f"{st.c_tur()} {va} = {sk};",
            f"{gt.c_tur()} {vb} = {gk};",
            f"p_liste_{r_tag} *{vr} = p_liste_{r_tag}_yeni(({va} ? {va}->uzunluk : 0) + ({vb} ? {vb}->uzunluk : 0));",
        ]
        for kaynak, kt in ((va, st), (vb, gt)):
            if isinstance(kt.eleman_turu, BosTur):
                continue  # hiç eleman almamış boş liste (yan etkisi va/vb atamasında çalıştı)
            eleman = self._donustur(f"{kaynak}->elemanlar[{vi}]", kt.eleman_turu, r_elem)
            parcalar.append(f"if ({kaynak}) for (int64_t {vi} = 0; {vi} < {kaynak}->uzunluk; {vi}++) p_liste_{r_tag}_ekle({vr}, {eleman});")
        return f"({{ {' '.join(parcalar)} {vr}; }})"

    def _liste_birlestir_uret(self, e):
        st, gt, sonuc = self._tur(e.sol), self._tur(e.sag), self._tur(e)
        return self._liste_birlestir_kodu(self._ifade_uret(e.sol), st, self._ifade_uret(e.sag), gt, sonuc)

    def _aralik_kodu(self, bas_kod, bit_kod, adim_kod, sonuc_tur, satir, sutun):
        elem = sonuc_tur.eleman_turu if isinstance(sonuc_tur, ListeTur) else TamTur()
        if isinstance(elem, BelkiTur):
            va, vl, vi = self._yeni_gecici("ar"), self._yeni_gecici("al"), self._yeni_gecici("ai")
            tag = elem.etiket()
            ek_val = self._donustur(f"{va}->elemanlar[{vi}]", TamTur(), elem)
            return (
                f"({{ p_liste_tam *{va} = p_egitim_aralik({bas_kod}, {bit_kod}, {adim_kod}, {satir}, {sutun}); "
                f"p_liste_{tag} *{vl} = p_liste_{tag}_yeni({va}->uzunluk > 0 ? {va}->uzunluk : 8); "
                f"for (int64_t {vi} = 0; {vi} < {va}->uzunluk; {vi}++) p_liste_{tag}_ekle({vl}, {ek_val}); {vl}; }})"
            )
        ad = "p_egitim_aralik_gercek" if isinstance(elem, GercekTur) else "p_egitim_aralik"
        return f"{ad}({bas_kod}, {bit_kod}, {adim_kod}, {satir}, {sutun})"

    def _ifade_uret_ham(self, e):
        if isinstance(e, SayiDugumu):
            if isinstance(e.deger, int):
                if e.deger == (-9223372036854775807 - 1):
                    return "(-9223372036854775807LL - 1LL)"
                return f"{e.deger}LL"
            if isinstance(self._tur(e), TamTur):
                return f"{int(e.deger)}LL"
            return self._g_sabit(e.deger, e)

        if isinstance(e, MetinDugumu):
            if getattr(e, "yakala_iletisi", False):
                # dene/yakala: yakala değişkenine bağlanan hata iletisi (o dene'nin çerçevesinde)
                return self.aktif_yakala_iletisi
            return f'"{c_egitim_metin_kacir(e.deger)}"'

        if isinstance(e, MantikDugumu):
            return "true" if e.deger else "false"

        if isinstance(e, BosDugumu):
            return "((uint8_t)0)"

        if isinstance(e, TuzakDugumu):
            hz = self._hazir_tuzak_kodu(e)
            ip = f'"{c_egitim_metin_kacir(e.ipucu)}"' if e.ipucu else "NULL"
            return (
                f'({{ {hz}p_egitim_tuzak("{c_egitim_metin_kacir(e.tur_adi)}", '
                f'"{c_egitim_metin_kacir(e.mesaj)}", {e.satir or 0}, {e.sutun or 0}, {ip}); 0LL; }})'
            )

        if isinstance(e, OrtaklikGeciciDugumu):
            return self._ortaklik_gecici_adlari[id(e)]

        if isinstance(e, YoksaDugumu):
            st, gt, sonuc = self._tur(e.sol), self._tur(e.sag), self._tur(e)
            if isinstance(st, (BosDegerTur, BosTur)):
                return f"({{ (void)({self._ifade_uret(e.sol)}); {self._ifade_uret(e.sag, sonuc)}; }})"
            if isinstance(st, BelkiTur):
                vb = self._yeni_gecici("bs")
                sol_k = self._ifade_uret(e.sol)
                dolu_k = self._donustur(f"{vb}.deger", st.ic_tur, sonuc)
                bos_k = self._ifade_uret(e.sag, sonuc)
                return f"({{ {st.c_tur()} {vb} = ({sol_k}); {vb}.var_mi ? ({dolu_k}) : ({bos_k}); }})"
            if isinstance(st, DegerTur):
                vb = self._yeni_gecici("bs")
                return (f"({{ p_deger {vb} = ({self._ifade_uret(e.sol)}); {vb}.tur != P_D_BOS ? "
                        f"({self._donustur(vb, st, sonuc)}) : ({self._ifade_uret(e.sag, sonuc)}); }})")
            return self._ifade_uret(e.sol, sonuc)

        if isinstance(e, KisaIslevDugumu):
            ko = getattr(e, "kisa_ornegi")
            it = ko.imza
            tag = it.etiket()
            vfn = self._yeni_gecici("fn")
            temsil = c_egitim_metin_kacir(f"<işlev isimsiz({', '.join(e.parametreler)})>")
            parcalar = []
            if ko.yakalananlar:
                venv = self._yeni_gecici("env")
                parcalar.append(f"{ko.c_ortam_adi} *{venv} = ({ko.c_ortam_adi}*)p_egitim_arena_alloc(sizeof({ko.c_ortam_adi}));")
                for ad in ko.yakalananlar:
                    c_ad = c_ad_donustur(ad)
                    parcalar.append(f"{venv}->{c_ad} = {self._kutu_isaretcisi(ad)};")
                    if self._kisa_dis_bayrakli_mi(ko, ad):
                        parcalar.append(f"{venv}->{c_ad}__a = {self._kutu_bayrak_isaretcisi(ad)};")
                ortam_arg = venv
            else:
                ortam_arg = "NULL"
            parcalar += [
                f"p_{tag} *{vfn} = (p_{tag}*)p_egitim_arena_alloc(sizeof(p_{tag}));",
                f"{vfn}->fn = {ko.c_fonk_adi};",
                f"{vfn}->ortam = {ortam_arg};",
                f'{vfn}->temsil = "{temsil}";',
                f"{vfn}->kimlik = {vfn};",
            ]
            return f"({{ {' '.join(parcalar)} {vfn}; }})"

        if isinstance(e, DegiskenDugumu):
            return self._okuma_kodu(e)

        if isinstance(e, ListeDugumu):
            liste_tur = self._tur(e)
            elem_tur = liste_tur.eleman_turu if isinstance(liste_tur, ListeTur) else TamTur()
            tag = elem_tur.etiket()
            var_l = self._yeni_gecici("lst")
            parcalar = [f"({{ p_liste_{tag} *{var_l} = p_liste_{tag}_yeni({len(e.elemanlar)});"]
            for el in e.elemanlar:
                parcalar.append(f"p_liste_{tag}_ekle({var_l}, {self._ifade_uret(el, elem_tur)});")
            parcalar.append(f"{var_l}; }})")
            return " ".join(parcalar)

        if isinstance(e, KumeDugumu):
            kume_tur = self._tur(e)
            elem_tur = kume_tur.eleman_turu
            tag = kume_tur.etiket()
            var_k = self._yeni_gecici("kume")
            parcalar = [f"({{ p_{tag} *{var_k} = p_{tag}_yeni({len(e.elemanlar)});"]
            for el in e.elemanlar:
                parcalar.append(f"p_{tag}_ekle({var_k}, {self._ifade_uret(el, elem_tur)});")
            parcalar.append(f"{var_k}; }})")
            return " ".join(parcalar)

        if isinstance(e, KumeListesiDugumu):
            return f"p_{self._tur(e.ifade).etiket()}_listeye({self._ifade_uret(e.ifade)})"

        if isinstance(e, SozlukDugumu):
            soz_tur = self._tur(e)
            a_tur, d_tur = soz_tur.anahtar_turu, soz_tur.deger_turu
            tag = soz_tur.etiket()
            var_s = self._yeni_gecici("soz")
            parcalar = [f"({{ p_{tag} *{var_s} = p_{tag}_yeni({len(e.ciftler)});"]
            for kd, vd in e.ciftler:
                vk, vv = self._yeni_gecici("k"), self._yeni_gecici("v")
                parcalar.append(f"{a_tur.c_tur()} {vk} = {self._ifade_uret(kd, a_tur)};")
                parcalar.append(f"{d_tur.c_tur()} {vv} = {self._ifade_uret(vd, d_tur)};")
                parcalar.append(f"p_{tag}_yaz({var_s}, {vk}, {vv});")
            parcalar.append(f"{var_s}; }})")
            return " ".join(parcalar)

        if isinstance(e, ListeUreticiDugumu):
            kol_tur = self._tur(e.koleksiyon)
            kol_ic = belkisiz(kol_tur)
            sonuc_liste_tur = self._tur(e)
            sonuc_elem_tur = sonuc_liste_tur.eleman_turu
            res_tag = sonuc_elem_tur.etiket()
            kap = f"p_kume_{res_tag}" if isinstance(sonuc_liste_tur, KumeTur) else f"p_liste_{res_tag}"  # {ifade her x ...}
            if isinstance(kol_ic, BosTur):
                return f"({{ (void)({self._ifade_uret(e.koleksiyon)}); {kap}_yeni(0); }})"
            kol_kodu = self._ifade_uret(e.koleksiyon)
            if isinstance(kol_tur, BelkiTur):
                kol_kodu = self._belki_ac(kol_kodu, kol_tur, "'boş' üzerinde döngü kurulamaz.", "'her' döngüsü yalnızca liste, sözlük, küme veya metinler üzerinde çalışır.", e.satir, e.sutun)
            if isinstance(kol_ic, KumeTur):
                kol_kodu = f"p_{kol_ic.etiket()}_listeye({kol_kodu})"
                kol_ic = ListeTur(kol_ic.hucre)
            var_res, var_k, var_i, var_n = (self._yeni_gecici(x) for x in ("res", "k", "i", "n"))
            c_x = c_ad_donustur(e.degisken_adi)
            kutulu_kume = e in self.tc.kutulu_kumeler
            parcalar = [f"({{ {kap} *{var_res} = {kap}_yeni(16);"]
            if isinstance(kol_ic, SozlukTur):
                elem_c = kol_ic.anahtar_turu.c_tur()
                if kutulu_kume:
                    parcalar.append(
                        f"{elem_c} *{c_x} = ({elem_c}*)p_egitim_arena_alloc(sizeof({elem_c})); "
                        f"*{c_x} = {self._ilk_deger(kol_ic.anahtar_turu)};"
                    )
                var_ver = self._yeni_gecici("ver")
                soz_tuzak = f'p_egitim_tuzak("Çalışma Zamanı Hatası", "Döngü sırasında sözlük boyutu değiştirilemez.", {e.satir}, {e.sutun}, NULL)'
                parcalar += [
                    f"{kol_ic.c_tur()} {var_k} = {kol_kodu};",
                    f"uint64_t {var_ver} = {var_k} ? {var_k}->surum : 0;",
                    f"for (int64_t {var_i} = 0; {var_k} != NULL && ({var_k}->surum != {var_ver} ? ({soz_tuzak}, false) : {var_i} < {var_k}->girdi_sayisi); {var_i}++) {{",
                    f"if (!{var_k}->girdiler[{var_i}].dolu) continue;",
                    f"*{c_x} = {var_k}->girdiler[{var_i}].anahtar;" if kutulu_kume
                    else f"{elem_c} {c_x} = {var_k}->girdiler[{var_i}].anahtar;",
                ]
            elif isinstance(kol_ic, MetinTur):
                if kutulu_kume:
                    parcalar.append(f'const char **{c_x} = (const char**)p_egitim_arena_alloc(sizeof(const char*)); *{c_x} = "";')
                parcalar += [
                    f"const char *{var_k} = {kol_kodu};",
                    f"int64_t {var_n} = p_egitim_metin_uzunluk({var_k});",
                    f"for (int64_t {var_i} = 0; {var_i} < {var_n}; {var_i}++) {{",
                    f"*{c_x} = p_egitim_metin_indeks({var_k}, {var_i}, {e.satir}, {e.sutun});" if kutulu_kume
                    else f"const char *{c_x} = p_egitim_metin_indeks({var_k}, {var_i}, {e.satir}, {e.sutun});",
                ]
            else:
                elem_c = kol_ic.eleman_turu.c_tur()
                if kutulu_kume:
                    parcalar.append(
                        f"{elem_c} *{c_x} = ({elem_c}*)p_egitim_arena_alloc(sizeof({elem_c})); "
                        f"*{c_x} = {self._ilk_deger(kol_ic.eleman_turu)};"
                    )
                parcalar += [
                    f"{kol_ic.c_tur()} {var_k} = {kol_kodu};",
                    f"for (int64_t {var_i} = 0; {var_k} != NULL && {var_i} < {var_k}->uzunluk; {var_i}++) {{",
                    f"*{c_x} = {var_k}->elemanlar[{var_i}];" if kutulu_kume
                    else f"{elem_c} {c_x} = {var_k}->elemanlar[{var_i}];",
                ]
            self.ic_adlar.append(e.degisken_adi)
            eski_kutulu = e.degisken_adi in self.kutulu_ic_adlar
            if kutulu_kume:
                self.kutulu_ic_adlar.add(e.degisken_adi)
            try:
                ekle = f"{kap}_ekle({var_res}, {self._ifade_uret(e.ifade, sonuc_elem_tur)});"
                if e.kosul is not None:
                    parcalar.append(f"if ({self._kosul_kodu(e.kosul)}) {{ {ekle} }}")
                else:
                    parcalar.append(ekle)
            finally:
                self.ic_adlar.pop()
                if kutulu_kume and not eski_kutulu:
                    self.kutulu_ic_adlar.discard(e.degisken_adi)
            parcalar.append("}")
            parcalar.append(f"{var_res}; }})")
            return " ".join(parcalar)

        if isinstance(e, SozlukUreticiDugumu):
            kol_tur = self._tur(e.koleksiyon)
            kol_ic = belkisiz(kol_tur)
            soz_tur = self._tur(e)
            a_tur, d_tur = soz_tur.anahtar_turu, soz_tur.deger_turu
            tag = soz_tur.etiket()
            if isinstance(kol_ic, BosTur):
                return f"({{ (void)({self._ifade_uret(e.koleksiyon)}); p_{tag}_yeni(0); }})"
            kol_kodu = self._ifade_uret(e.koleksiyon)
            if isinstance(kol_tur, BelkiTur):
                kol_kodu = self._belki_ac(kol_kodu, kol_tur, "'boş' üzerinde döngü kurulamaz.", "'her' döngüsü yalnızca liste, sözlük, küme veya metinler üzerinde çalışır.", e.satir, e.sutun)
            if isinstance(kol_ic, KumeTur):
                kol_kodu = f"p_{kol_ic.etiket()}_listeye({kol_kodu})"
                kol_ic = ListeTur(kol_ic.hucre)
            var_res, var_k, var_i, var_n = (self._yeni_gecici(x) for x in ("soz", "k", "i", "n"))
            c_x = c_ad_donustur(e.degisken_adi)
            kutulu_kume = e in self.tc.kutulu_kumeler
            parcalar = [f"({{ p_{tag} *{var_res} = p_{tag}_yeni(16);"]
            if isinstance(kol_ic, SozlukTur):
                elem_c = kol_ic.anahtar_turu.c_tur()
                if kutulu_kume:
                    parcalar.append(
                        f"{elem_c} *{c_x} = ({elem_c}*)p_egitim_arena_alloc(sizeof({elem_c})); "
                        f"*{c_x} = {self._ilk_deger(kol_ic.anahtar_turu)};"
                    )
                var_ver = self._yeni_gecici("ver")
                soz_tuzak = f'p_egitim_tuzak("Çalışma Zamanı Hatası", "Döngü sırasında sözlük boyutu değiştirilemez.", {e.satir}, {e.sutun}, NULL)'
                parcalar += [
                    f"{kol_ic.c_tur()} {var_k} = {kol_kodu};",
                    f"uint64_t {var_ver} = {var_k} ? {var_k}->surum : 0;",
                    f"for (int64_t {var_i} = 0; {var_k} != NULL && ({var_k}->surum != {var_ver} ? ({soz_tuzak}, false) : {var_i} < {var_k}->girdi_sayisi); {var_i}++) {{",
                    f"if (!{var_k}->girdiler[{var_i}].dolu) continue;",
                    f"*{c_x} = {var_k}->girdiler[{var_i}].anahtar;" if kutulu_kume
                    else f"{elem_c} {c_x} = {var_k}->girdiler[{var_i}].anahtar;",
                ]
            elif isinstance(kol_ic, MetinTur):
                if kutulu_kume:
                    parcalar.append(f'const char **{c_x} = (const char**)p_egitim_arena_alloc(sizeof(const char*)); *{c_x} = "";')
                parcalar += [
                    f"const char *{var_k} = {kol_kodu};",
                    f"int64_t {var_n} = p_egitim_metin_uzunluk({var_k});",
                    f"for (int64_t {var_i} = 0; {var_i} < {var_n}; {var_i}++) {{",
                    f"*{c_x} = p_egitim_metin_indeks({var_k}, {var_i}, {e.satir}, {e.sutun});" if kutulu_kume
                    else f"const char *{c_x} = p_egitim_metin_indeks({var_k}, {var_i}, {e.satir}, {e.sutun});",
                ]
            else:
                elem_c = kol_ic.eleman_turu.c_tur()
                if kutulu_kume:
                    parcalar.append(
                        f"{elem_c} *{c_x} = ({elem_c}*)p_egitim_arena_alloc(sizeof({elem_c})); "
                        f"*{c_x} = {self._ilk_deger(kol_ic.eleman_turu)};"
                    )
                parcalar += [
                    f"{kol_ic.c_tur()} {var_k} = {kol_kodu};",
                    f"for (int64_t {var_i} = 0; {var_k} != NULL && {var_i} < {var_k}->uzunluk; {var_i}++) {{",
                    f"*{c_x} = {var_k}->elemanlar[{var_i}];" if kutulu_kume
                    else f"{elem_c} {c_x} = {var_k}->elemanlar[{var_i}];",
                ]
            self.ic_adlar.append(e.degisken_adi)
            eski_kutulu = e.degisken_adi in self.kutulu_ic_adlar
            if kutulu_kume:
                self.kutulu_ic_adlar.add(e.degisken_adi)
            try:
                vk, vv = self._yeni_gecici("sk"), self._yeni_gecici("sv")
                ekle = (
                    f"{a_tur.c_tur()} {vk} = {self._ifade_uret(e.anahtar, a_tur)}; "
                    f"{d_tur.c_tur()} {vv} = {self._ifade_uret(e.deger, d_tur)}; "
                    f"p_{tag}_yaz({var_res}, {vk}, {vv});"
                )
                if e.kosul is not None:
                    parcalar.append(f"if ({self._kosul_kodu(e.kosul)}) {{ {ekle} }}")
                else:
                    parcalar.append(ekle)
            finally:
                self.ic_adlar.pop()
                if kutulu_kume and not eski_kutulu:
                    self.kutulu_ic_adlar.discard(e.degisken_adi)
            parcalar.append("}")
            parcalar.append(f"{var_res}; }})")
            return " ".join(parcalar)

        if isinstance(e, KosulIfadesiDugumu):
            sonuc_tur = self._tur(e)
            kod = self._ifade_uret(e.varsayilan, sonuc_tur)
            for k, d in reversed(e.dallar):
                kod = f"({self._kosul_kodu(k)} ? {self._ifade_uret(d, sonuc_tur)} : {kod})"
            return kod

        if isinstance(e, BicimliMetinDugumu):
            if not e.parcalar:
                return '""'
            ogeler = []
            for p in e.parcalar:
                if isinstance(p, Dugum):
                    ogeler.append((p, f"p_egitim_metin_donustur_{self._tur(p).etiket()}({self._ifade_uret(p)})", MetinTur()))
                else:
                    sabit = MetinDugumu(str(p))
                    ogeler.append((sabit, f'"{c_egitim_metin_kacir(str(p))}"', MetinTur()))
            on, kodlar = self._sirala(ogeler)
            sonuc = kodlar[0]
            for k in kodlar[1:]:
                sonuc = f"p_egitim_metin_birlestir({sonuc}, {k})"
            return self._sarmala(on, sonuc)

        if isinstance(e, DilimDugumu):
            return self._dilim_kodu(e)

        if isinstance(e, IndeksErisimDugumu):
            hedef_tur = self._tur(e.hedef)
            hedef_ic = belkisiz(hedef_tur)
            hk = self._ifade_uret(e.hedef)
            if isinstance(hedef_ic, KayitSozlukTur):
                if getattr(e, "kayit_anahtar_yok", None) is not None:
                    k_yok = c_egitim_metin_kacir(e.kayit_anahtar_yok)
                    return f'({{ (void)({hk}); p_egitim_tuzak("Anahtar Hatası", "\'{k_yok}\' anahtarı sözlükte bulunamadı.", {e.satir}, {e.sutun}, NULL); 0LL; }})'
                c_ad, _ = hedef_ic.alan_bul(e.indeks.deger)
                if isinstance(hedef_tur, BelkiTur):
                    hk = self._belki_ac(hk, hedef_tur, "boş türünde indeks erişimi yapılamaz.", "İndeks erişimi listeler, metinler ve sözlükler için desteklenir.", e.satir, e.sutun)
                return f"(({hk})->{c_ad})"
            if isinstance(hedef_ic, SozlukTur):
                a_tur = hedef_ic.anahtar_turu
                kk = self._ifade_uret(e.indeks, a_tur)
                if isinstance(hedef_tur, BelkiTur):
                    vs_b, vk = self._yeni_gecici("sb"), self._yeni_gecici("k")
                    tuzak = self._belki_sozluk_bos_sira_tuzak(vk, a_tur, e.satir, e.sutun)
                    return (
                        f"({{ {hedef_tur.c_tur()} {vs_b} = {hk}; {a_tur.c_tur()} {vk} = {kk}; "
                        f"if (!{vs_b}.var_mi) {{ {tuzak} }} "
                        f"p_{hedef_ic.etiket()}_oku({vs_b}.deger, {vk}, {e.satir}, {e.sutun}); }})"
                    )
                on, (hk, kk) = self._sirala([(e.hedef, hk, hedef_ic), (e.indeks, kk, a_tur)])
                return self._sarmala(on, f"p_{hedef_ic.etiket()}_oku({hk}, {kk}, {e.satir}, {e.sutun})")
            if isinstance(hedef_tur, BelkiTur):
                hk = self._belki_ac(hk, hedef_tur, "boş türünde indeks erişimi yapılamaz.", "İndeks erişimi listeler, metinler ve sözlükler için desteklenir.", e.satir, e.sutun)
            ik = self._tam_kodu(e.indeks, "İndeks bir tamsayı olmalıdır, sayı verildi.", e, bos_mesaj="İndeks bir tamsayı olmalıdır, boş verildi.")
            on, (hk, ik) = self._sirala([(e.hedef, hk, hedef_ic), (e.indeks, ik, TamTur())])
            if isinstance(hedef_ic, BosTur):
                return self._sarmala(on, f"({{ (void)({hk}); (void)({ik}); 0LL; }})")
            if isinstance(hedef_ic, MetinTur):
                return self._sarmala(on, f"p_egitim_metin_indeks({hk}, {ik}, {e.satir}, {e.sutun})")
            tag = hedef_ic.eleman_turu.etiket() if isinstance(hedef_ic, ListeTur) else "tam"
            return self._sarmala(on, f"p_liste_{tag}_indeks_oku({hk}, {ik}, {e.satir}, {e.sutun})")

        if isinstance(e, IcindeDugumu):
            et, kt = self._tur(e.eleman), self._tur(e.koleksiyon)
            kt_ic = belkisiz(kt)
            ve, vk, vi, vf = (self._yeni_gecici(x) for x in ("x", "kol", "i", "f"))
            ek, kk = self._ifade_uret(e.eleman), self._ifade_uret(e.koleksiyon)
            if isinstance(kt, BelkiTur):
                kk = self._belki_ac(kk, kt, "'boş' üzerinde 'içinde' kontrolü yapılamaz.", "'içinde' operatörü yalnızca sözlük, dizi veya metinler için geçerlidir.", e.satir, e.sutun)
            if isinstance(kt_ic, BosTur):
                c = f"({{ (void)({ek}); (void)({kk}); false; }})"
            elif isinstance(kt_ic, SozlukTur):
                ka_tur = kt_ic.anahtar_turu
                if isinstance(ka_tur, BosTur):
                    c = f"({{ (void)({ek}); (void)({kk}); false; }})"
                elif isinstance(et, BosDegerTur) and not isinstance(ka_tur, (BosDegerTur, BelkiTur)):
                    c = f"({{ (void)({ek}); (void)({kk}); false; }})"
                elif self._donusturulebilir_mi(et, ka_tur):
                    c = f"({{ {et.c_tur()} {ve} = ({ek}); {kt_ic.c_tur()} {vk} = ({kk}); p_{kt_ic.etiket()}_var_mi({vk}, {self._donustur(ve, et, ka_tur)}); }})"
                else:
                    # Örn. gerçek (1.0) içinde tam anahtarlı sözlük ({1: "x"}) veya belki[T] içinde T anahtarlı sözlük
                    esit = self._ikili_kod("==", f"{vk}->girdiler[{vi}].anahtar", ka_tur, ve, et, e.satir, e.sutun)
                    c = (
                        f"({{ {et.c_tur()} {ve} = ({ek}); {kt_ic.c_tur()} {vk} = ({kk}); bool {vf} = false; "
                        f"for (int64_t {vi} = 0; {vk} != NULL && {vi} < {vk}->girdi_sayisi; {vi}++) {{ "
                        f"if ({vk}->girdiler[{vi}].dolu && ({esit})) {{ {vf} = true; break; }} }} {vf}; }})"
                    )
            elif isinstance(kt_ic, KayitSozlukTur):
                if isinstance(et, MetinTur):
                    c = f"({{ const char *{ve} = ({ek}); (void)({kk}); p_{kt_ic.etiket()}_icerir({ve}); }})"
                elif isinstance(et, BelkiTur) and isinstance(et.ic_tur, MetinTur):
                    c = f"({{ {et.c_tur()} {ve} = ({ek}); (void)({kk}); {ve}.var_mi && p_{kt_ic.etiket()}_icerir({ve}.deger); }})"
                else:
                    c = f"({{ (void)({ek}); (void)({kk}); false; }})"
            elif isinstance(kt_ic, KumeTur):
                k_elem = kt_ic.eleman_turu
                if isinstance(k_elem, BosTur) or self.tc._kesin_ayrik_mi(et, k_elem):
                    c = f"({{ (void)({ek}); (void)({kk}); false; }})"
                elif self._donusturulebilir_mi(et, k_elem):
                    c = f"({{ {et.c_tur()} {ve} = ({ek}); {kt_ic.c_tur()} {vk} = ({kk}); p_{kt_ic.etiket()}_var_mi({vk}, {self._donustur(ve, et, k_elem)}); }})"
                else:
                    raise TurCikarimHatasi(f"{et} değeri {kt_ic} içinde derlemede aranamıyor", satir=e.satir)
            elif isinstance(kt_ic, MetinTur):
                if isinstance(et, BosDegerTur):
                    c = f"({{ (void)({ek}); (void)({kk}); false; }})"
                elif isinstance(et, BelkiTur):
                    c = f"({{ {et.c_tur()} {ve} = ({ek}); const char *{vk} = {kk}; {ve}.var_mi && p_egitim_metin_icinde({ve}.deger, {vk}); }})"
                else:
                    c = f"({{ const char *{ve} = {ek}; const char *{vk} = {kk}; p_egitim_metin_icinde({ve}, {vk}); }})"
            else:
                elem_t = kt_ic.eleman_turu
                esit = self._ikili_kod("==", f"{vk}->elemanlar[{vi}]", elem_t, ve, et, e.satir, e.sutun)
                c = (
                    f"({{ {et.c_tur()} {ve} = {ek}; {kt_ic.c_tur()} {vk} = {kk}; bool {vf} = false; "
                    f"for (int64_t {vi} = 0; {vk} != NULL && {vi} < {vk}->uzunluk; {vi}++) {{ "
                    f"if ({esit}) {{ {vf} = true; break; }} }} {vf}; }})"
                )
            return f"(!({c}))" if e.degil else c

        if isinstance(e, TekTerimliIslemDugumu):
            alt_tur = self._tur(e.ifade)
            alt_ic = belkisiz(alt_tur)
            alt_kod = self._ifade_uret(e.ifade)
            if isinstance(alt_tur, DegerTur) and e.islec in ("-", "+"):
                return f"p_deger_tekli({alt_kod}, {'true' if e.islec == '-' else 'false'}, {e.satir}, {e.sutun})"
            if e.islec == "-":
                if isinstance(alt_tur, BelkiTur):
                    alt_kod = self._belki_ac(alt_kod, alt_tur, "Eksi işareti (-) yalnızca sayılar için geçerlidir, boş verildi.", None, e.satir, e.sutun)
                if isinstance(alt_ic, (TamTur, BosTur)):
                    return f"p_egitim_eksi_tam({alt_kod}, {e.satir}, {e.sutun})"
                if isinstance(alt_ic, KesirTur):
                    return f"p_kesir_eksi({alt_kod}, {e.satir}, {e.sutun})"
                return f"p_g_eksi({alt_kod}, {e.satir}, {e.sutun})"
            if e.islec == "+":
                if isinstance(alt_tur, BelkiTur):
                    alt_kod = self._belki_ac(alt_kod, alt_tur, "Artı işareti (+) yalnızca sayılar için geçerlidir, boş verildi.", None, e.satir, e.sutun)
                return alt_kod
            return f"(!({self._kosul_kodu(e.ifade)}))"

        if isinstance(e, IkiTerimliIslemDugumu):
            islec = e.islec
            st, gt = self._tur(e.sol), self._tur(e.sag)
            if islec in ("ve", "veya"):
                return self._ve_veya_uret(e)
            if islec == "..":
                mesaj = "Aralık parametreleri tamsayı olmalıdır."
                sk = self._tam_kodu(e.sol, mesaj, e)
                gk = self._tam_kodu(e.sag, mesaj, e)
                on, (sk, gk) = self._sirala([(e.sol, sk, TamTur()), (e.sag, gk, TamTur())])
                return self._sarmala(on, self._aralik_kodu(sk, gk, "1", self._tur(e), e.satir, e.sutun))
            sk, gk = self._ifade_uret(e.sol), self._ifade_uret(e.sag)
            on, (sk, gk) = self._sirala([(e.sol, sk, st), (e.sag, gk, gt)])
            return self._sarmala(on, self._ikili_kod(islec, sk, st, gk, gt, e.satir, e.sutun, self._tur(e)))

        if isinstance(e, NitelikErisimDugumu):
            hedef_tur = self._tur(e.hedef)
            hedef_ic = belkisiz(hedef_tur)
            hk = self._ifade_uret(e.hedef)
            if isinstance(hedef_ic, BosTur):
                return f"({{ (void)({hk}); 0LL; }})"
            if isinstance(hedef_tur, BelkiTur):
                hk = self._belki_ac(hk, hedef_tur, "'boş' nesnesinde nitelik erişimi yapılamaz.", None, e.satir, e.sutun)
            nt = getattr(e, "nitelik_turu", None)
            if nt == "nitelik_yok":
                return self._nitelik_yok_kodu(e.nitelik_yok_kalip, hedef_ic, hk, e.nitelik, e.satir, e.sutun, self._tur(e))
            if nt == "bagli_metot":
                kb, fn_m = e.bagli_metot_hedef
                it = self._tur(e)
                tag = it.etiket()
                tramp = f"p_bm_tramp_{c_ad_parcasi(kb.ad)}__{c_ad_parcasi(fn_m.ad)}__{tag}"
                temsil = c_egitim_metin_kacir(f"<bağlı metot {fn_m.ad}>")
                vo, vfn = self._yeni_gecici("ko"), self._yeni_gecici("bm")
                return (
                    f"({{ {hedef_ic.c_tur()} {vo} = {hk}; "
                    f"p_{tag} *{vfn} = (p_{tag}*)p_egitim_arena_alloc(sizeof(p_{tag})); "
                    f"{vfn}->fn = {tramp}; {vfn}->ortam = {vo}; {vfn}->temsil = \"{temsil}\"; {vfn}->kimlik = {vfn}; {vfn}; }})"
                )
            kb = self.tc.kalip_bilgileri[hedef_ic.ad]
            c_alan = c_ad_parcasi(e.nitelik)
            if e.nitelik in kb.kurucu_alan_adlari:
                vo = self._yeni_gecici("ko")
                a_kac = c_egitim_metin_kacir(e.nitelik)
                return (
                    f'({{ {hedef_ic.c_tur()} {vo} = {hk}; '
                    f'if (!{vo}->var_{c_alan}) p_{hedef_ic.etiket()}_eksik_alan({vo}, "{a_kac}", {e.satir}, {e.sutun}); '
                    f'{vo}->a_{c_alan}; }})'
                )
            return f"(({hk})->a_{c_alan})"

        if isinstance(e, IslevCagrisiDugumu):
            return self._cagri_uret(e)

        if isinstance(e, EngelliCagriDugumu):
            sonuc_tur = self._tur(e)
            kosul_kod = self._kosul_kodu(e.kosul)
            if isinstance(sonuc_tur, (BelkiTur, BosDegerTur, BosTur)):
                bos_kod = self._ilk_deger(sonuc_tur)
            else:
                bos_kod = self._donustur("((uint8_t)0)", BosDegerTur(), sonuc_tur)
            cagri_kod = self._ifade_uret(e.cagri, sonuc_tur)
            return f"({kosul_kod} ? ({bos_kod}) : ({cagri_kod}))"

        if isinstance(e, AkisCagriDugumu):
            S, C = e.satir or 0, e.sutun or 0
            if getattr(e, "akis_tuzak", False):
                parcalar = []
                for a in e.cagri.argumanlar:
                    ifade = a.deger if isinstance(a, AdliArgumanDugumu) else a
                    parcalar.append(f"(void)({self._ifade_uret(ifade)});")
                m_k = c_egitim_metin_kacir(f"'){e.ek}' eki için çağrıda en az bir alıcı veya konumsal argüman bulunmalıdır.")
                ip_k = c_egitim_metin_kacir(f"Örnek: liste.ekle(x){e.ek} veya ekle(liste, x){e.ek}")
                parcalar.append(f'p_egitim_tuzak("Çalışma Zamanı Hatası", "{m_k}", {S}, {C}, "{ip_k}");')
                return f"({{ {' '.join(parcalar)} {self._ilk_deger(self._tur(e))}; }})"
            parcalar = []
            eski_harita = dict(self._ortaklik_gecici_adlari)
            try:
                h_if = getattr(e, "akis_h_ifade", None)
                gecici_h = getattr(e, "akis_gecici_h", None)
                if h_if is not None and gecici_h is not None:
                    ht = self._tur(h_if)
                    vh = self._yeni_gecici("ah")
                    parcalar.append(f"{ht.c_tur()} {vh} = ({self._ifade_uret(h_if)}); (void){vh};")
                    self._ortaklik_gecici_adlari[id(gecici_h)] = vh
                v_if = e.akis_v_ifade
                vt = self._tur(v_if)
                vv = self._yeni_gecici("av")
                parcalar.append(f"{vt.c_tur()} {vv} = ({self._ifade_uret(v_if)});")
                self._ortaklik_gecici_adlari[id(e.akis_gecici_v)] = vv
                parcalar.append(f"(void)({self._ifade_uret(e.akis_sentetik_cagri)});")
                parcalar.append(f"{vv};")
            finally:
                self._ortaklik_gecici_adlari = eski_harita
            return f"({{ {' '.join(parcalar)} }})"

        if isinstance(e, ZincirCagriDugumu):
            sonuc_tur = self._tur(e)
            kip = getattr(e, "zincir_kip", "dolu")
            cagri_kod = self._ifade_uret(e.cagri)
            if kip == "daima_bos":
                bos_kod = self._ilk_deger(sonuc_tur) if isinstance(sonuc_tur, (BelkiTur, BosDegerTur, BosTur)) else self._donustur("((uint8_t)0)", BosDegerTur(), sonuc_tur)
                return f"({{ (void)({cagri_kod}); {bos_kod}; }})"
            cagri_t = self._tur(e.cagri)
            gecici_s = e.zincir_gecici
            sc = e.zincir_cagri
            eski_harita = dict(self._ortaklik_gecici_adlari)
            try:
                if kip == "belki":
                    vb = self._yeni_gecici("zb")
                    vv = self._yeni_gecici("zv")
                    vr = self._yeni_gecici("zr")
                    self._ortaklik_gecici_adlari[id(gecici_s)] = vv
                    sc_kod = self._ifade_uret(sc, sonuc_tur)
                    bos_kod = self._ilk_deger(sonuc_tur) if isinstance(sonuc_tur, (BelkiTur, BosDegerTur, BosTur)) else self._donustur("((uint8_t)0)", BosDegerTur(), sonuc_tur)
                    return (
                        f"({{ {cagri_t.c_tur()} {vb} = ({cagri_kod}); {sonuc_tur.c_tur()} {vr}; "
                        f"if (!{vb}.var_mi) {{ {vr} = ({bos_kod}); }} "
                        f"else {{ {cagri_t.ic_tur.c_tur()} {vv} = {vb}.deger; (void){vv}; {vr} = ({sc_kod}); }} "
                        f"{vr}; }})"
                    )
                if kip == "deger":
                    vb = self._yeni_gecici("zb")
                    vr = self._yeni_gecici("zr")
                    self._ortaklik_gecici_adlari[id(gecici_s)] = vb
                    sc_kod = self._ifade_uret(sc, sonuc_tur)
                    bos_kod = self._ilk_deger(sonuc_tur) if isinstance(sonuc_tur, (BelkiTur, BosDegerTur, BosTur)) else self._donustur("((uint8_t)0)", BosDegerTur(), sonuc_tur)
                    return (
                        f"({{ {cagri_t.c_tur()} {vb} = ({cagri_kod}); {sonuc_tur.c_tur()} {vr}; "
                        f"if ({vb}.tur == P_D_BOS) {{ {vr} = ({bos_kod}); }} "
                        f"else {{ {vr} = ({sc_kod}); }} "
                        f"{vr}; }})"
                    )
                vv = self._yeni_gecici("zv")
                self._ortaklik_gecici_adlari[id(gecici_s)] = vv
                sc_kod = self._ifade_uret(sc, sonuc_tur)
                return f"({{ {cagri_t.c_tur()} {vv} = ({cagri_kod}); (void){vv}; {sc_kod}; }})"
            finally:
                self._ortaklik_gecici_adlari = eski_harita

        if isinstance(e, OlmazsaDugumu):
            sonuc_tur = self._tur(e)
            S, C = e.satir or 0, e.sutun or 0
            if e.kip == "dondur" and getattr(e, "olmazsa_ust_duzey_tuzak", False):
                m_k = c_egitim_metin_kacir("'olmazsa döndür' yalnızca işlev içinde kullanılabilir.")
                ip_k = c_egitim_metin_kacir("Üst düzeyde varsayılan değer ('olmazsa değer') veya hata yakalama ('olmazsa h => ...') kullan.")
                return f'({{ p_egitim_tuzak("Çalışma Zamanı Hatası", "{m_k}", {S}, {C}, "{ip_k}"); {self._ilk_deger(sonuc_tur)}; }})'
            vc = self._yeni_gecici("oc")
            vr = self._yeni_gecici("or")
            self.dene_yigini.append((vc, self.dongu_derinligi))
            try:
                sol_k = self._ifade_uret(e.sol, sonuc_tur)
            finally:
                self.dene_yigini.pop()
            if e.kip == "dondur":
                kyn_cik = "p_kaynak_geri_yukle(_p_eski_kyn); " if self.cok_dosyali else ""
                cik = (f"p_dene_ust = {self.dene_yigini[0][0]}.onceki; " if self.dene_yigini else "") + kyn_cik
                if self.aktif_kisa is not None:
                    ret_val = self._ilk_deger(self.aktif_kisa.imza.donus_turu)
                elif self.aktif_islev is not None and self.aktif_islev.kurucu_mu:
                    ret_val = "((uint8_t)0)"
                else:
                    ret_val = self._ilk_deger(self.aktif_islev.donus_turu)
                else_k = f"{cik}return {ret_val};"
            elif e.kip == "varsayilan":
                sag_k = self._ifade_uret(e.sag, sonuc_tur)
                else_k = f"{vr} = ({sag_k});"
            elif e.kip == "yakala":
                kutulu_h = e in self.tc.kutulu_kumeler
                c_h = c_ad_donustur(e.hata_adi)
                self.ic_adlar.append(e.hata_adi)
                eski_kutulu = e.hata_adi in self.kutulu_ic_adlar
                if kutulu_h:
                    self.kutulu_ic_adlar.add(e.hata_adi)
                else:
                    self.kutulu_ic_adlar.discard(e.hata_adi)
                try:
                    sag_k = self._ifade_uret(e.sag, sonuc_tur)
                finally:
                    self.ic_adlar.pop()
                    if eski_kutulu:
                        self.kutulu_ic_adlar.add(e.hata_adi)
                    else:
                        self.kutulu_ic_adlar.discard(e.hata_adi)
                if kutulu_h:
                    h_decl = f"const char **{c_h} = (const char**)p_egitim_arena_alloc(sizeof(const char*)); *{c_h} = p_dene_ileti; (void){c_h};"
                else:
                    h_decl = f"const char *{c_h} = p_dene_ileti; (void){c_h};"
                else_k = f"{h_decl} {vr} = ({sag_k});"
            else:
                raise TurCikarimHatasi(f"desteklenmeyen 'olmazsa' kipi: {e.kip}", satir=S)
            return (
                f"({{ {sonuc_tur.c_tur()} {vr}; p_dene_cerceve {vc}; "
                f"{vc}.onceki = p_dene_ust; {vc}.dosya_adi = p_egitim_dosya_adi; "
                f"{vc}.kaynak_satirlari = p_egitim_kaynak_satirlari; {vc}.kaynak_satir_sayisi = p_egitim_kaynak_satir_sayisi; "
                f"p_dene_ust = &{vc}; "
                f"if (setjmp({vc}.nokta) == 0) {{ {vr} = ({sol_k}); p_dene_ust = {vc}.onceki; }} "
                f"else {{ {else_k} }} {vr}; }})"
            )

        raise TurCikarimHatasi(f"bu ifade için C üretilemedi ({type(e).__name__})", satir=getattr(e, "satir", None))

    @staticmethod
    def _cagri_argumanlari(e):
        # Adlı argümanlı yerleşik çağrısı: tür çıkarımı yorumlayıcının bağlamasıyla konumsala çevirdi (Aşama 3.2b)
        konumsal = getattr(e, "yerlesik_argumanlari", None)
        if konumsal is not None and str(getattr(e, "cagri_turu", None) or "").startswith("yerlesik_"):
            return list(konumsal)
        if isinstance(e.hedef, NitelikErisimDugumu):
            return [e.hedef.hedef] + list(e.argumanlar)
        return list(e.argumanlar)

    # ------------------------------------------------------------------
    # Aşama 3.2b: bağlama planlı çağrılar (adlı argüman, varsayılan parametre; calisma.parametreleri_bagla ile birebir)
    # ------------------------------------------------------------------

    def _varsayilan_thunk_adi(self, d):
        """Varsayılan parametre ifadesinin C işlevi: yorumlayıcıdaki gibi işlevin tanım ortamında (küresel bağlam) ve her
        çağrıda hesaplanır. Gövdesi uret() sonunda küresel bağlamda üretilir."""
        ad = self.varsayilan_thunklari.get(id(d))
        if ad is None:
            ad = f"p_varsayilan_{len(self.varsayilan_thunklari) + 1}"
            self.varsayilan_thunklari[id(d)] = ad
            self.varsayilan_bekleyen.append((ad, d))
        return ad

    def _varsayilan_thunk_govdeleri_uret(self):
        """Bekleyen thunk gövdeleri (küresel bağlamda); bir varsayılan başka bir varsayılanlı çağrı içerebilir."""
        govdeler, prototipler = [], []
        eski = (self.aktif_islev, self.aktif_kisa, self.girinti, self.ic_adlar, self.kutulu_ic_adlar)
        try:
            while self.varsayilan_bekleyen:
                ad, d = self.varsayilan_bekleyen.pop(0)
                self.aktif_islev, self.aktif_kisa, self.girinti = None, None, 1
                self.ic_adlar, self.kutulu_ic_adlar = [], set()
                t = self._tur(d)
                kod = self._ifade_uret(d)
                prototipler.append(f"static {t.c_tur()} {ad}(void);")
                if self.cok_dosyali:
                    k_id = getattr(d, "kaynak_id", 0)
                    govdeler.append(
                        f"static {t.c_tur()} {ad}(void) {{\n"
                        f"    const p_kaynak_baglam _p_eski_kyn = p_kaynak_degistir(&p_egitim_kaynaklar[{k_id}]);\n"
                        f"    {t.c_tur()} _vr = {kod};\n"
                        f"    p_kaynak_geri_yukle(_p_eski_kyn);\n"
                        f"    return _vr;\n"
                        f"}}\n"
                    )
                else:
                    govdeler.append(f"static {t.c_tur()} {ad}(void) {{\n    return {kod};\n}}\n")
        finally:
            self.aktif_islev, self.aktif_kisa, self.girinti, self.ic_adlar, self.kutulu_ic_adlar = eski
        return prototipler, govdeler

    def _plan_on_kodlari(self, plan):
        """Plan kaynaklarını (kaynak sırasıyla) geçicilere alır: [(geçici, tür)] ve deyim parçaları."""
        parcalar, kaynaklar = [], []
        for a in plan["kaynaklar"]:
            t = self._tur(a)
            if isinstance(t, BosTur):
                # Türü belirlenemeyen ifade: eski konumsal yoldaki gibi yan etkisi için hesaplanır, değeri _donustur ile
                # hedef türün ilk değeri olur
                parcalar.append(f"(void)({self._ifade_uret(a)});")
                kaynaklar.append(("0LL", t))
                continue
            v = self._yeni_gecici("ba")
            parcalar.append(f"{t.c_tur()} {v} = ({self._ifade_uret(a)});")
            kaynaklar.append((v, t))
        return parcalar, kaynaklar

    def _plan_varsayilan_kodlari(self, plan, parcalar):
        """Hesaplanma sırasıyla varsayılan thunk çağrıları (yerleşik tablo sabitleri burada hesaplanmaz)."""
        degerler = {}
        for d in plan["varsayilan_sirasi"]:
            if not isinstance(d, Dugum):
                continue
            t = self._tur(d)
            v = self._yeni_gecici("bv")
            parcalar.append(f"{t.c_tur()} {v} = {self._varsayilan_thunk_adi(d)}();")
            degerler[id(d)] = (v, t)
        return degerler

    @staticmethod
    def _plan_sade_mi(e, plan):
        """Adlı argümansız, varsayılansız ve hatasız plan: eski konumsal üretim yolu yeterli."""
        return (plan["hata"] is None and not plan["varsayilan_sirasi"]
                and not any(isinstance(a, AdliArgumanDugumu) for a in e.argumanlar))

    @staticmethod
    def _plan_hata_kodu(plan):
        mesaj, ipucu, satir, sutun = plan["hata"]
        ip = f'"{c_egitim_metin_kacir(ipucu)}"' if ipucu else "NULL"
        return f'p_egitim_tuzak("Çalışma Zamanı Hatası", "{c_egitim_metin_kacir(mesaj)}", {satir or 0}, {sutun or 0}, {ip});'

    def _plan_degerleri(self, plan, kaynaklar, varsayilanlar, param_turleri, alici_kodu=None):
        """Parametre sırasıyla değer kodları (hedef türe dönüştürülmüş); bağlanmayan parametre: None."""
        degerler = []
        for (k, v), pt in zip(plan["parametre"], param_turleri):
            if k == "alici":
                degerler.append(alici_kodu)
            elif k == "kaynak":
                kod, t = kaynaklar[v]
                degerler.append(self._donustur(kod, t, pt))
            elif k == "varsayilan":
                kod, t = varsayilanlar[id(v)]
                degerler.append(self._donustur(kod, t, pt))
            else:
                degerler.append(None)
        return degerler

    def _baglama_hatasi_kodu(self, e):
        """Bağlama hatası: yorumlayıcıdaki sırayla alıcı, argümanlar, (kalıpta) örnek oluşturma ve alan varsayılanları,
        hatadan önce hesaplanan varsayılanlar; sonra yorumlayıcının iletisiyle durur."""
        plan = e.baglama
        parcalar = []
        if isinstance(e.hedef, NitelikErisimDugumu):
            parcalar.append(f"(void)({self._ifade_uret(e.hedef.hedef)});")
        on, kaynaklar = self._plan_on_kodlari(plan)
        parcalar.extend(on)
        for vk, _t in kaynaklar:
            if vk.startswith("_"):
                parcalar.append(f"(void){vk};")
        kb = getattr(e, "hedef_kalip", None)
        if kb is not None and isinstance(e.hedef, DegiskenDugumu):
            parcalar.append(f"(void)p_{KalipTur(kb.ad, kb).etiket()}_yeni();")
        v_map = self._plan_varsayilan_kodlari(plan, parcalar)
        for vv, _t in v_map.values():
            parcalar.append(f"(void){vv};")
        parcalar.append(self._plan_hata_kodu(plan))
        return f"({{ {' '.join(parcalar)} {self._ilk_deger(self._tur(e))}; }})"

    @staticmethod
    def _tur_adi_sabiti(t):
        """calisma.turkce_tur_adi'nin derleme anında bilinen karşılığı (BelkiTur/BosTur için None)."""
        if isinstance(t, (TamTur, GercekTur)):
            return "sayı"
        if isinstance(t, MetinTur):
            return "metin"
        if isinstance(t, MantikTur):
            return "mantık"
        if isinstance(t, ListeTur):
            return "dizi"
        if isinstance(t, (SozlukTur, KayitSozlukTur)):
            return "sözlük"
        if isinstance(t, KumeTur):
            return "küme"
        if isinstance(t, KalipTur):
            return f"hücre<{t.gorunen_ad}>"
        if isinstance(t, IslevTur):
            return "işlev"
        if isinstance(t, BosDegerTur):
            return "boş"
        return None

    def _metne_kodu(self, kod, t):
        """deger_metinlestir(değer) — metin olduğu gibi, öteki türler yazdır biçiminde."""
        if isinstance(t, MetinTur):
            return kod
        return f"p_egitim_metin_donustur_{t.etiket()}({kod})"

    def _str_kodu(self, kod, t, satir):
        """Python str(x): yalnız metin ve tam sayıda deger_metinlestir ile aynı (tür kuralı ötekileri reddeder)."""
        if isinstance(t, MetinTur):
            return kod
        if isinstance(t, TamTur):
            return f"p_egitim_metin_donustur_tam({kod})"
        raise TurCikarimHatasi(f"{t} türünün Python str() yazımı derlemede desteklenmiyor", satir=satir)

    def _sirala_yardimcisi(self, kaynak_t, sonuc_t, fn_tur, anahtar_t):
        """Kaynak öğe türü, sonuç öğe türü ve (varsa) anahtar işlevi için özelleşmiş sıralama işlevi."""
        self.ek_yardimcilar.setdefault("sirala_genel", C_SIRALA_GENEL)
        k_tag = "tam" if isinstance(anahtar_t, BosTur) else anahtar_t.etiket()
        if k_tag not in C_SIRALA_KARS:
            raise TurCikarimHatasi(f"{anahtar_t} türüne göre sıralama derlemede desteklenmiyor")
        self.ek_yardimcilar.setdefault(f"sirala_kars_{k_tag}", C_SIRALA_KARS[k_tag])
        s_tag, r_tag = kaynak_t.etiket(), sonuc_t.etiket()
        ad = f"p_sirala_{s_tag}__{r_tag}__{fn_tur.etiket() if fn_tur is not None else 'yok'}"
        if ad in self.ek_yardimcilar:
            return ad
        k_c = "int64_t" if isinstance(anahtar_t, BosTur) else anahtar_t.c_tur()
        if fn_tur is not None:
            p_t = fn_tur.param_turleri[0]
            anahtar_ifade = f"f->fn(f->ortam, {self._donustur('kopya[i]', kaynak_t, p_t)})"
            anahtar_ifade = self._donustur(anahtar_ifade, fn_tur.donus_turu, anahtar_t) if not isinstance(anahtar_t, BosTur) else anahtar_ifade
            fn_param = f"{fn_tur.c_tur()} f, "
        else:
            anahtar_ifade = "kopya[i]"
            fn_param = ""
        donusum = self._donustur("kopya[dizin[i]]", kaynak_t, sonuc_t)
        self.ek_yardimcilar[ad] = f"""static p_liste_{r_tag}* {ad}(p_liste_{s_tag} *l, {fn_param}bool ters, int satir, int sutun) {{
    int64_t n = l ? l->uzunluk : 0;
    p_liste_{r_tag} *r = p_liste_{r_tag}_yeni(n > 0 ? n : 1);
    if (n == 0) return r;
    {kaynak_t.c_tur()} *kopya = ({kaynak_t.c_tur()}*)p_egitim_arena_alloc((size_t)n * sizeof({kaynak_t.c_tur()}));
    memcpy(kopya, l->elemanlar, (size_t)n * sizeof({kaynak_t.c_tur()}));
    {k_c} *anahtar = ({k_c}*)p_egitim_arena_alloc((size_t)n * sizeof({k_c}));
    for (int64_t i = 0; i < n; i++) anahtar[i] = {anahtar_ifade};
    int64_t *dizin = (int64_t*)p_egitim_arena_alloc_atomik((size_t)n * sizeof(int64_t));
    for (int64_t i = 0; i < n; i++) dizin[i] = i;
    p_sirala_baglam b = {{anahtar, ters, satir, sutun}};
    p_dizin_sirala(dizin, n, p_sirala_kars_{k_tag}, &b);
    for (int64_t i = 0; i < n; i++) p_liste_{r_tag}_ekle(r, {donusum});
    return r;
}}"""
        return ad

    def _dilim_kodu(self, e):
        """calisma.dilim (liste/metin). Önce bütün işlenenler soldan sağa hesaplanır; sonra yorumlayıcıdaki sırayla
        sınırlar tam sayı mı (boş sınır verilmemiş sayılır), hedef boş mu, adım 0 mı, sınır 0 mı denetlenir."""
        S, C = e.satir, e.sutun
        ht = self._tur(e.hedef)
        hi = belkisiz(ht)
        sonuc = self._tur(e)
        self.ek_yardimcilar.setdefault("harf_donustur", C_HARF_DONUSTUR)
        self.ek_yardimcilar.setdefault("dilim", C_DILIM)
        vh = self._yeni_gecici("dh")
        parcalar = [f"{ht.c_tur()} {vh} = ({self._ifade_uret(e.hedef)});"]
        hamlar = []
        for x in (e.baslangic, e.bitis, e.adim):
            if x is None:
                hamlar.append(None)
                continue
            t = self._tur(x)
            if isinstance(belkisiz(t), BosTur):
                raise TurCikarimHatasi("dilim sınırının türü derlemede belirlenemedi", satir=S)
            v = self._yeni_gecici("dx")
            parcalar.append(f"{t.c_tur()} {v} = ({self._ifade_uret(x)});")
            hamlar.append((v, t))
        sinirlar = []
        for ham in hamlar:
            if ham is None:
                sinirlar.append(("false", "0"))
                continue
            v, t = ham
            bv, bd = self._yeni_gecici("dv"), self._yeni_gecici("dd")
            parcalar.append(f"bool {bv} = true; int64_t {bd} = 0; (void){bv}; (void){bd};")

            def deger_kodu(kod, tt):
                if isinstance(tt, TamTur):
                    return f"{bd} = {kod};"
                if isinstance(tt, GercekTur):
                    return f'{bd} = p_g_tam_yap({kod}, "Dilim sınırları tamsayı olmalıdır, sayı verildi.", {S}, {C});'
                ad = self._tur_adi_sabiti(tt)
                if ad is None:
                    raise TurCikarimHatasi(f"dilim sınırı olarak {tt} türü derlemede desteklenmiyor", satir=S)
                mesaj = c_egitim_metin_kacir("Dilim sınırları tamsayı olmalıdır, " + ad + " verildi.")
                return f'p_egitim_tuzak("Çalışma Zamanı Hatası", "{mesaj}", {S}, {C}, NULL);'

            if isinstance(t, BosDegerTur):
                parcalar.append(f"(void){v}; {bv} = false;")
            elif isinstance(t, BelkiTur):
                parcalar.append(f"if ({v}.var_mi) {{ {deger_kodu(f'{v}.deger', t.ic_tur)} }} else {bv} = false;")
            else:
                parcalar.append(deger_kodu(v, t))
            sinirlar.append((bv, bd))
        ipucu = "Dilimleme dizi ve metinler için geçerlidir. Örnek: dizi[0:3]"
        hval = vh
        if isinstance(ht, BelkiTur):
            parcalar.append(f'if (!{vh}.var_mi) p_egitim_tuzak("Çalışma Zamanı Hatası", "boş türünde dilimleme yapılamaz.", '
                            f'{S}, {C}, "{c_egitim_metin_kacir(ipucu)}");')
            hval = f"{vh}.deger"
        (bv, bd), (tv, td), (av, ad) = sinirlar
        if e.adim is not None:
            parcalar.append(f'if ({av} && {ad} == 0) p_egitim_tuzak("Çalışma Zamanı Hatası", "Dilim adımı 0 olamaz.", {S}, {C}, NULL);')
        args = f"{bv}, {bd}, {tv}, {td}, {av}, {ad}"
        if isinstance(hi, MetinTur):
            return f"({{ {' '.join(parcalar)} p_egitim_metin_dilim({hval}, {args}); }})"
        if not isinstance(sonuc, ListeTur):
            raise TurCikarimHatasi("dilim sonucu derlemede belirlenemedi", satir=S)
        r_elem = sonuc.eleman_turu
        r_tag = r_elem.etiket()
        vr, vp, vj = self._yeni_gecici("dr"), self._yeni_gecici("dp"), self._yeni_gecici("j")
        if isinstance(hi, BosTur):
            parcalar.append(f"(void)({hval}); p_dilim_plani {vp} = p_dilim_plani_kur({args}, 0); (void){vp};")
            return f"({{ {' '.join(parcalar)} p_liste_{r_tag}_yeni(1); }})"
        vl = self._yeni_gecici("dl")
        val = self._donustur(f"{vl}->elemanlar[{vp}.bas + {vj} * {vp}.adim]", hi.eleman_turu, r_elem)
        parcalar.append(f"{hi.c_tur()} {vl} = {hval}; p_dilim_plani {vp} = p_dilim_plani_kur({args}, {vl} ? {vl}->uzunluk : 0); "
                        f"p_liste_{r_tag} *{vr} = p_liste_{r_tag}_yeni({vp}.sayi + 1); "
                        f"for (int64_t {vj} = 0; {vj} < {vp}.sayi; {vj}++) p_liste_{r_tag}_ekle({vr}, {val});")
        return f"({{ {' '.join(parcalar)} {vr}; }})"

    def _ek_deger_kodu(self, kod, t):
        """yerlesik_ek'in değer metni ve sayı kipi: sayı deger_metinlestir ile (sayı kipi), metin olduğu gibi,
        mantık ve boş metne() ile ("doğru", "boş"; sayıya benzeyip benzemediğine çalışma anında bakılır)."""
        if isinstance(t, MetinTur):
            return kod, "0", "NULL"
        if isinstance(t, (TamTur, GercekTur)):
            return self._metne_kodu(kod, t), "1", "NULL"
        if isinstance(t, KesirTur):
            # Kesir önce paydasıyla okunur (3/4: "dörtte üç"); ek, son okunan sözcüğe, yani paya uyar
            return self._metne_kodu(kod, t), "1", f"p_kesir_pay_metni({kod})"
        if isinstance(t, DegerTur):
            return f"p_egitim_metin_donustur_deger({kod})", f"(({kod}).tur == P_D_SAYI)", "NULL"
        if isinstance(t, MantikTur):
            return self._metne_kodu(kod, t), "0", "NULL"
        if isinstance(t, BosDegerTur):
            return f'((void)({kod}), "boş")', "0", "NULL"
        if isinstance(t, BelkiTur):
            # Yalnız boş "boş" olur; 0, "" gibi yanlış sayılan değerler olduğu gibi (doğruluk sınaması değil)
            var = f"({kod}).var_mi"
            m, k, kk = self._ek_deger_kodu(f"({kod}).deger", t.ic_tur)
            return f'({var} ? {m} : "boş")', f"({var} ? {k} : 0)", (f"({var} ? {kk} : NULL)" if kk != "NULL" else "NULL")
        raise TurCikarimHatasi(f"ek() {t} türüyle derlemede desteklenmiyor")

    def _asama31b_cagri(self, cagri, e, args, turler):
        S, C = e.satir, e.sutun
        if cagri == "yerlesik_ek":
            if any(isinstance(belkisiz(t), BosTur) for t in turler):
                raise TurCikarimHatasi("ek() türü belirlenemeyen değerle derlemede desteklenmiyor", satir=S)
            self.ek_yardimcilar.setdefault("harf_donustur", C_HARF_DONUSTUR)
            self.ek_yardimcilar.setdefault("harf_buyuk", c_harf_tablosu(True))
            self.ek_yardimcilar.setdefault("harf_kucuk", c_harf_tablosu(False))
            self.ek_yardimcilar.setdefault("ek", c_ek_yardimcilari())
            ogeler = [(a, self._ifade_uret(a), t) for a, t in zip(args, turler)]
            on, kodlar = self._sirala(ogeler)
            v0, v1 = self._yeni_gecici("ek"), self._yeni_gecici("ek")
            m, k, kk = self._ek_deger_kodu(v0, turler[0])
            ad, _k, _kk = self._ek_deger_kodu(v1, turler[1])
            return self._sarmala(on, f"({{ {turler[0].c_tur()} {v0} = ({kodlar[0]}); {turler[1].c_tur()} {v1} = ({kodlar[1]}); "
                                     f"p_egitim_ek_kaynakli({m}, {k}, {kk}, {ad}, {S}, {C}); }})")
        if cagri in ("yerlesik_buyuk_harf", "yerlesik_kucuk_harf"):
            t = turler[0]
            if isinstance(belkisiz(t), BosTur):
                raise TurCikarimHatasi("büyük_harf/küçük_harf türü belirlenemeyen değerle derlemede desteklenmiyor", satir=S)
            buyuk = cagri == "yerlesik_buyuk_harf"
            self.ek_yardimcilar.setdefault("harf_donustur", C_HARF_DONUSTUR)
            self.ek_yardimcilar.setdefault("harf_buyuk" if buyuk else "harf_kucuk", c_harf_tablosu(buyuk))
            ak = self._ifade_uret(args[0])
            if isinstance(t, BelkiTur):
                ad_tr = "büyük_harf" if buyuk else "küçük_harf"
                ak = self._belki_ac(ak, t, f"'{ad_tr}' bir metin bekliyor, boş verildi.", f"'{ad_tr}(metin)' şeklinde kullan.", S, C)
            return f"p_egitim_{'buyuk' if buyuk else 'kucuk'}_harf({ak})"

        if cagri == "yerlesik_sirala":
            kt = turler[0]
            kt_ic = belkisiz(kt)
            sonuc = self._tur(e)
            if not isinstance(sonuc, ListeTur):
                raise TurCikarimHatasi("sırala() sonucu derlemede belirlenemedi", satir=S)
            r_elem = sonuc.eleman_turu
            if isinstance(kt_ic, BosTur):
                raise TurCikarimHatasi("sırala() türü belirlenemeyen değerle derlemede desteklenmiyor", satir=S)
            ogeler = [(a, self._ifade_uret(a), t) for a, t in zip(args, turler)]
            on, kodlar = self._sirala(ogeler)
            parcalar, degerler = [], []
            for kod, t in zip(kodlar, turler):
                v = self._yeni_gecici("sr")
                parcalar.append(f"{t.c_tur()} {v} = ({kod}); (void){v};")
                degerler.append((v, t))
            ters, fn_tur, fn_kod = "false", None, None
            if len(degerler) >= 2:
                v2, t2 = degerler[1]
                if isinstance(t2, MantikTur) and len(degerler) == 2:
                    ters = v2
                elif isinstance(t2, IslevTur):
                    fn_tur, fn_kod = t2, v2
            if len(degerler) == 3:
                v3, t3 = degerler[2]
                ters = self._dogruluk(v3, t3)
            ipucu = "'sırala()' dizi veya metin ile kullanılır."
            if isinstance(kt_ic, SozlukTur):
                s_mesaj = c_egitim_metin_kacir("sözlük türü üzerinde 'sırala' yapılamaz.")
                s_ipucu = c_egitim_metin_kacir(ipucu + " Sözlükler için anahtarlar(sözlük) veya değerler(sözlük) kullanabilirsin.")
                parcalar.append(f'p_egitim_tuzak("Çalışma Zamanı Hatası", "{s_mesaj}", {S}, {C}, "{s_ipucu}");')
                return self._sarmala(on, f"({{ {' '.join(parcalar)} p_liste_{r_elem.etiket()}_yeni(1); }})")
            kol = degerler[0][0]
            if isinstance(kt, BelkiTur):
                kol = self._belki_ac(kol, kt, "boş türü üzerinde 'sırala' yapılamaz.", ipucu, S, C)
            if isinstance(kt_ic, MetinTur):
                self.ek_yardimcilar.setdefault("metin_harfleri", C_METIN_HARFLERI)
                kol, kaynak_t = f"p_egitim_metin_harfleri({kol})", MetinTur()
            else:
                kaynak_t = kt_ic.eleman_turu
            anahtar_t = fn_tur.donus_turu if fn_tur is not None else kaynak_t
            ad = self._sirala_yardimcisi(kaynak_t, r_elem, fn_tur, anahtar_t)
            cagri_args = [kol] + ([fn_kod] if fn_tur is not None else []) + [ters, str(S), str(C)]
            return self._sarmala(on, f"({{ {' '.join(parcalar)} {ad}({', '.join(cagri_args)}); }})")
        return None

    def _tur_hatasi_tuzak_kodu(self, kod, tur, mesaj_sablon, ipucu, satir, sutun, donus_kodu):
        """Uyumsuz tür veya BelkiTur için yorumlayıcıyla birebir çalışma zamanı tuzağı üretir."""
        ip = f'"{c_egitim_metin_kacir(ipucu)}"' if ipucu else "NULL"
        if isinstance(tur, BelkiTur):
            ic_ad = self._tur_adi_sabiti(tur.ic_tur)
            if ic_ad is None:
                raise TurCikarimHatasi("tür hatası iletisi derlemede belirlenemedi", satir=satir)
            m_var = c_egitim_metin_kacir(mesaj_sablon.format(ic_ad))
            m_bos = c_egitim_metin_kacir(mesaj_sablon.format("boş"))
            vb = self._yeni_gecici("th")
            return (
                f'({{ {tur.c_tur()} {vb} = ({kod}); '
                f'p_egitim_tuzak("Çalışma Zamanı Hatası", {vb}.var_mi ? "{m_var}" : "{m_bos}", {satir}, {sutun}, {ip}); '
                f'{donus_kodu}; }})'
            )
        ad = self._tur_adi_sabiti(tur)
        if ad is None:
            raise TurCikarimHatasi("tür hatası iletisi derlemede belirlenemedi", satir=satir)
        m = c_egitim_metin_kacir(mesaj_sablon.format(ad))
        return f'({{ (void)({kod}); p_egitim_tuzak("Çalışma Zamanı Hatası", "{m}", {satir}, {sutun}, {ip}); {donus_kodu}; }})'

    @staticmethod
    def _sayi_tur_adi_kodu(v, t):
        """Var olan (boş olmayan) sayı değerinin turkce_tur_adi C ifadesi: kesirde çalışma anında ("kesir"/"sayı")."""
        ic = belkisiz(t)
        if isinstance(ic, KesirTur):
            return f"p_kesir_tur_adi({v}.deger)" if isinstance(t, BelkiTur) else f"p_kesir_tur_adi({v})"
        return '"sayı"'

    def _tekil_yardimcisi(self, kaynak_t, sonuc_t):
        """İlk görülme sırasını koruyarak tekilleştiren özelleşmiş C yardımcısı (tüm eşitlik destekli türler)."""
        s_elem = TamTur() if isinstance(kaynak_t, BosTur) else kaynak_t
        r_elem = TamTur() if isinstance(sonuc_t, BosTur) else sonuc_t
        s_tag, r_tag = s_elem.etiket(), r_elem.etiket()
        ad = f"p_tekil_{s_tag}__{r_tag}"
        if ad in self.ek_yardimcilar:
            return ad
        s_c = s_elem.c_tur()
        donusum = self._donustur("x", s_elem, r_elem)
        if isinstance(s_elem, BosDegerTur):
            self.ek_yardimcilar[ad] = f"""static inline p_liste_{r_tag}* {ad}(p_liste_{s_tag} *l) {{
    p_liste_{r_tag} *r = p_liste_{r_tag}_yeni(1);
    if (l && l->uzunluk > 0) {{
        uint8_t x = l->elemanlar[0];
        p_liste_{r_tag}_ekle(r, {donusum});
    }}
    return r;
}}"""
            return ad
        if isinstance(s_elem, MantikTur):
            self.ek_yardimcilar[ad] = f"""static inline p_liste_{r_tag}* {ad}(p_liste_{s_tag} *l) {{
    int64_t n = l ? l->uzunluk : 0;
    p_liste_{r_tag} *r = p_liste_{r_tag}_yeni(2);
    bool gor[2] = {{false, false}};
    for (int64_t i = 0; i < n; i++) {{
        bool x = l->elemanlar[i];
        int idx = x ? 1 : 0;
        if (!gor[idx]) {{ gor[idx] = true; p_liste_{r_tag}_ekle(r, {donusum}); }}
    }}
    return r;
}}"""
            return ad
        if isinstance(s_elem, (TamTur, MetinTur)):
            h_expr = "p_egitim_hash_tam(x)" if isinstance(s_elem, TamTur) else "p_egitim_hash_str(x)"
            eq_expr = "(gor[gi] == x)" if isinstance(s_elem, TamTur) else "(strcmp(gor[gi], x) == 0)"
            self.ek_yardimcilar[ad] = f"""static inline p_liste_{r_tag}* {ad}(p_liste_{s_tag} *l) {{
    int64_t n = l ? l->uzunluk : 0;
    p_liste_{r_tag} *r = p_liste_{r_tag}_yeni(n > 0 ? n : 1);
    if (n == 0) return r;
    if (n <= 32) {{
        {s_c} *gor = ({s_c}*)p_egitim_arena_alloc((size_t)n * sizeof({s_c}));
        int64_t ng = 0;
        for (int64_t i = 0; i < n; i++) {{
            {s_c} x = l->elemanlar[i];
            bool var = false;
            for (int64_t j = 0; j < ng; j++) {{
                int64_t gi = j;
                if ({eq_expr}) {{ var = true; break; }}
            }}
            if (!var) {{ gor[ng++] = x; p_liste_{r_tag}_ekle(r, {donusum}); }}
        }}
        return r;
    }}
    int64_t tkap = 64;
    while (tkap < n * 2) tkap *= 2;
    int64_t *tablo = (int64_t*)p_egitim_arena_alloc_atomik((size_t)tkap * sizeof(int64_t));
    for (int64_t i = 0; i < tkap; i++) tablo[i] = -1;
    {s_c} *gor = ({s_c}*)p_egitim_arena_alloc((size_t)n * sizeof({s_c}));
    int64_t ng = 0;
    uint64_t maske = (uint64_t)(tkap - 1);
    for (int64_t i = 0; i < n; i++) {{
        {s_c} x = l->elemanlar[i];
        uint64_t sl = ({h_expr}) & maske;
        bool var = false;
        for (;;) {{
            int64_t gi = tablo[sl];
            if (gi < 0) {{ tablo[sl] = ng; break; }}
            if ({eq_expr}) {{ var = true; break; }}
            sl = (sl + 1) & maske;
        }}
        if (!var) {{ gor[ng++] = x; p_liste_{r_tag}_ekle(r, {donusum}); }}
    }}
    return r;
}}"""
            return ad
        esit_c = self._ikili_kod("==", "gor[j]", s_elem, "x", s_elem, 0, 0)
        self.ek_yardimcilar[ad] = f"""static inline p_liste_{r_tag}* {ad}(p_liste_{s_tag} *l) {{
    int64_t n = l ? l->uzunluk : 0;
    p_liste_{r_tag} *r = p_liste_{r_tag}_yeni(n > 0 ? n : 1);
    if (n == 0) return r;
    {s_c} *gor = ({s_c}*)p_egitim_arena_alloc((size_t)n * sizeof({s_c}));
    int64_t ng = 0;
    for (int64_t i = 0; i < n; i++) {{
        {s_c} x = l->elemanlar[i];
        bool var = false;
        for (int64_t j = 0; j < ng; j++) {{
            if ({esit_c}) {{ var = true; break; }}
        }}
        if (!var) {{ gor[ng++] = x; p_liste_{r_tag}_ekle(r, {donusum}); }}
    }}
    return r;
}}"""
        return ad

    def _asama34_cagri(self, cagri, e, args, turler):
        """Aşama 3.4 yerleşikleri: içerir_mi, sayı_yaz, yazıdan_sayı, tekil/tekilleş, terslen/temizlen/sıralan, dosya_*."""
        S, C = e.satir, e.sutun

        if cagri == "yerlesik_icerir_mi":
            ht, at = turler[0], turler[1]
            ht_ic = belkisiz(ht)
            ogeler = [(args[0], self._ifade_uret(args[0]), ht), (args[1], self._ifade_uret(args[1]), at)]
            on, kodlar = self._sirala(ogeler)
            vh, va = self._yeni_gecici("ih"), self._yeni_gecici("ia")
            parcalar = [f"{ht.c_tur()} {vh} = ({kodlar[0]});", f"{at.c_tur()} {va} = ({kodlar[1]});"]
            if not isinstance(ht_ic, (MetinTur, ListeTur, SozlukTur, KayitSozlukTur)):
                return self._sarmala(on, f"({{ {' '.join(parcalar)} (void){vh}; (void){va}; false; }})")
            if isinstance(ht_ic, KayitSozlukTur):
                if isinstance(at, MetinTur):
                    bak = f"p_{ht_ic.etiket()}_icerir({va})"
                    sonuc = f"({vh}.var_mi && {bak})" if isinstance(ht, BelkiTur) else bak
                    return self._sarmala(on, f"({{ {' '.join(parcalar)} (void){vh}; {sonuc}; }})")
                return self._sarmala(on, f"({{ {' '.join(parcalar)} (void){vh}; (void){va}; false; }})")
            if isinstance(ht_ic, MetinTur):
                if isinstance(at, BosTur):
                    return self._sarmala(on, f"({{ {' '.join(parcalar)} (void){vh}; (void){va}; false; }})")
                if isinstance(ht, BelkiTur):
                    sonuc = f"({vh}.var_mi && p_egitim_metin_icinde({va}, {vh}.deger))"
                else:
                    sonuc = f"p_egitim_metin_icinde({va}, {vh})"
                return self._sarmala(on, f"({{ {' '.join(parcalar)} {sonuc}; }})")
            if isinstance(ht_ic, SozlukTur):
                ka_tur = ht_ic.anahtar_turu
                if (
                    isinstance(ka_tur, BosTur)
                    or self.tc._kesin_ayrik_mi(at, ka_tur)
                    or (isinstance(at, BosDegerTur) and not isinstance(ka_tur, (BosDegerTur, BelkiTur)))
                ):
                    return self._sarmala(on, f"({{ {' '.join(parcalar)} (void){vh}; (void){va}; false; }})")
                s_ptr = f"{vh}.deger" if isinstance(ht, BelkiTur) else vh
                if self._donusturulebilir_mi(at, ka_tur):
                    bak = f"p_{ht_ic.etiket()}_var_mi({s_ptr}, {self._donustur(va, at, ka_tur)})"
                    sonuc = f"({vh}.var_mi && {bak})" if isinstance(ht, BelkiTur) else bak
                    return self._sarmala(on, f"({{ {' '.join(parcalar)} {sonuc}; }})")
                vs, vi, vf = self._yeni_gecici("is"), self._yeni_gecici("i"), self._yeni_gecici("f")
                esit = self._ikili_kod("==", f"{vs}->girdiler[{vi}].anahtar", ka_tur, va, at, S, C)
                dongu = (
                    f"{ht_ic.c_tur()} {vs} = {s_ptr}; "
                    f"for (int64_t {vi} = 0; {vs} != NULL && {vi} < {vs}->girdi_sayisi; {vi}++) {{ "
                    f"if ({vs}->girdiler[{vi}].dolu && ({esit})) {{ {vf} = true; break; }} }}"
                )
                parcalar.append(f"bool {vf} = false;")
                parcalar.append(f"if ({vh}.var_mi) {{ {dongu} }}" if isinstance(ht, BelkiTur) else dongu)
                return self._sarmala(on, f"({{ {' '.join(parcalar)} {vf}; }})")
            # ListeTur
            elem_t = ht_ic.eleman_turu
            if isinstance(elem_t, BosTur) or self.tc._kesin_ayrik_mi(at, elem_t):
                return self._sarmala(on, f"({{ {' '.join(parcalar)} (void){vh}; (void){va}; false; }})")
            l_ptr = f"{vh}.deger" if isinstance(ht, BelkiTur) else vh
            vl, vi, vf = self._yeni_gecici("il"), self._yeni_gecici("i"), self._yeni_gecici("f")
            esit = self._ikili_kod("==", f"{vl}->elemanlar[{vi}]", elem_t, va, at, S, C)
            dongu = (
                f"{ht_ic.c_tur()} {vl} = {l_ptr}; "
                f"for (int64_t {vi} = 0; {vl} != NULL && {vi} < {vl}->uzunluk; {vi}++) {{ "
                f"if ({esit}) {{ {vf} = true; break; }} }}"
            )
            parcalar.append(f"bool {vf} = false;")
            parcalar.append(f"if ({vh}.var_mi) {{ {dongu} }}" if isinstance(ht, BelkiTur) else dongu)
            return self._sarmala(on, f"({{ {' '.join(parcalar)} {vf}; }})")

        if cagri == "yerlesik_sayi_yaz":
            t = turler[0]
            t_ic = belkisiz(t)
            if isinstance(t_ic, BosTur):
                raise TurCikarimHatasi("sayı_yaz() türü belirlenemeyen değerle derlemede desteklenmiyor", satir=S)
            ak = self._ifade_uret(args[0])
            if not isinstance(t_ic, (TamTur, GercekTur, KesirTur)):
                return self._tur_hatasi_tuzak_kodu(ak, t, "'sayı_yaz' işlevi bir sayı bekliyor, {} verildi.", None, S, C, '""')
            self.ek_yardimcilar.setdefault("sayi_yaz_tam", C_SAYI_YAZ_TAM)
            if isinstance(t, BelkiTur):
                ak = self._belki_ac(ak, t, "'sayı_yaz' işlevi bir sayı bekliyor, boş verildi.", None, S, C)
            if isinstance(t_ic, TamTur):
                return f"p_egitim_sayi_yaz_tam({ak}, {S}, {C})"
            if isinstance(t_ic, KesirTur):
                self.ek_yardimcilar.setdefault("sayi_yaz_kesir", C_SAYI_YAZ_KESIR)
                return f"p_egitim_sayi_yaz_kesir({ak}, {S}, {C})"
            self.ek_yardimcilar.setdefault("sayi_yaz_ondalik", C_SAYI_YAZ_ONDALIK)
            self.ek_yardimcilar.setdefault(
                "sayi_yaz_gercek",
                C_SAYI_YAZ_GERCEK_ONDALIK if self.ondalik else C_SAYI_YAZ_GERCEK_DOUBLE,
            )
            return f"p_egitim_sayi_yaz_gercek({ak}, {S}, {C})"

        if cagri == "yerlesik_yazidan_sayi":
            t = turler[0]
            t_ic = belkisiz(t)
            if isinstance(t_ic, BosTur):
                raise TurCikarimHatasi("yazıdan_sayı() türü belirlenemeyen değerle derlemede desteklenmiyor", satir=S)
            ak = self._ifade_uret(args[0])
            if not isinstance(t_ic, MetinTur):
                return self._tur_hatasi_tuzak_kodu(ak, t, "'yazıdan_sayı' işlevi bir metin bekliyor, {} verildi.", None, S, C, "P_G_SIFIR")
            if isinstance(t, BelkiTur):
                ak = self._belki_ac(ak, t, "'yazıdan_sayı' işlevi bir metin bekliyor, boş verildi.", None, S, C)
            return f"p_g_yazidan_sayi_coz({ak}, {S}, {C})"

        if cagri in ("yerlesik_tekil", "yerlesik_tekilles"):
            t = turler[0]
            t_ic = belkisiz(t)
            if isinstance(t_ic, BosTur):
                raise TurCikarimHatasi(f"{cagri[9:]}() türü belirlenemeyen değerle derlemede desteklenmiyor", satir=S)
            sonuc = self._tur(e)
            r_elem = sonuc.eleman_turu if isinstance(sonuc, ListeTur) else TamTur()
            r_tag = r_elem.etiket()
            ak = self._ifade_uret(args[0])
            if not isinstance(t_ic, ListeTur):
                sablon = "'tekil' işlevi bir dizi bekliyor, {} verildi." if cagri == "yerlesik_tekil" else "'tekilleş' işlevi yalnızca dizi üzerinde çalışır, {} verildi."
                return self._tur_hatasi_tuzak_kodu(ak, t, sablon, None, S, C, f"p_liste_{r_tag}_yeni(0)")
            if isinstance(t, BelkiTur):
                bos_msg = "'tekil' işlevi bir dizi bekliyor, boş verildi." if cagri == "yerlesik_tekil" else "'tekilleş' işlevi yalnızca dizi üzerinde çalışır, boş verildi."
                ak = self._belki_ac(ak, t, bos_msg, None, S, C)
            if cagri == "yerlesik_tekil":
                ad = self._tekil_yardimcisi(t_ic.eleman_turu, r_elem)
                return f"{ad}({ak})"
            ad = self._tekil_yardimcisi(t_ic.eleman_turu, t_ic.eleman_turu)
            vl, vr = self._yeni_gecici("tk"), self._yeni_gecici("tr")
            return (
                f"({{ {t_ic.c_tur()} {vl} = ({ak}); {t_ic.c_tur()} {vr} = {ad}({vl}); "
                f"if ({vl}) {{ {vl}->elemanlar = {vr}->elemanlar; {vl}->uzunluk = {vr}->uzunluk; {vl}->kapasite = {vr}->kapasite; }} "
                f"{vl}; }})"
            )

        if cagri == "yerlesik_terslen":
            t = turler[0]
            t_ic = belkisiz(t)
            if isinstance(t_ic, BosTur):
                raise TurCikarimHatasi("terslen() türü belirlenemeyen değerle derlemede desteklenmiyor", satir=S)
            sonuc = self._tur(e)
            r_elem = sonuc.eleman_turu if isinstance(sonuc, ListeTur) else TamTur()
            ipucu = "Metin gibi değişmez türler için 'ters()' kullanabilirsin."
            ak = self._ifade_uret(args[0])
            if not isinstance(t_ic, ListeTur):
                return self._tur_hatasi_tuzak_kodu(
                    ak, t, "'terslen' işlevi yalnızca dizi üzerinde çalışır, {} verildi.", ipucu, S, C,
                    f"p_liste_{r_elem.etiket()}_yeni(0)",
                )
            if isinstance(t, BelkiTur):
                ak = self._belki_ac(ak, t, "'terslen' işlevi yalnızca dizi üzerinde çalışır, boş verildi.", ipucu, S, C)
            vl, vi, vj, vt = (self._yeni_gecici(x) for x in ("tl", "i", "j", "tmp"))
            el_c = t_ic.eleman_turu.c_tur()
            return (
                f"({{ {t_ic.c_tur()} {vl} = ({ak}); "
                f"if ({vl} && {vl}->uzunluk > 1) {{ "
                f"for (int64_t {vi} = 0, {vj} = {vl}->uzunluk - 1; {vi} < {vj}; {vi}++, {vj}--) {{ "
                f"{el_c} {vt} = {vl}->elemanlar[{vi}]; {vl}->elemanlar[{vi}] = {vl}->elemanlar[{vj}]; {vl}->elemanlar[{vj}] = {vt}; }} }} "
                f"{vl}; }})"
            )

        if cagri == "yerlesik_temizlen":
            t = turler[0]
            t_ic = belkisiz(t)
            if isinstance(t_ic, BosTur):
                raise TurCikarimHatasi("temizlen() türü belirlenemeyen değerle derlemede desteklenmiyor", satir=S)
            sonuc = self._tur(e)
            r_elem = sonuc.eleman_turu if isinstance(sonuc, ListeTur) else TamTur()
            ak = self._ifade_uret(args[0])
            if not isinstance(t_ic, (ListeTur, SozlukTur)):
                return self._tur_hatasi_tuzak_kodu(
                    ak, t, "'temizlen' işlevi yalnızca dizi veya sözlük üzerinde çalışır, {} verildi.", None, S, C,
                    f"p_liste_{r_elem.etiket()}_yeni(0)",
                )
            if isinstance(t, BelkiTur):
                ak = self._belki_ac(ak, t, "'temizlen' işlevi yalnızca dizi veya sözlük üzerinde çalışır, boş verildi.", None, S, C)
            if isinstance(t_ic, ListeTur):
                vl = self._yeni_gecici("cl")
                return f"({{ {t_ic.c_tur()} {vl} = ({ak}); if ({vl}) {vl}->uzunluk = 0; {vl}; }})"
            vs, vi = self._yeni_gecici("cs"), self._yeni_gecici("i")
            return (
                f"({{ {t_ic.c_tur()} {vs} = ({ak}); "
                f"if ({vs}) {{ if ({vs}->uzunluk > 0) {vs}->surum++; {vs}->uzunluk = 0; {vs}->girdi_sayisi = 0; "
                f"for (int64_t {vi} = 0; {vi} < {vs}->tablo_kap; {vi}++) {vs}->tablo[{vi}] = -1; }} "
                f"{vs}; }})"
            )

        if cagri == "yerlesik_siralan":
            kt = turler[0]
            kt_ic = belkisiz(kt)
            if isinstance(kt_ic, BosTur):
                raise TurCikarimHatasi("sıralan() türü belirlenemeyen değerle derlemede desteklenmiyor", satir=S)
            sonuc = self._tur(e)
            r_elem = sonuc.eleman_turu if isinstance(sonuc, ListeTur) else TamTur()
            ipucu = "Metin gibi değişmez türler için 'sırala()' kullanabilirsin."
            ogeler = [(a, self._ifade_uret(a), t) for a, t in zip(args, turler)]
            on, kodlar = self._sirala(ogeler)
            parcalar, degerler = [], []
            for kod, t in zip(kodlar, turler):
                v = self._yeni_gecici("sn")
                parcalar.append(f"{t.c_tur()} {v} = ({kod}); (void){v};")
                degerler.append((v, t))
            if not isinstance(kt_ic, ListeTur):
                tuzak = self._tur_hatasi_tuzak_kodu(
                    degerler[0][0], kt, "'sıralan' işlevi yalnızca dizi üzerinde çalışır, {} verildi.", ipucu, S, C,
                    f"p_liste_{r_elem.etiket()}_yeni(0)",
                )
                return self._sarmala(on, f"({{ {' '.join(parcalar)} {tuzak}; }})")
            ters, fn_tur, fn_kod = "false", None, None
            if len(degerler) == 2:
                v2, t2 = degerler[1]
                if isinstance(t2, MantikTur):
                    ters = v2
                elif isinstance(t2, IslevTur):
                    fn_tur, fn_kod = t2, v2
            elif len(degerler) == 3:
                v2, t2 = degerler[1]
                v3, t3 = degerler[2]
                if isinstance(t2, MantikTur) and isinstance(t3, BosDegerTur):
                    ters = v2
                else:
                    if isinstance(t2, IslevTur):
                        fn_tur, fn_kod = t2, v2
                    ters = self._dogruluk(v3, t3)
            kol = degerler[0][0]
            if isinstance(kt, BelkiTur):
                kol = self._belki_ac(kol, kt, "'sıralan' işlevi yalnızca dizi üzerinde çalışır, boş verildi.", ipucu, S, C)
            kaynak_t = kt_ic.eleman_turu
            anahtar_t = fn_tur.donus_turu if fn_tur is not None else kaynak_t
            ad = self._sirala_yardimcisi(kaynak_t, kaynak_t, fn_tur, anahtar_t)
            vl, vr = self._yeni_gecici("sl"), self._yeni_gecici("sr")
            cagri_args = [vl] + ([fn_kod] if fn_tur is not None else []) + [ters, str(S), str(C)]
            parcalar.append(f"{kt_ic.c_tur()} {vl} = ({kol});")
            parcalar.append(f"{kt_ic.c_tur()} {vr} = {ad}({', '.join(cagri_args)});")
            parcalar.append(f"if ({vl}) {{ {vl}->elemanlar = {vr}->elemanlar; {vl}->uzunluk = {vr}->uzunluk; {vl}->kapasite = {vr}->kapasite; }}")
            return self._sarmala(on, f"({{ {' '.join(parcalar)} {vl}; }})")

        if cagri in ("yerlesik_dosya_oku", "yerlesik_dosya_yaz", "yerlesik_dosya_ekle", "yerlesik_dosya_var_mi", "yerlesik_dosya_sil"):
            yt = turler[0]
            yt_ic = belkisiz(yt)
            if isinstance(yt_ic, BosTur):
                raise TurCikarimHatasi(f"{cagri[9:]}() türü belirlenemeyen değerle derlemede desteklenmiyor", satir=S)
            if cagri == "yerlesik_dosya_var_mi":
                ak = self._ifade_uret(args[0])
                if isinstance(yt, MetinTur):
                    self.ek_yardimcilar.setdefault("dosya", C_DOSYA)
                    return f"p_egitim_dosya_var_mi({ak})"
                if isinstance(yt, BelkiTur) and isinstance(yt.ic_tur, MetinTur):
                    self.ek_yardimcilar.setdefault("dosya", C_DOSYA)
                    vb = self._yeni_gecici("dv")
                    return f"({{ {yt.c_tur()} {vb} = ({ak}); {vb}.var_mi && p_egitim_dosya_var_mi({vb}.deger); }})"
                return f"({{ (void)({ak}); false; }})"
            self.ek_yardimcilar.setdefault("dosya", C_DOSYA)
            if cagri == "yerlesik_dosya_oku":
                ak = self._ifade_uret(args[0])
                bos_msg = "Dosya yolu bir metin olmalıdır, boş verildi."
                if isinstance(yt, BosDegerTur):
                    return f'({{ (void)({ak}); p_egitim_tuzak("Çalışma Zamanı Hatası", "{bos_msg}", {S}, {C}, NULL); ""; }})'
                if isinstance(yt, BelkiTur):
                    ak = self._belki_ac(ak, yt, bos_msg, None, S, C)
                return f"p_egitim_dosya_oku({ak}, {S}, {C})"
            if cagri == "yerlesik_dosya_sil":
                ak = self._ifade_uret(args[0])
                bos_msg = "Dosya yolu bir metin olmalıdır."
                if isinstance(yt, BosDegerTur):
                    return f'({{ (void)({ak}); p_egitim_tuzak("Çalışma Zamanı Hatası", "{bos_msg}", {S}, {C}, NULL); false; }})'
                if isinstance(yt, BelkiTur):
                    ak = self._belki_ac(ak, yt, bos_msg, None, S, C)
                return f"p_egitim_dosya_sil({ak}, {S}, {C})"
            # dosya_yaz / dosya_ekle
            it = turler[1]
            ogeler = [(args[0], self._ifade_uret(args[0]), yt), (args[1], self._ifade_uret(args[1]), it)]
            on, kodlar = self._sirala(ogeler)
            v0, v1 = self._yeni_gecici("dy"), self._yeni_gecici("di")
            ekle_c = "true" if cagri == "yerlesik_dosya_ekle" else "false"
            bos_msg = "Dosya yolu bir metin olmalıdır."
            parcalar = [f"{yt.c_tur()} {v0} = ({kodlar[0]});", f"{it.c_tur()} {v1} = ({kodlar[1]});"]
            if isinstance(yt, BosDegerTur):
                parcalar.append(f'(void){v0}; (void){v1}; p_egitim_tuzak("Çalışma Zamanı Hatası", "{bos_msg}", {S}, {C}, NULL);')
                return self._sarmala(on, f"({{ {' '.join(parcalar)} false; }})")
            if isinstance(yt, BelkiTur):
                parcalar.append(f'if (!{v0}.var_mi) p_egitim_tuzak("Çalışma Zamanı Hatası", "{bos_msg}", {S}, {C}, NULL);')
                yol_c = f"{v0}.deger"
            else:
                yol_c = v0
            ic_c = self._metne_kodu(v1, it)
            return self._sarmala(on, f"({{ {' '.join(parcalar)} p_egitim_dosya_yaz({yol_c}, {ic_c}, {ekle_c}, {S}, {C}); }})")

        # Sistem yerleşikleri: ikili dosya, klasör, bilgi, kopyala/taşı, süreç, dış komut
        if cagri == "yerlesik_dosya_bayt_oku":
            yt = turler[0]
            yt_ic = belkisiz(yt)
            if isinstance(yt_ic, BosTur):
                raise TurCikarimHatasi("dosya_bayt_oku() türü belirlenemeyen değerle derlemede desteklenmiyor", satir=S)
            self.ek_yardimcilar.setdefault("dosya", C_DOSYA)
            self.ek_yardimcilar.setdefault("dosya_ikili", C_DOSYA_IKILI)
            ak = self._ifade_uret(args[0])
            bos_msg = "Dosya yolu bir metin olmalıdır, boş verildi."
            if isinstance(yt, BosDegerTur):
                return f'({{ (void)({ak}); p_egitim_tuzak("Çalışma Zamanı Hatası", "{bos_msg}", {S}, {C}, NULL); p_liste_tam_yeni(0); }})'
            if isinstance(yt, BelkiTur):
                ak = self._belki_ac(ak, yt, bos_msg, None, S, C)
            sonuc = self._tur(e)
            r_elem = sonuc.eleman_turu if isinstance(sonuc, ListeTur) else TamTur()
            if isinstance(r_elem, (TamTur, BosTur)):
                return f"p_egitim_dosya_bayt_oku({ak}, {S}, {C})"
            vl, vr, vi = (self._yeni_gecici(x) for x in ("bl", "br", "i"))
            r_tag = r_elem.etiket()
            el_c = self._donustur(f"{vl}->elemanlar[{vi}]", TamTur(), r_elem)
            return (
                f"({{ p_liste_tam *{vl} = p_egitim_dosya_bayt_oku({ak}, {S}, {C}); "
                f"p_liste_{r_tag} *{vr} = p_liste_{r_tag}_yeni({vl}->uzunluk > 0 ? {vl}->uzunluk : 1); "
                f"for (int64_t {vi} = 0; {vi} < {vl}->uzunluk; {vi}++) p_liste_{r_tag}_ekle({vr}, {el_c}); {vr}; }})"
            )

        if cagri in ("yerlesik_dosya_bayt_yaz", "yerlesik_bayttan_metin"):
            self.ek_yardimcilar.setdefault("dosya", C_DOSYA)
            self.ek_yardimcilar.setdefault("dosya_ikili", C_DOSYA_IKILI)
            yaz_mi = (cagri == "yerlesik_dosya_bayt_yaz")
            ad_tr = "dosya_bayt_yaz" if yaz_mi else "bayttan_metin"
            ogeler = [(a, self._ifade_uret(a), t) for a, t in zip(args, turler)]
            on, kodlar = self._sirala(ogeler)
            parcalar = []
            if yaz_mi:
                yt, bt = turler[0], turler[1]
                vy, vb = self._yeni_gecici("by"), self._yeni_gecici("bl")
                parcalar.append(f"{yt.c_tur()} {vy} = ({kodlar[0]});")
                parcalar.append(f"{bt.c_tur()} {vb} = ({kodlar[1]});")
                if isinstance(yt, BosDegerTur):
                    parcalar.append(f'(void){vy}; (void){vb}; p_egitim_tuzak("Çalışma Zamanı Hatası", "Dosya yolu bir metin olmalıdır.", {S}, {C}, NULL);')
                    return self._sarmala(on, f"({{ {' '.join(parcalar)} false; }})")
                if isinstance(yt, BelkiTur):
                    parcalar.append(f'if (!{vy}.var_mi) p_egitim_tuzak("Çalışma Zamanı Hatası", "Dosya yolu bir metin olmalıdır.", {S}, {C}, NULL);')
                    yol_c = f"{vy}.deger"
                else:
                    yol_c = vy
            else:
                bt = turler[0]
                vb = self._yeni_gecici("bl")
                parcalar.append(f"{bt.c_tur()} {vb} = ({kodlar[0]});")
                yol_c = None
            bt_ic = belkisiz(bt)
            bos_l_msg = f"'{ad_tr}' bayt listesi bekliyor, boş verildi."
            bos_ret = "false" if yaz_mi else '""'
            if isinstance(bt, BosDegerTur):
                parcalar.append(f'(void){vb}; p_egitim_tuzak("Çalışma Zamanı Hatası", "{c_egitim_metin_kacir(bos_l_msg)}", {S}, {C}, NULL);')
                return self._sarmala(on, f"({{ {' '.join(parcalar)} {bos_ret}; }})")
            if isinstance(bt, BelkiTur):
                parcalar.append(f'if (!{vb}.var_mi) p_egitim_tuzak("Çalışma Zamanı Hatası", "{c_egitim_metin_kacir(bos_l_msg)}", {S}, {C}, NULL);')
                liste_c = f"{vb}.deger"
            else:
                liste_c = vb
            if isinstance(bt_ic, BosTur):
                raise TurCikarimHatasi(f"{ad_tr}() türü belirlenemeyen değerle derlemede desteklenmiyor", satir=S)
            el_t = bt_ic.eleman_turu
            if isinstance(el_t, (TamTur, BosTur)):
                if yaz_mi:
                    return self._sarmala(on, f"({{ {' '.join(parcalar)} p_egitim_dosya_bayt_yaz({yol_c}, {liste_c}, {S}, {C}); }})")
                return self._sarmala(on, f"({{ {' '.join(parcalar)} p_egitim_bayttan_metin({liste_c}, {S}, {C}); }})")
            # GercekTur / BelkiTur öğeli liste
            vn, vbuf, vi, vv = (self._yeni_gecici(x) for x in ("bn", "bb", "i", "bv"))
            parcalar.append(f"int64_t {vn} = {liste_c} ? {liste_c}->uzunluk : 0;")
            parcalar.append(f"unsigned char *{vbuf} = (unsigned char*)p_egitim_arena_alloc_atomik((size_t){vn} + 1);")
            parcalar.append(f"for (int64_t {vi} = 0; {vi} < {vn}; {vi}++) {{")
            el_k = f"{liste_c}->elemanlar[{vi}]"
            if isinstance(el_t, BelkiTur):
                parcalar.append(f'if (!{el_k}.var_mi) p_egitim_tuzak("Çalışma Zamanı Hatası", "Bayt değeri 0 ile 255 arasında bir tam sayı olmalıdır.", {S}, {C}, NULL);')
                el_k = f"{el_k}.deger"
                el_ic = el_t.ic_tur
            else:
                el_ic = el_t
            if isinstance(el_ic, GercekTur):
                parcalar.append(f'if (!p_g_tam_mi({el_k})) p_egitim_tuzak("Çalışma Zamanı Hatası", "Bayt değeri 0 ile 255 arasında bir tam sayı olmalıdır.", {S}, {C}, NULL);')
                parcalar.append(f"int64_t {vv} = p_g_tam_yap({el_k}, \"Bayt değeri 0 ile 255 arasında bir tam sayı olmalıdır.\", {S}, {C});")
            else:
                parcalar.append(f"int64_t {vv} = {el_k};")
            parcalar.append(f'if ({vv} < 0 || {vv} > 255) p_egitim_tuzak("Çalışma Zamanı Hatası", "Bayt değeri 0 ile 255 arasında bir tam sayı olmalıdır.", {S}, {C}, NULL);')
            parcalar.append(f"{vbuf}[{vi}] = (unsigned char){vv}; }} {vbuf}[{vn}] = 0;")
            son_c = f"p_egitim_dosya_bayt_yaz_ham({yol_c}, {vbuf}, (size_t){vn}, {S}, {C})" if yaz_mi else f"p_egitim_bayttan_metin_ham({vbuf}, (size_t){vn}, {S}, {C})"
            return self._sarmala(on, f"({{ {' '.join(parcalar)} {son_c}; }})")

        if cagri in ("yerlesik_klasor_listele", "yerlesik_klasor_olustur"):
            self.ek_yardimcilar.setdefault("dosya", C_DOSYA)
            self.ek_yardimcilar.setdefault("klasor", C_KLASOR)
            listele_mi = (cagri == "yerlesik_klasor_listele")
            if not args:
                return f'p_egitim_klasor_listele(".", {S}, {C})'
            yt = turler[0]
            yt_ic = belkisiz(yt)
            if isinstance(yt_ic, BosTur):
                raise TurCikarimHatasi(f"{cagri[9:]}() türü belirlenemeyen değerle derlemede desteklenmiyor", satir=S)
            ak = self._ifade_uret(args[0])
            bos_msg = "Klasör yolu bir metin olmalıdır."
            if isinstance(yt, BosDegerTur):
                bos_r = "p_liste_metin_yeni(0)" if listele_mi else "false"
                return f'({{ (void)({ak}); p_egitim_tuzak("Çalışma Zamanı Hatası", "{bos_msg}", {S}, {C}, NULL); {bos_r}; }})'
            if isinstance(yt, BelkiTur):
                ak = self._belki_ac(ak, yt, bos_msg, None, S, C)
            if listele_mi:
                return f"p_egitim_klasor_listele({ak}, {S}, {C})"
            return f"p_egitim_klasor_olustur({ak}, {S}, {C})"

        if cagri == "yerlesik_dosya_bilgisi":
            yt = turler[0]
            yt_ic = belkisiz(yt)
            if isinstance(yt_ic, BosTur):
                raise TurCikarimHatasi("dosya_bilgisi() türü belirlenemeyen değerle derlemede desteklenmiyor", satir=S)
            self.ek_yardimcilar.setdefault("dosya", C_DOSYA)
            self.ek_yardimcilar.setdefault(
                "dosya_bilgisi",
                C_DOSYA_BILGISI_ONDALIK if self.ondalik else C_DOSYA_BILGISI_DOUBLE,
            )
            ak = self._ifade_uret(args[0])
            bos_msg = "Dosya yolu bir metin olmalıdır."
            if isinstance(yt, BosDegerTur):
                return f'({{ (void)({ak}); p_egitim_tuzak("Çalışma Zamanı Hatası", "{bos_msg}", {S}, {C}, NULL); (p_kayit_dosya_bilgisi*)NULL; }})'
            if isinstance(yt, BelkiTur):
                ak = self._belki_ac(ak, yt, bos_msg, None, S, C)
            return f"p_egitim_dosya_bilgisi({ak}, {S}, {C})"

        if cagri in ("yerlesik_dosya_kopyala", "yerlesik_dosya_tasi"):
            self.ek_yardimcilar.setdefault("dosya", C_DOSYA)
            self.ek_yardimcilar.setdefault("klasor", C_KLASOR)
            ogeler = [(args[0], self._ifade_uret(args[0]), turler[0]), (args[1], self._ifade_uret(args[1]), turler[1])]
            on, kodlar = self._sirala(ogeler)
            v0, v1 = self._yeni_gecici("dk"), self._yeni_gecici("dh")
            parcalar = [f"{turler[0].c_tur()} {v0} = ({kodlar[0]});", f"{turler[1].c_tur()} {v1} = ({kodlar[1]});"]
            bos_msg = "Dosya yolu bir metin olmalıdır."
            c_yollar = []
            for v, t in ((v0, turler[0]), (v1, turler[1])):
                if isinstance(t, BosDegerTur):
                    parcalar.append(f'(void){v0}; (void){v1}; p_egitim_tuzak("Çalışma Zamanı Hatası", "{bos_msg}", {S}, {C}, NULL);')
                    return self._sarmala(on, f"({{ {' '.join(parcalar)} false; }})")
                if isinstance(t, BelkiTur):
                    parcalar.append(f'if (!{v}.var_mi) p_egitim_tuzak("Çalışma Zamanı Hatası", "{bos_msg}", {S}, {C}, NULL);')
                    c_yollar.append(f"{v}.deger")
                else:
                    c_yollar.append(v)
            fn = "p_egitim_dosya_kopyala" if cagri == "yerlesik_dosya_kopyala" else "p_egitim_dosya_tasi"
            return self._sarmala(on, f"({{ {' '.join(parcalar)} {fn}({c_yollar[0]}, {c_yollar[1]}, {S}, {C}); }})")

        if cagri == "yerlesik_argumanlar":
            self.ek_yardimcilar.setdefault("surec", C_SUREC)
            return "p_egitim_argumanlar()"

        if cagri == "yerlesik_ortam_al":
            self.ek_yardimcilar.setdefault("surec", C_SUREC)
            sonuc_t = self._tur(e)
            ogeler = [(a, self._ifade_uret(a), t) for a, t in zip(args, turler)]
            on, kodlar = self._sirala(ogeler)
            t0 = turler[0]
            va = self._yeni_gecici("oa")
            parcalar = [f"{t0.c_tur()} {va} = ({kodlar[0]});"]
            if len(args) == 2:
                tv = turler[1]
                vv = self._yeni_gecici("ov")
                parcalar.append(f"{tv.c_tur()} {vv} = ({kodlar[1]});")
                vars_sonuc = self._donustur(vv, tv, sonuc_t)
            else:
                vars_sonuc = self._donustur("((uint8_t)0)", BosDegerTur(), sonuc_t)
            bos_msg = "'ortam_al' ortam değişkeni adı olarak metin bekler, boş verildi."
            if isinstance(t0, BosDegerTur):
                parcalar.append(f'(void){va}; p_egitim_tuzak("Çalışma Zamanı Hatası", "{c_egitim_metin_kacir(bos_msg)}", {S}, {C}, NULL);')
                return self._sarmala(on, f"({{ {' '.join(parcalar)} ({sonuc_t.c_tur()}){self._ilk_deger(sonuc_t)}; }})")
            if isinstance(t0, BelkiTur):
                parcalar.append(f'if (!{va}.var_mi) p_egitim_tuzak("Çalışma Zamanı Hatası", "{c_egitim_metin_kacir(bos_msg)}", {S}, {C}, NULL);')
                ad_c = f"{va}.deger"
            else:
                ad_c = va
            vr = self._yeni_gecici("or")
            parcalar.append(f"const char *{vr} = p_egitim_ortam_al_ham({ad_c});")
            bul_sonuc = self._donustur(vr, MetinTur(), sonuc_t)
            return self._sarmala(on, f"({{ {' '.join(parcalar)} {vr} ? ({bul_sonuc}) : ({vars_sonuc}); }})")

        if cagri == "yerlesik_cikis":
            self.ek_yardimcilar.setdefault("surec", C_SUREC)
            if not args:
                return "({ p_egitim_cikis(0LL); ((uint8_t)0); })"
            kk = self._tam_kodu(args[0], "'çıkış' kodu bir tam sayı olmalıdır.", e, bos_mesaj="'çıkış' kodu bir tam sayı olmalıdır.")
            return f"({{ p_egitim_cikis({kk}); ((uint8_t)0); }})"

        if cagri == "yerlesik_komut_calistir":
            self.ek_yardimcilar.setdefault("dosya", C_DOSYA)
            self.ek_yardimcilar.setdefault("komut", C_KOMUT)
            ogeler = [(a, self._ifade_uret(a), t) for a, t in zip(args, turler)]
            on, kodlar = self._sirala(ogeler)
            kt = turler[0]
            vk = self._yeni_gecici("km")
            parcalar = [f"{kt.c_tur()} {vk} = ({kodlar[0]});"]
            if len(args) == 2:
                zt = turler[1]
                vz = self._yeni_gecici("kz")
                parcalar.append(f"{zt.c_tur()} {vz} = ({kodlar[1]});")
            else:
                zt, vz = BosDegerTur(), None
            bos_k_msg = "'komut_çalıştır' argüman listesi bekliyor, boş verildi."
            if isinstance(kt, BosDegerTur):
                parcalar.append(f'(void){vk}; p_egitim_tuzak("Çalışma Zamanı Hatası", "{c_egitim_metin_kacir(bos_k_msg)}", {S}, {C}, NULL);')
                return self._sarmala(on, f"({{ {' '.join(parcalar)} (p_kayit_komut_sonucu*)NULL; }})")
            if isinstance(kt, BelkiTur):
                parcalar.append(f'if (!{vk}.var_mi) p_egitim_tuzak("Çalışma Zamanı Hatası", "{c_egitim_metin_kacir(bos_k_msg)}", {S}, {C}, NULL);')
                kl_c = f"{vk}.deger"
            else:
                kl_c = vk
            kt_ic = belkisiz(kt)
            if isinstance(kt_ic, ListeTur) and isinstance(kt_ic.eleman_turu, BosTur):
                parcalar.append(f'if (!{kl_c} || {kl_c}->uzunluk == 0) p_egitim_tuzak("Çalışma Zamanı Hatası", "\'komut_çalıştır\' boş komut listesiyle çağrılamaz.", {S}, {C}, NULL);')
                kl_metin = "p_liste_metin_yeni(0)"
            elif isinstance(kt_ic, ListeTur) and isinstance(kt_ic.eleman_turu, BelkiTur):
                vml, vi = self._yeni_gecici("kml"), self._yeni_gecici("i")
                parcalar.append(f"p_liste_metin *{vml} = p_liste_metin_yeni({kl_c} ? {kl_c}->uzunluk : 1);")
                parcalar.append(f"for (int64_t {vi} = 0; {kl_c} && {vi} < {kl_c}->uzunluk; {vi}++) {{")
                parcalar.append(f'if (!{kl_c}->elemanlar[{vi}].var_mi) p_egitim_tuzak("Çalışma Zamanı Hatası", "\'komut_çalıştır\' komut listesindeki her öğe metin olmalıdır.", {S}, {C}, NULL);')
                parcalar.append(f"p_liste_metin_ekle({vml}, {kl_c}->elemanlar[{vi}].deger); }}")
                kl_metin = vml
            else:
                kl_metin = kl_c
            if vz is None or isinstance(zt, BosDegerTur):
                if vz is not None:
                    parcalar.append(f"(void){vz};")
                za_var_c, za_sn_c, za_met_c = "false", "0.0", '""'
            elif isinstance(zt, BelkiTur):
                z_ic = zt.ic_tur
                za_var_c = f"{vz}.var_mi"
                if isinstance(z_ic, GercekTur):
                    za_sn_c = f"({vz}.var_mi ? p_g_double({vz}.deger) : 0.0)"
                    za_met_c = f'({vz}.var_mi ? p_egitim_metin_donustur_gercek({vz}.deger) : "")'
                elif isinstance(z_ic, KesirTur):
                    za_sn_c = f"({vz}.var_mi ? p_g_double(p_g_kesirden({vz}.deger, {S}, {C})) : 0.0)"
                    za_met_c = f'({vz}.var_mi ? p_egitim_metin_donustur_kesir({vz}.deger) : "")'
                else:
                    za_sn_c = f"({vz}.var_mi ? (double)({vz}.deger) : 0.0)"
                    za_met_c = f'({vz}.var_mi ? p_egitim_metin_donustur_tam({vz}.deger) : "")'
            else:
                za_var_c = "true"
                if isinstance(zt, GercekTur):
                    za_sn_c = f"p_g_double({vz})"
                    za_met_c = f"p_egitim_metin_donustur_gercek({vz})"
                elif isinstance(zt, KesirTur):
                    za_sn_c = f"p_g_double(p_g_kesirden({vz}, {S}, {C}))"
                    za_met_c = f"p_egitim_metin_donustur_kesir({vz})"
                else:
                    za_sn_c = f"(double)({vz})"
                    za_met_c = f"p_egitim_metin_donustur_tam({vz})"
            return self._sarmala(on, f"({{ {' '.join(parcalar)} p_egitim_komut_calistir({kl_metin}, {za_var_c}, {za_sn_c}, {za_met_c}, {S}, {C}); }})")

        return None

    @classmethod
    def _derin_kopya_gerekli_mi(cls, tur):
        if isinstance(tur, (ListeTur, KumeTur, SozlukTur, KayitSozlukTur, KalipTur)):
            return True
        if isinstance(tur, BelkiTur):
            return cls._derin_kopya_gerekli_mi(tur.ic_tur)
        return False

    def _kopya_ifade(self, kod, kaynak_t, hedef_t, memo_expr):
        if not self._derin_kopya_gerekli_mi(kaynak_t):
            return self._donustur(kod, kaynak_t, hedef_t)
        fn_ad = self._kopya_yardimcisi(kaynak_t, hedef_t)
        return f"{fn_ad}({kod}, {memo_expr})"

    def _kopya_yardimcisi(self, kaynak_t, hedef_t):
        """Liste, sözlük, kalıp ve bunları saran belki türleri için memo tablolı derin kopya C yardımcısı."""
        s_eff = TamTur() if isinstance(kaynak_t, BosTur) else kaynak_t
        r_eff = TamTur() if isinstance(hedef_t, BosTur) else hedef_t
        s_tag, r_tag = s_eff.etiket(), r_eff.etiket()
        ad = f"p_kopya_{s_tag}__{r_tag}"
        if ad in self.ek_yardimcilar:
            return ad
        self.ek_yardimcilar.setdefault("kopya_memo", C_KOPYA_MEMO)
        # Öz-yinelemeli ve karşılıklı kalıp döngüleri için önce yer ayırt ve ön bildirim kaydet
        self.ek_yardimcilar[ad] = ""
        s_c, r_c = s_eff.c_tur(), r_eff.c_tur()
        self.kopya_prototipleri.append(f"static {r_c} {ad}({s_c} v, p_kopya_memo *memo);")

        if isinstance(s_eff, BelkiTur):
            if isinstance(r_eff, BelkiTur):
                ic_kopya = self._kopya_ifade("v.deger", s_eff.ic_tur, r_eff.ic_tur, "memo")
                d_tag = r_eff.ic_tur.etiket()
                self.ek_yardimcilar[ad] = (
                    f"static {r_c} {ad}({s_c} v, p_kopya_memo *memo) {{\n"
                    f"    if (!v.var_mi) return ((p_belki_{d_tag}){{ .var_mi = false }});\n"
                    f"    return ((p_belki_{d_tag}){{ .var_mi = true, .deger = {ic_kopya} }});\n"
                    f"}}"
                )
            else:
                ic_kopya = self._kopya_ifade("v.deger", s_eff.ic_tur, r_eff, "memo")
                self.ek_yardimcilar[ad] = (
                    f"static {r_c} {ad}({s_c} v, p_kopya_memo *memo) {{\n"
                    f"    if (!v.var_mi) return ({r_c}){self._ilk_deger(r_eff)};\n"
                    f"    return {ic_kopya};\n"
                    f"}}"
                )
            return ad

        if isinstance(s_eff, KumeTur):
            s_el = TamTur() if isinstance(s_eff.eleman_turu, BosTur) else s_eff.eleman_turu
            r_kume = r_eff.ic_tur if isinstance(r_eff, BelkiTur) else r_eff
            r_el = TamTur() if isinstance(r_kume.eleman_turu, BosTur) else r_kume.eleman_turu
            rk_tag = r_kume.etiket()
            oge = self._donustur("v->girdiler[i].oge", s_el, r_el)
            self.ek_yardimcilar[ad] = (
                f"static {r_c} {ad}({s_c} v, p_kopya_memo *memo) {{\n"
                f"    if (!v) return {self._donustur('NULL', r_kume, r_eff)};\n"
                f"    void *var = p_kopya_memo_bul(memo, v);\n"
                f"    if (var) return {self._donustur(f'(p_{rk_tag}*)var', r_kume, r_eff)};\n"
                f"    p_{rk_tag} *r = p_{rk_tag}_yeni(v->uzunluk);\n"
                f"    p_kopya_memo_ekle(memo, v, r);\n"
                f"    for (int64_t i = 0; i < v->girdi_sayisi; i++) if (v->girdiler[i].dolu) p_{rk_tag}_ekle(r, {oge});\n"
                f"    return {self._donustur('r', r_kume, r_eff)};\n"
                f"}}"
            )
            return ad

        if isinstance(s_eff, ListeTur):
            s_el = TamTur() if isinstance(s_eff.eleman_turu, BosTur) else s_eff.eleman_turu
            r_list = r_eff.ic_tur if isinstance(r_eff, BelkiTur) else r_eff
            r_el = TamTur() if isinstance(r_list.eleman_turu, BosTur) else r_list.eleman_turu
            rl_tag = r_el.etiket()
            el_kopya = self._kopya_ifade("v->elemanlar[i]", s_el, r_el, "memo")
            donus_r = self._donustur("r", r_list, r_eff)
            donus_bos = self._donustur("NULL", r_list, r_eff)
            donus_var = self._donustur(f"(p_liste_{rl_tag}*)var", r_list, r_eff)
            self.ek_yardimcilar[ad] = (
                f"static {r_c} {ad}({s_c} v, p_kopya_memo *memo) {{\n"
                f"    if (!v) return {donus_bos};\n"
                f"    void *var = p_kopya_memo_bul(memo, v);\n"
                f"    if (var) return {donus_var};\n"
                f"    p_liste_{rl_tag} *r = p_liste_{rl_tag}_yeni(v->uzunluk > 0 ? v->uzunluk : 1);\n"
                f"    p_kopya_memo_ekle(memo, v, r);\n"
                f"    for (int64_t i = 0; i < v->uzunluk; i++) {{\n"
                f"        p_liste_{rl_tag}_ekle(r, {el_kopya});\n"
                f"    }}\n"
                f"    return {donus_r};\n"
                f"}}"
            )
            return ad

        if isinstance(s_eff, SozlukTur):
            s_a = TamTur() if isinstance(s_eff.anahtar_turu, BosTur) else s_eff.anahtar_turu
            s_d = TamTur() if isinstance(s_eff.deger_turu, BosTur) else s_eff.deger_turu
            r_soz = r_eff.ic_tur if isinstance(r_eff, BelkiTur) else r_eff
            r_a = TamTur() if isinstance(r_soz.anahtar_turu, BosTur) else r_soz.anahtar_turu
            r_d = TamTur() if isinstance(r_soz.deger_turu, BosTur) else r_soz.deger_turu
            rs_tag = r_soz.etiket()
            k_kopya = self._kopya_ifade("v->girdiler[i].anahtar", s_a, r_a, "memo")
            v_kopya = self._kopya_ifade("v->girdiler[i].deger", s_d, r_d, "memo")
            donus_r = self._donustur("r", r_soz, r_eff)
            donus_bos = self._donustur("NULL", r_soz, r_eff)
            donus_var = self._donustur(f"(p_{rs_tag}*)var", r_soz, r_eff)
            self.ek_yardimcilar[ad] = (
                f"static {r_c} {ad}({s_c} v, p_kopya_memo *memo) {{\n"
                f"    if (!v) return {donus_bos};\n"
                f"    void *var = p_kopya_memo_bul(memo, v);\n"
                f"    if (var) return {donus_var};\n"
                f"    p_{rs_tag} *r = p_{rs_tag}_yeni(v->uzunluk > 0 ? v->uzunluk : 8);\n"
                f"    p_kopya_memo_ekle(memo, v, r);\n"
                f"    for (int64_t i = 0; i < v->girdi_sayisi; i++) {{\n"
                f"        if (!v->girdiler[i].dolu) continue;\n"
                f"        p_{rs_tag}_yaz(r, {k_kopya}, {v_kopya});\n"
                f"    }}\n"
                f"    return {donus_r};\n"
                f"}}"
            )
            return ad

        if isinstance(s_eff, KayitSozlukTur):
            k_tag = s_eff.etiket()
            r_kay = r_eff.ic_tur if isinstance(r_eff, BelkiTur) else r_eff
            donus_r = self._donustur("r", r_kay, r_eff)
            donus_bos = self._donustur("NULL", r_kay, r_eff)
            self.ek_yardimcilar[ad] = (
                f"static {r_c} {ad}({s_c} v, p_kopya_memo *memo) {{\n"
                f"    (void)memo;\n"
                f"    if (!v) return {donus_bos};\n"
                f"    p_{k_tag} *r = p_{k_tag}_kopya(v);\n"
                f"    return {donus_r};\n"
                f"}}"
            )
            return ad

        # KalipTur
        kb = self.tc.kalip_bilgileri[s_eff.ad]
        k_tag = s_eff.etiket()
        k_ad = f"p_{k_tag}"
        ops = set(kb.kurucu_alan_adlari)
        r_kal = r_eff.ic_tur if isinstance(r_eff, BelkiTur) else r_eff
        donus_r = self._donustur("r", r_kal, r_eff)
        donus_bos = self._donustur("NULL", r_kal, r_eff)
        donus_var = self._donustur(f"({k_ad}*)var", r_kal, r_eff)
        satirlar = [
            f"static {r_c} {ad}({s_c} v, p_kopya_memo *memo) {{",
            f"    if (!v) return {donus_bos};",
            "    void *var = p_kopya_memo_bul(memo, v);",
            f"    if (var) return {donus_var};",
            f"    {k_ad} *r = ({k_ad}*)p_egitim_arena_alloc(sizeof({k_ad}));",
            "    memset(r, 0, sizeof(*r));",
            "    p_kopya_memo_ekle(memo, v, r);",
        ]
        for alan in kb.tum_alan_adlari:
            c_a = c_ad_parcasi(alan)
            ft = kb.alan_turleri[alan]
            f_kopya = self._kopya_ifade(f"v->a_{c_a}", ft, ft, "memo")
            if alan in ops:
                satirlar.append(f"    r->var_{c_a} = v->var_{c_a};")
                satirlar.append(f"    if (v->var_{c_a}) r->a_{c_a} = {f_kopya};")
            else:
                satirlar.append(f"    r->a_{c_a} = {f_kopya};")
        satirlar.append(f"    return {donus_r};")
        satirlar.append("}")
        self.ek_yardimcilar[ad] = "\n".join(satirlar)
        return ad

    def _asama41_cagri(self, cagri, e, args, turler):
        """Aşama 4.1 yerleşikleri: metin kodlama, trigonometri, yakın_mı, kes_*, bit_*, zaman/bekle, kopya/say/grupla."""
        S, C = e.satir, e.sutun

        # 1. Metin kodlama: bayt_sayısı, baytlar, karakter_sayısı, karakterler
        if cagri in ("yerlesik_bayt_sayisi", "yerlesik_baytlar", "yerlesik_karakter_sayisi", "yerlesik_karakterler"):
            ad_tr = {
                "yerlesik_bayt_sayisi": "bayt_sayısı",
                "yerlesik_baytlar": "baytlar",
                "yerlesik_karakter_sayisi": "karakter_sayısı",
                "yerlesik_karakterler": "karakterler",
            }[cagri]
            ipucu = f"'{ad_tr}(metin)' şeklinde kullan."
            t = turler[0]
            t_ic = belkisiz(t)
            if isinstance(t_ic, BosTur):
                raise TurCikarimHatasi(f"{ad_tr}() türü belirlenemeyen değerle derlemede desteklenmiyor", satir=S)
            ak = self._ifade_uret(args[0])
            if cagri in ("yerlesik_bayt_sayisi", "yerlesik_karakter_sayisi"):
                if not isinstance(t_ic, MetinTur):
                    return self._tur_hatasi_tuzak_kodu(ak, t, f"'{ad_tr}' bir metin bekliyor, {{}} verildi.", ipucu, S, C, "0LL")
                if isinstance(t, BelkiTur):
                    ak = self._belki_ac(ak, t, f"'{ad_tr}' bir metin bekliyor, boş verildi.", ipucu, S, C)
                if cagri == "yerlesik_bayt_sayisi":
                    vs = self._yeni_gecici("bs")
                    return f"({{ const char *{vs} = ({ak}); (int64_t)strlen({vs} ? {vs} : \"\"); }})"
                return f"p_egitim_metin_uzunluk({ak})"
            sonuc = self._tur(e)
            r_elem = sonuc.eleman_turu if isinstance(sonuc, ListeTur) else (TamTur() if cagri == "yerlesik_baytlar" else MetinTur())
            r_tag = r_elem.etiket()
            if not isinstance(t_ic, MetinTur):
                return self._tur_hatasi_tuzak_kodu(
                    ak, t, f"'{ad_tr}' bir metin bekliyor, {{}} verildi.", ipucu, S, C, f"p_liste_{r_tag}_yeni(0)"
                )
            if isinstance(t, BelkiTur):
                ak = self._belki_ac(ak, t, f"'{ad_tr}' bir metin bekliyor, boş verildi.", ipucu, S, C)
            if cagri == "yerlesik_baytlar":
                vs, vn, vr, vi = (self._yeni_gecici(x) for x in ("bm", "bn", "br", "i"))
                el_c = self._donustur(f"(int64_t)(unsigned char){vs}[{vi}]", TamTur(), r_elem)
                return (
                    f"({{ const char *{vs} = ({ak}); if (!{vs}) {vs} = \"\"; size_t {vn} = strlen({vs}); "
                    f"p_liste_{r_tag} *{vr} = p_liste_{r_tag}_yeni((int64_t){vn} + 1); "
                    f"for (size_t {vi} = 0; {vi} < {vn}; {vi}++) p_liste_{r_tag}_ekle({vr}, {el_c}); {vr}; }})"
                )
            # karakterler
            self.ek_yardimcilar.setdefault("metin_harfleri", C_METIN_HARFLERI)
            if isinstance(r_elem, MetinTur):
                return f"p_egitim_metin_harfleri({ak})"
            vh, vr, vi = (self._yeni_gecici(x) for x in ("kh", "kr", "i"))
            el_c = self._donustur(f"{vh}->elemanlar[{vi}]", MetinTur(), r_elem)
            return (
                f"({{ p_liste_metin *{vh} = p_egitim_metin_harfleri({ak}); "
                f"p_liste_{r_tag} *{vr} = p_liste_{r_tag}_yeni({vh}->uzunluk + 1); "
                f"for (int64_t {vi} = 0; {vi} < {vh}->uzunluk; {vi}++) p_liste_{r_tag}_ekle({vr}, {el_c}); {vr}; }})"
            )

        # 2. Trigonometri: sinüs, kosinüs, tanjant
        if cagri in ("yerlesik_sinus", "yerlesik_kosinus", "yerlesik_tanjant"):
            t = turler[0]
            t_ic = belkisiz(t)
            if isinstance(t_ic, BosTur):
                raise TurCikarimHatasi(f"{cagri[9:]}() türü belirlenemeyen değerle derlemede desteklenmiyor", satir=S)
            ak = self._ifade_uret(args[0])
            if isinstance(t, BelkiTur):
                ak = self._belki_ac(ak, t, "Açı bir sayı olmalıdır.", None, S, C)
            if isinstance(t_ic, KesirTur):
                ak, t_ic = f"p_g_kesirden({ak}, {S}, {C})", GercekTur()
            ak = self._donustur(ak, t_ic, GercekTur())
            op = {"yerlesik_sinus": 0, "yerlesik_kosinus": 1, "yerlesik_tanjant": 2}[cagri]
            return f"p_g_trig({ak}, {op}, {S}, {C})"

        # 3. yakın_mı(a, b, tolerans=0.000000001)
        if cagri == "yerlesik_yakin_mi":
            if any(isinstance(belkisiz(t), BosTur) for t in turler):
                raise TurCikarimHatasi("yakın_mı() türü belirlenemeyen değerle derlemede desteklenmiyor", satir=S)
            ogeler = [(a, self._ifade_uret(a), t) for a, t in zip(args, turler)]
            on, kodlar = self._sirala(ogeler)
            parcalar = []
            vs = []
            for kod, t in zip(kodlar, turler):
                v = self._yeni_gecici("yk")
                parcalar.append(f"{t.c_tur()} {v} = ({kod});")
                vs.append((v, t))
            va, ta = vs[0]
            vb, tb = vs[1]
            # sayi_mi_kontrol(a, b, "yakın_mı") sırası: a veya b boşsa iki türü birlikte bildirir
            if isinstance(ta, (BelkiTur, BosDegerTur)) or isinstance(tb, (BelkiTur, BosDegerTur)):
                a_var = "false" if isinstance(ta, BosDegerTur) else (f"{va}.var_mi" if isinstance(ta, BelkiTur) else "true")
                b_var = "false" if isinstance(tb, BosDegerTur) else (f"{vb}.var_mi" if isinstance(tb, BelkiTur) else "true")
                vm = self._yeni_gecici("ym")
                parcalar.append(
                    f'if (!({a_var}) || !({b_var})) {{ char {vm}[160]; '
                    f'snprintf({vm}, sizeof({vm}), "\'yakın_mı\' işlemi yalnızca sayılar arasında yapılabilir (\'%s\' ve \'%s\' verildi).", '
                    f'({a_var}) ? {self._sayi_tur_adi_kodu(va, ta)} : "boş", ({b_var}) ? {self._sayi_tur_adi_kodu(vb, tb)} : "boş"); '
                    f'p_egitim_tuzak("Çalışma Zamanı Hatası", {vm}, {S}, {C}, NULL); }}'
                )
            if isinstance(ta, BosDegerTur) or isinstance(tb, BosDegerTur):
                for v, _t in vs:
                    parcalar.append(f"(void){v};")
                return self._sarmala(on, f"({{ {' '.join(parcalar)} false; }})")
            a_val = f"{va}.deger" if isinstance(ta, BelkiTur) else va
            b_val = f"{vb}.deger" if isinstance(tb, BelkiTur) else vb
            if isinstance(belkisiz(ta), KesirTur):
                a_val, ta = f"p_g_kesirden({a_val}, {S}, {C})", GercekTur()
            if isinstance(belkisiz(tb), KesirTur):
                b_val, tb = f"p_g_kesirden({b_val}, {S}, {C})", GercekTur()
            a_g = self._donustur(a_val, belkisiz(ta), GercekTur())
            b_g = self._donustur(b_val, belkisiz(tb), GercekTur())
            if len(vs) == 3:
                vt, tt = vs[2]
                if isinstance(tt, BelkiTur):
                    t_msg = "'yakın_mı' toleransı bir sayı olmalıdır, boş verildi."
                    parcalar.append(f'if (!{vt}.var_mi) p_egitim_tuzak("Çalışma Zamanı Hatası", "{c_egitim_metin_kacir(t_msg)}", {S}, {C}, NULL);')
                    t_val = f"{vt}.deger"
                else:
                    t_val = vt
                if isinstance(belkisiz(tt), KesirTur):
                    t_val, tt = f"p_g_kesirden({t_val}, {S}, {C})", GercekTur()
                tol_g = self._donustur(t_val, belkisiz(tt), GercekTur())
            else:
                tol_g = self._g_sabit(Decimal("0.000000001"), e)
            return self._sarmala(on, f"({{ {' '.join(parcalar)} p_g_yakin_mi({a_g}, {b_g}, {tol_g}, {S}, {C}); }})")

        # 4. kes_böl / kes_kalan
        if cagri in ("yerlesik_kes_bol", "yerlesik_kes_kalan"):
            ad_tr = "kes_böl" if cagri == "yerlesik_kes_bol" else "kes_kalan"
            if any(isinstance(belkisiz(t), BosTur) for t in turler):
                raise TurCikarimHatasi(f"{ad_tr}() türü belirlenemeyen değerle derlemede desteklenmiyor", satir=S)
            self.ek_yardimcilar.setdefault("kes_bit", C_KES_BIT)
            ogeler = [(a, self._ifade_uret(a), t) for a, t in zip(args, turler)]
            on, kodlar = self._sirala(ogeler)
            va, vb = self._yeni_gecici("ka"), self._yeni_gecici("kb")
            ta, tb = turler[0], turler[1]
            parcalar = [f"{ta.c_tur()} {va} = ({kodlar[0]});", f"{tb.c_tur()} {vb} = ({kodlar[1]});"]
            if isinstance(ta, (BelkiTur, BosDegerTur)) or isinstance(tb, (BelkiTur, BosDegerTur)):
                a_var = "false" if isinstance(ta, BosDegerTur) else (f"{va}.var_mi" if isinstance(ta, BelkiTur) else "true")
                b_var = "false" if isinstance(tb, BosDegerTur) else (f"{vb}.var_mi" if isinstance(tb, BelkiTur) else "true")
                vm = self._yeni_gecici("km")
                ad_kac = c_egitim_metin_kacir(ad_tr)
                parcalar.append(
                    f'if (!({a_var}) || !({b_var})) {{ char {vm}[160]; '
                    f'snprintf({vm}, sizeof({vm}), "\'{ad_kac}\' işlemi yalnızca sayılar arasında yapılabilir (\'%s\' ve \'%s\' verildi).", '
                    f'({a_var}) ? {self._sayi_tur_adi_kodu(va, ta)} : "boş", ({b_var}) ? {self._sayi_tur_adi_kodu(vb, tb)} : "boş"); '
                    f'p_egitim_tuzak("Çalışma Zamanı Hatası", {vm}, {S}, {C}, NULL); }}'
                )
            if isinstance(ta, BosDegerTur) or isinstance(tb, BosDegerTur):
                parcalar.append(f"(void){va}; (void){vb};")
                return self._sarmala(on, f"({{ {' '.join(parcalar)} 0LL; }})")
            a_ic, b_ic = belkisiz(ta), belkisiz(tb)
            a_val = f"{va}.deger" if isinstance(ta, BelkiTur) else va
            b_val = f"{vb}.deger" if isinstance(tb, BelkiTur) else vb
            kes_msg = c_egitim_metin_kacir(f"'{ad_tr}' yalnızca tam sayılarla çalışır, kesirli değer verildi.")
            kes_ip = c_egitim_metin_kacir("Argümanların tam sayı olduğundan emin ol.")
            # Her iki kesirlilik denetimini 64-bit taşma denetiminden önce yap (yerlesik._kes_hesapla sırası)
            if isinstance(a_ic, GercekTur):
                parcalar.append(f'if (!p_g_tam_mi({a_val})) p_egitim_tuzak("Çalışma Zamanı Hatası", "{kes_msg}", {S}, {C}, "{kes_ip}");')
            if isinstance(a_ic, KesirTur):
                parcalar.append(f'if ({a_val}.q > 1) p_egitim_tuzak("Çalışma Zamanı Hatası", "{kes_msg}", {S}, {C}, "{kes_ip}");')
            if isinstance(b_ic, GercekTur):
                parcalar.append(f'if (!p_g_tam_mi({b_val})) p_egitim_tuzak("Çalışma Zamanı Hatası", "{kes_msg}", {S}, {C}, "{kes_ip}");')
            if isinstance(b_ic, KesirTur):
                parcalar.append(f'if ({b_val}.q > 1) p_egitim_tuzak("Çalışma Zamanı Hatası", "{kes_msg}", {S}, {C}, "{kes_ip}");')
            a_tam = f'p_g_tam_yap({a_val}, "{kes_msg}", {S}, {C})' if isinstance(a_ic, GercekTur) else (
                f"{a_val}.p" if isinstance(a_ic, KesirTur) else a_val)
            b_tam = f'p_g_tam_yap({b_val}, "{kes_msg}", {S}, {C})' if isinstance(b_ic, GercekTur) else (
                f"{b_val}.p" if isinstance(b_ic, KesirTur) else b_val)
            c_fn = "p_egitim_kes_bol" if cagri == "yerlesik_kes_bol" else "p_egitim_kes_kalan"
            return self._sarmala(on, f"({{ {' '.join(parcalar)} {c_fn}({a_tam}, {b_tam}, {S}, {C}); }})")

        # 5. Bit yerleşikleri: bit_ve, bit_veya, bit_özel_veya, bit_değil, sola_kaydır, sağa_kaydır
        if cagri in ("yerlesik_bit_ve", "yerlesik_bit_veya", "yerlesik_bit_ozel_veya",
                     "yerlesik_bit_degil", "yerlesik_sola_kaydir", "yerlesik_saga_kaydir"):
            ad_tr = {
                "yerlesik_bit_ve": "bit_ve",
                "yerlesik_bit_veya": "bit_veya",
                "yerlesik_bit_ozel_veya": "bit_özel_veya",
                "yerlesik_bit_degil": "bit_değil",
                "yerlesik_sola_kaydir": "sola_kaydır",
                "yerlesik_saga_kaydir": "sağa_kaydır",
            }[cagri]
            if any(isinstance(belkisiz(t), BosTur) for t in turler):
                raise TurCikarimHatasi(f"{ad_tr}() türü belirlenemeyen değerle derlemede desteklenmiyor", satir=S)
            ogeler = [(a, self._ifade_uret(a), t) for a, t in zip(args, turler)]
            on, kodlar = self._sirala(ogeler)
            bos_msg = c_egitim_metin_kacir(f"'{ad_tr}' yalnızca tam sayılarla çalışır, 'boş' veya kesirli değer verildi.")
            kes_msg = c_egitim_metin_kacir(f"'{ad_tr}' yalnızca tam sayılarla çalışır, 'sayı' veya kesirli değer verildi.")
            bit_ip = c_egitim_metin_kacir("Argümanların tam sayı olduğundan emin ol.")
            parcalar = []
            tam_adlar = []
            for kod, t in zip(kodlar, turler):
                v = self._yeni_gecici("bv")
                parcalar.append(f"{t.c_tur()} {v} = ({kod});")
                if isinstance(t, BosDegerTur):
                    parcalar.append(f'(void){v}; p_egitim_tuzak("Çalışma Zamanı Hatası", "{bos_msg}", {S}, {C}, "{bit_ip}");')
                    tam_adlar.append("0LL")
                    continue
                if isinstance(t, BelkiTur):
                    parcalar.append(f'if (!{v}.var_mi) p_egitim_tuzak("Çalışma Zamanı Hatası", "{bos_msg}", {S}, {C}, "{bit_ip}");')
                    val = f"{v}.deger"
                    t_ic = t.ic_tur
                else:
                    val = v
                    t_ic = t
                vt = self._yeni_gecici("bt")
                if isinstance(t_ic, GercekTur):
                    parcalar.append(f'if (!p_g_tam_mi({val})) p_egitim_tuzak("Çalışma Zamanı Hatası", "{kes_msg}", {S}, {C}, "{bit_ip}");')
                    parcalar.append(f'int64_t {vt} = p_g_tam_yap({val}, "{kes_msg}", {S}, {C});')
                else:
                    parcalar.append(f"int64_t {vt} = {val};")
                tam_adlar.append(vt)
            if cagri == "yerlesik_bit_degil":
                sonuc_c = f"(int64_t)(~(uint64_t){tam_adlar[0]})"
            elif cagri == "yerlesik_bit_ve":
                sonuc_c = f"(int64_t)((uint64_t){tam_adlar[0]} & (uint64_t){tam_adlar[1]})"
            elif cagri == "yerlesik_bit_veya":
                sonuc_c = f"(int64_t)((uint64_t){tam_adlar[0]} | (uint64_t){tam_adlar[1]})"
            elif cagri == "yerlesik_bit_ozel_veya":
                sonuc_c = f"(int64_t)((uint64_t){tam_adlar[0]} ^ (uint64_t){tam_adlar[1]})"
            elif cagri == "yerlesik_sola_kaydir":
                self.ek_yardimcilar.setdefault("kes_bit", C_KES_BIT)
                sonuc_c = f"p_egitim_sola_kaydir({tam_adlar[0]}, {tam_adlar[1]}, {S}, {C})"
            else:
                self.ek_yardimcilar.setdefault("kes_bit", C_KES_BIT)
                sonuc_c = f"p_egitim_saga_kaydir({tam_adlar[0]}, {tam_adlar[1]}, {S}, {C})"
            return self._sarmala(on, f"({{ {' '.join(parcalar)} {sonuc_c}; }})")

        # 6. zaman(), tarih(), zaman_damgası(), bekle(saniye)
        if cagri == "yerlesik_zaman":
            self.ek_yardimcilar.setdefault("zaman_baslik", C_ZAMAN_BASLIK)
            self.ek_yardimcilar.setdefault("zaman", C_ZAMAN)
            return "p_egitim_zaman()"

        if cagri == "yerlesik_tarih":
            self.ek_yardimcilar.setdefault("zaman_baslik", C_ZAMAN_BASLIK)
            self.ek_yardimcilar.setdefault("tarih", C_TARIH)
            return "p_egitim_tarih()"

        if cagri == "yerlesik_zaman_damgasi":
            self.ek_yardimcilar.setdefault("zaman_baslik", C_ZAMAN_BASLIK)
            self.ek_yardimcilar.setdefault(
                "zaman_damgasi",
                C_ZAMAN_DAMGASI_ONDALIK if self.ondalik else C_ZAMAN_DAMGASI_DOUBLE,
            )
            return f"p_egitim_zaman_damgasi({S}, {C})"

        if cagri == "yerlesik_bekle":
            t = turler[0]
            t_ic = belkisiz(t)
            if isinstance(t_ic, BosTur):
                raise TurCikarimHatasi("bekle() türü belirlenemeyen değerle derlemede desteklenmiyor", satir=S)
            ak = self._ifade_uret(args[0])
            bos_msg = "Bekleme süresi bir sayı olmalıdır."
            if isinstance(t, BosDegerTur):
                return f'({{ (void)({ak}); p_egitim_tuzak("Çalışma Zamanı Hatası", "{bos_msg}", {S}, {C}, NULL); ((uint8_t)0); }})'
            self.ek_yardimcilar.setdefault("zaman_baslik", C_ZAMAN_BASLIK)
            self.ek_yardimcilar.setdefault("bekle", C_BEKLE)
            if isinstance(t, BelkiTur):
                ak = self._belki_ac(ak, t, bos_msg, None, S, C)
            if isinstance(t_ic, KesirTur):
                ak, t_ic = f"p_g_kesirden({ak}, {S}, {C})", GercekTur()
            sn_c = f"p_g_double({ak})" if isinstance(t_ic, GercekTur) else f"(double)({ak})"
            return f"({{ p_egitim_bekle({sn_c}); ((uint8_t)0); }})"

        # 7. kopya(x)
        if cagri == "yerlesik_kopya":
            t = turler[0]
            sonuc_t = self._tur(e)
            ak = self._ifade_uret(args[0])
            if isinstance(t, KayitSozlukTur):
                return self._donustur(f"p_{t.etiket()}_kopya({ak})", t, sonuc_t)
            if isinstance(t, BelkiTur) and isinstance(t.ic_tur, KayitSozlukTur):
                vb = self._yeni_gecici("kk")
                d_tag = t.ic_tur.etiket()
                return (f"({{ {t.c_tur()} {vb} = ({ak}); {vb}.var_mi ? "
                        f"((p_belki_{d_tag}){{ .var_mi = true, .deger = p_{d_tag}_kopya({vb}.deger) }}) : "
                        f"((p_belki_{d_tag}){{ .var_mi = false }}); }})")
            if not self._derin_kopya_gerekli_mi(t):
                return self._donustur(ak, t, sonuc_t)
            fn_ad = self._kopya_yardimcisi(t, sonuc_t)
            vm = self._yeni_gecici("km")
            return f"({{ p_kopya_memo {vm} = {{0}}; {fn_ad}({ak}, &{vm}); }})"

        # 8. say(dizi, olcut=None)
        if cagri == "yerlesik_say":
            kt = turler[0]
            kt_ic = belkisiz(kt)
            if isinstance(kt_ic, BosTur):
                raise TurCikarimHatasi("say() türü belirlenemeyen değerle derlemede desteklenmiyor", satir=S)
            ogeler = [(a, self._ifade_uret(a), t) for a, t in zip(args, turler)]
            on, kodlar = self._sirala(ogeler)
            vk = self._yeni_gecici("sk")
            parcalar = [f"{kt.c_tur()} {vk} = ({kodlar[0]});"]

            def uzunluk_kodu(v, t):
                if isinstance(t, MetinTur):
                    return f"p_egitim_metin_uzunluk({v})"
                if isinstance(t, (ListeTur, SozlukTur)):
                    return f"({v} ? {v}->uzunluk : 0LL)"
                if isinstance(t, BelkiTur) and isinstance(t.ic_tur, (MetinTur, ListeTur, SozlukTur)):
                    bos_u = c_egitim_metin_kacir("'say' işlevi dizi, metin veya sözlük bekliyor, boş verildi.")
                    ic_u = uzunluk_kodu(f"{v}.deger", t.ic_tur)
                    return f'({{ if (!{v}.var_mi) p_egitim_tuzak("Çalışma Zamanı Hatası", "{bos_u}", {S}, {C}, NULL); {ic_u}; }})'
                return self._tur_hatasi_tuzak_kodu(v, t, "'say' işlevi dizi, metin veya sözlük bekliyor, {} verildi.", None, S, C, "0LL")

            if len(args) == 1:
                return self._sarmala(on, f"({{ {' '.join(parcalar)} {uzunluk_kodu(vk, kt)}; }})")

            ot = turler[1]
            vo = self._yeni_gecici("so")
            parcalar.append(f"{ot.c_tur()} {vo} = ({kodlar[1]});")
            if isinstance(ot, BosDegerTur):
                parcalar.append(f"(void){vo};")
                return self._sarmala(on, f"({{ {' '.join(parcalar)} {uzunluk_kodu(vk, kt)}; }})")
            ot_ic = belkisiz(ot)
            if isinstance(ot_ic, BosTur):
                raise TurCikarimHatasi("say() türü belirlenemeyen ölçüt ile derlemede desteklenmiyor", satir=S)

            def say_dolu_kodu(val_o, o_tur):
                say_ip = "'say()' dizi veya metin ile kullanılır."
                soz_ip = "'say()' dizi veya metin ile kullanılır. Sözlükler için anahtarlar(sözlük) veya değerler(sözlük) kullanabilirsin."
                if isinstance(kt_ic, BosDegerTur):
                    m = c_egitim_metin_kacir("boş türü üzerinde 'say' yapılamaz.")
                    return f'({{ (void){vk}; (void){val_o}; p_egitim_tuzak("Çalışma Zamanı Hatası", "{m}", {S}, {C}, "{c_egitim_metin_kacir(say_ip)}"); 0LL; }})'
                if isinstance(kt_ic, SozlukTur):
                    m_soz = c_egitim_metin_kacir("sözlük türü üzerinde 'say' yapılamaz.")
                    m_bos = c_egitim_metin_kacir("boş türü üzerinde 'say' yapılamaz.")
                    if isinstance(kt, BelkiTur):
                        return (
                            f'({{ (void){val_o}; '
                            f'if (!{vk}.var_mi) p_egitim_tuzak("Çalışma Zamanı Hatası", "{m_bos}", {S}, {C}, "{c_egitim_metin_kacir(say_ip)}"); '
                            f'p_egitim_tuzak("Çalışma Zamanı Hatası", "{m_soz}", {S}, {C}, "{c_egitim_metin_kacir(soz_ip)}"); 0LL; }})'
                        )
                    return f'({{ (void){vk}; (void){val_o}; p_egitim_tuzak("Çalışma Zamanı Hatası", "{m_soz}", {S}, {C}, "{c_egitim_metin_kacir(soz_ip)}"); 0LL; }})'
                kol_c = self._belki_ac(vk, kt, "boş türü üzerinde 'say' yapılamaz.", say_ip, S, C) if isinstance(kt, BelkiTur) else vk
                if isinstance(o_tur, IslevTur):
                    param_t = o_tur.param_turleri[0]
                    vc, vf = self._yeni_gecici("sc"), self._yeni_gecici("sf")
                    if isinstance(kt_ic, MetinTur):
                        vp, vb, ve = (self._yeni_gecici(x) for x in ("sp", "sb", "se"))
                        kos = self._dogruluk(f"{vf}->fn({vf}->ortam, {self._donustur(ve, MetinTur(), param_t)})", o_tur.donus_turu)
                        return (
                            f"({{ const char *{vp} = ({kol_c}); if (!{vp}) {vp} = \"\"; {o_tur.c_tur()} {vf} = ({val_o}); int64_t {vc} = 0; "
                            f"while (*{vp}) {{ const char *{vb} = {vp}; (void)p_utf8_sonraki_cp_on(&{vp}); "
                            f"const char *{ve} = p_egitim_metin_kopya({vb}, (size_t)({vp} - {vb})); "
                            f"if ({kos}) {vc}++; }} {vc}; }})"
                        )
                    vl, vi, ve = (self._yeni_gecici(x) for x in ("sl", "i", "se"))
                    elem_t = kt_ic.eleman_turu
                    kos = self._dogruluk(f"{vf}->fn({vf}->ortam, {self._donustur(ve, elem_t, param_t)})", o_tur.donus_turu)
                    return (
                        f"({{ {kt_ic.c_tur()} {vl} = ({kol_c}); {o_tur.c_tur()} {vf} = ({val_o}); int64_t {vc} = 0; "
                        f"for (int64_t {vi} = 0; {vl} != NULL && {vi} < {vl}->uzunluk; {vi}++) {{ "
                        f"{elem_t.c_tur()} {ve} = {vl}->elemanlar[{vi}]; if ({kos}) {vc}++; }} {vc}; }})"
                    )
                if isinstance(kt_ic, MetinTur):
                    if isinstance(o_tur, MetinTur):
                        self.ek_yardimcilar.setdefault("metin_say", C_METIN_SAY)
                        return f"p_egitim_metin_say({kol_c}, {val_o})"
                    return f"({{ (void)({kol_c}); (void)({val_o}); 0LL; }})"
                # ListeTur değer sayımı
                elem_t = kt_ic.eleman_turu
                if isinstance(elem_t, BosTur) or self.tc._kesin_ayrik_mi(o_tur, elem_t):
                    return f"({{ (void)({kol_c}); (void)({val_o}); 0LL; }})"
                vl, vi, vc = (self._yeni_gecici(x) for x in ("sl", "i", "sc"))
                esit = self._ikili_kod("==", f"{vl}->elemanlar[{vi}]", elem_t, val_o, o_tur, S, C)
                return (
                    f"({{ {kt_ic.c_tur()} {vl} = ({kol_c}); int64_t {vc} = 0; "
                    f"for (int64_t {vi} = 0; {vl} != NULL && {vi} < {vl}->uzunluk; {vi}++) {{ "
                    f"if ({esit}) {vc}++; }} {vc}; }})"
                )

            if isinstance(ot, BelkiTur):
                vres = self._yeni_gecici("sr")
                parcalar.append(f"int64_t {vres} = 0;")
                parcalar.append(f"if (!{vo}.var_mi) {{ {vres} = {uzunluk_kodu(vk, kt)}; }} else {{ {vres} = {say_dolu_kodu(f'{vo}.deger', ot_ic)}; }}")
                return self._sarmala(on, f"({{ {' '.join(parcalar)} {vres}; }})")
            return self._sarmala(on, f"({{ {' '.join(parcalar)} {say_dolu_kodu(vo, ot_ic)}; }})")

        # 9. grupla(dizi, anahtar)
        if cagri == "yerlesik_grupla":
            kt, ft = turler[0], turler[1]
            kt_ic, ft_ic = belkisiz(kt), belkisiz(ft)
            ogeler = [(args[0], self._ifade_uret(args[0]), kt), (args[1], self._ifade_uret(args[1]), ft)]
            on, (kk, fk) = self._sirala(ogeler)
            sonuc_tur = self._tur(e)
            if not isinstance(sonuc_tur, SozlukTur):
                raise TurCikarimHatasi("grupla() sonucu derlemede belirlenemedi", satir=S)
            s_tag = sonuc_tur.etiket()
            if isinstance(kt_ic, BosTur) or isinstance(ft_ic, BosTur):
                return self._sarmala(on, f"({{ (void)({kk}); (void)({fk}); p_{s_tag}_yeni(0); }})")
            if isinstance(kt, BelkiTur):
                kk = self._belki_ac(kk, kt, "boş türü üzerinde 'grupla' yapılamaz.", "'grupla()' dizi veya metin ile kullanılır.", S, C)
            if isinstance(ft, BelkiTur):
                fk = self._belki_ac(fk, ft, "'grupla' işlevinin ikinci argümanı bir işlev olmalıdır, boş verildi.", "Örnek: grupla(sayılar, x => x % 2)", S, C)
            a_tur = TamTur() if isinstance(sonuc_tur.anahtar_turu, BosTur) else sonuc_tur.anahtar_turu
            d_tur = sonuc_tur.deger_turu
            l_tur = belkisiz(d_tur)
            if not isinstance(l_tur, ListeTur):
                raise TurCikarimHatasi("grupla() değer listesi türü belirlenemedi", satir=S)
            r_elem = TamTur() if isinstance(l_tur.eleman_turu, BosTur) else l_tur.eleman_turu
            r_tag = r_elem.etiket()
            elem_t = MetinTur() if isinstance(kt_ic, MetinTur) else kt_ic.eleman_turu
            param_t = ft_ic.param_turleri[0]
            vk, vf, vr, vkey, vsl, vgl, ve = (self._yeni_gecici(x) for x in ("gk", "gf", "gr", "ga", "gsl", "gl", "ge"))
            key_c = self._donustur(f"{vf}->fn({vf}->ortam, {self._donustur(ve, elem_t, param_t)})", ft_ic.donus_turu, a_tur)
            val_ekle_c = self._donustur(ve, elem_t, r_elem)
            yaz_val_c = self._donustur(vgl, l_tur, d_tur)
            oku_gl_c = f"{vr}->girdiler[{vsl}].deger.deger" if isinstance(d_tur, BelkiTur) else f"{vr}->girdiler[{vsl}].deger"
            govde_ek = (
                f"{a_tur.c_tur()} {vkey} = {key_c}; "
                f"int64_t {vsl} = p_{s_tag}_bul_slot({vr}, {vkey}); "
                f"p_liste_{r_tag} *{vgl}; "
                f"if ({vsl} < 0) {{ {vgl} = p_liste_{r_tag}_yeni(4); p_{s_tag}_yaz({vr}, {vkey}, {yaz_val_c}); }} "
                f"else {{ {vgl} = {oku_gl_c}; }} "
                f"p_liste_{r_tag}_ekle({vgl}, {val_ekle_c});"
            )
            parcalar = [
                f"{kt_ic.c_tur()} {vk} = ({kk});",
                f"{ft_ic.c_tur()} {vf} = ({fk});",
                f"p_{s_tag} *{vr} = p_{s_tag}_yeni(8);",
            ]
            if isinstance(kt_ic, MetinTur):
                vp, vb = self._yeni_gecici("gp"), self._yeni_gecici("gb")
                parcalar += [
                    f"const char *{vp} = {vk} ? {vk} : \"\";",
                    f"while (*{vp}) {{ const char *{vb} = {vp}; (void)p_utf8_sonraki_cp_on(&{vp}); "
                    f"const char *{ve} = p_egitim_metin_kopya({vb}, (size_t)({vp} - {vb})); {govde_ek} }}",
                ]
            else:
                vi = self._yeni_gecici("i")
                parcalar += [
                    f"for (int64_t {vi} = 0; {vk} != NULL && {vi} < {vk}->uzunluk; {vi}++) {{ "
                    f"{elem_t.c_tur()} {ve} = {vk}->elemanlar[{vi}]; {govde_ek} }}",
                ]
            return self._sarmala(on, f"({{ {' '.join(parcalar)} {vr}; }})")

        return None

    def _kesir_tam_parcasi(self, v, t, S, C):
        """tamsayiya_donustur(değer) derleme karşılığı: (tam değerli mi C koşulu, int64 değer kodu). v yan etkisiz."""
        mesaj = "'kesir(pay, payda)' için pay ve payda tam sayı olmalıdır."
        if isinstance(t, (TamTur, BosTur)):
            return "true", v
        if isinstance(t, KesirTur):
            return f"({v}.q <= 1)", f"{v}.p"
        if isinstance(t, GercekTur):
            return f"p_g_tam_mi({v})", f'p_g_tam_yap({v}, "{c_egitim_metin_kacir(mesaj)}", {S}, {C})'
        if isinstance(t, BelkiTur):
            ic_k, ic_v = self._kesir_tam_parcasi(f"{v}.deger", t.ic_tur, S, C)
            return f"({v}.var_mi && {ic_k})", f"({v}.var_mi ? {ic_v} : 0)"
        return "false", "0"  # boş, mantık, metin, liste ...: yorumlayıcıda None

    def _grafik_ciz_kodu(self, e, args, turler):
        """yerlesik_grafik_ciz ile birebir: önce genişlik, sonra her değerin sayı/negatiflik denetimi, boş veri, en sonda
        bütün satırlar birden yazılır. Değerler tam/kesir ise kesin kesir eşiği, gerçek ise ondalık (libmpdec) eşiği."""
        S, C = e.satir, e.sutun
        self.ek_yardimcilar.setdefault("grafik", C_GRAFIK)
        ogeler = [(a, self._ifade_uret(a), t) for a, t in zip(args, turler)]
        on, kodlar = self._sirala(ogeler)
        vt = turler[0]
        if isinstance(vt, BosTur):
            raise TurCikarimHatasi("grafik_çiz() türü belirlenemeyen değerle derlemede desteklenmiyor", satir=S)
        sozluk = isinstance(vt, SozlukTur)
        el_t = vt.deger_turu if sozluk else vt.eleman_turu
        el_ic = belkisiz(el_t)
        vV, vG, vB, vM, vN, vI, vW, vE = (self._yeni_gecici(x) for x in ("gv", "gg", "gb", "gm", "gn", "gi", "gw", "ge"))
        parcalar = [f"{vt.c_tur()} {vV} = ({kodlar[0]});"]
        # genişlik: tamsayiya_donustur ve 1..200
        g_mesaj = c_egitim_metin_kacir("'grafik_çiz' işlevinde genişlik 1 ile 200 arasında bir tam sayı olmalıdır.")
        if len(args) > 1:
            gt = turler[1]
            vg0 = self._yeni_gecici("g0")
            parcalar.append(f"{gt.c_tur()} {vg0} = ({kodlar[1]}); (void){vg0};")
            gk, gd = self._kesir_tam_parcasi(vg0, gt, S, C)
            g_ic = belkisiz(gt)
            if isinstance(g_ic, GercekTur):  # aralık önce gerçek sayıda denetlenir (64 bit taşmadan önce)
                gval = f"{vg0}.deger" if isinstance(gt, BelkiTur) else vg0
                gk = f"({gk} && p_g_karsilastir({gval}, p_g_tamdan(1)) >= 0 && p_g_karsilastir({gval}, p_g_tamdan(200)) <= 0)"
            parcalar.append(f'if (!({gk})) p_egitim_tuzak("Çalışma Zamanı Hatası", "{g_mesaj}", {S}, {C}, NULL);')
            parcalar.append(f"int64_t {vG} = {gd};")
            parcalar.append(f'if ({vG} < 1 || {vG} > 200) p_egitim_tuzak("Çalışma Zamanı Hatası", "{g_mesaj}", {S}, {C}, NULL);')
        else:
            parcalar.append(f"int64_t {vG} = 40;")
        # başlık: metne(başlık), boş ise yok
        if len(args) > 2 and not isinstance(turler[2], BosDegerTur):
            bt = turler[2]
            vb0 = self._yeni_gecici("b0")
            parcalar.append(f"{bt.c_tur()} {vb0} = ({kodlar[2]});")
            if isinstance(bt, BelkiTur):
                parcalar.append(f"const char *{vB} = {vb0}.var_mi ? {self._metne_kodu(f'{vb0}.deger', bt.ic_tur)} : NULL;")
            else:
                parcalar.append(f"const char *{vB} = {self._metne_kodu(vb0, bt)};")
        else:
            if len(args) > 2:
                parcalar.append(f"(void)({kodlar[2]});")
            parcalar.append(f"const char *{vB} = NULL;")
        # öğeler: (etiket, yer, değer) — sözlükte ekleme sırası, dizide sıra
        if sozluk:
            a_t = TamTur() if isinstance(vt.anahtar_turu, BosTur) else vt.anahtar_turu
            parcalar.append(f"int64_t {vN} = 0; for (int64_t {vI} = 0; {vV} != NULL && {vI} < {vV}->girdi_sayisi; {vI}++) if ({vV}->girdiler[{vI}].dolu) {vN}++;")
            dongu = f"for (int64_t {vI} = 0; {vV} != NULL && {vI} < {vV}->girdi_sayisi; {vI}++) {{ if (!{vV}->girdiler[{vI}].dolu) continue;"
            deger = f"{vV}->girdiler[{vI}].deger"
            etiket = self._anahtar_metin_kodu(f"{vV}->girdiler[{vI}].anahtar", a_t)
        else:
            parcalar.append(f"int64_t {vN} = {vV} ? {vV}->uzunluk : 0;")
            dongu = f"for (int64_t {vI} = 0; {vI} < {vN}; {vI}++) {{"
            deger = f"{vV}->elemanlar[{vI}]"
            etiket = f"p_egitim_metin_donustur_tam({vI})"

        def tuzak(mesaj_c):
            return f'p_egitim_tuzak("Çalışma Zamanı Hatası", {mesaj_c}, {S}, {C}, NULL);'

        def lit(m):
            return '"' + c_egitim_metin_kacir(m) + '"'

        def birlestir(*ps):
            sonuc = ps[0]
            for x in ps[1:]:
                sonuc = f"p_egitim_metin_birlestir({sonuc}, {x})"
            return sonuc

        yer = birlestir(lit("'"), etiket, lit("'")) if sozluk else birlestir(lit("["), etiket, lit("]"))
        bos_veri = tuzak(lit("'grafik_çiz' için çizilecek değer yok (veri boş)."))
        deger_turlu = isinstance(el_t, DegerTur)
        if deger_turlu:
            el_ic = GercekTur()  # sayıysa gerçek sayı gibi çizilir; boş ya da metinse yorumlayıcının iletisi
        sayisal = isinstance(el_ic, (TamTur, GercekTur, KesirTur))
        if not sayisal:
            # İlk öğede yorumlayıcının tür iletisiyle durur; öğe yoksa boş veri iletisi
            ad = self._tur_adi_sabiti(el_ic) if not isinstance(el_ic, BosTur) else "sayı"
            if ad is None:
                raise TurCikarimHatasi(f"grafik_çiz() {el_t} değerleriyle derlemede desteklenmiyor", satir=S)
            ad_c = f'({deger}.var_mi ? {lit(ad)} : "boş")' if isinstance(el_t, BelkiTur) else lit(ad)
            parcalar.append(f"(void){vG}; (void){vB};")
            parcalar.append(f"{dongu} {tuzak(birlestir(lit(chr(39) + 'grafik_çiz' + chr(39) + ' yalnız sayıları çizer; '), yer, lit(' için '), ad_c, lit(' verildi.')))} }}")
            parcalar.append(f"if ({vN} == 0) {bos_veri}")
            return self._sarmala(on, f"({{ {' '.join(parcalar)} ((uint8_t)0); }})")
        # Sayı değerleri: boş ve negatif denetimi, en büyük değer, çubuklar
        v_kod = f"{deger}.deger" if isinstance(el_t, BelkiTur) else (f"{deger}.s" if deger_turlu else deger)
        if isinstance(el_ic, GercekTur):
            negatif = f"p_g_karsilastir({v_kod}, p_g_tamdan(0)) < 0"
            buyuk = lambda x, y: f"p_g_karsilastir({x}, {y}) > 0"
            sekizde = lambda v: f"p_g_grafik_sekizde({v}, {vM}, {vG})"
            self.ek_yardimcilar.setdefault("grafik_gercek", C_GRAFIK_GERCEK_ONDALIK if self.ondalik else C_GRAFIK_GERCEK_DOUBLE)
        else:
            negatif = f"({v_kod}).p < 0" if isinstance(el_ic, KesirTur) else f"({v_kod}) < 0"
            kk = (lambda x: x) if isinstance(el_ic, KesirTur) else (lambda x: f"p_kesir_tamdan({x})")
            buyuk = lambda x, y: f"p_kesir_karsilastir({kk(x)}, {kk(y)}) > 0"
            sekizde = lambda v: f"p_grafik_sekizde_kesir({kk(v)}, {kk(vM)}, {vG})"
        deger_metni = self._metne_kodu(v_kod, el_ic)
        bos_kontrol = ""
        if deger_turlu:
            bos_kontrol = (f"if ({deger}.tur != P_D_SAYI) "
                           f"{tuzak(birlestir(lit(chr(39) + 'grafik_çiz' + chr(39) + ' yalnız sayıları çizer; '), yer, lit(' için '), f'p_deger_tur_adi({deger})', lit(' verildi.')))}")
        if isinstance(el_t, BelkiTur):
            bos_kontrol = f"if (!{deger}.var_mi) {tuzak(birlestir(lit(chr(39) + 'grafik_çiz' + chr(39) + ' yalnız sayıları çizer; '), yer, lit(' için boş verildi.')))}"
        neg_tuzak = tuzak(birlestir(lit(chr(39) + "grafik_çiz" + chr(39) + " negatif değer çizemez; "), yer, lit(" için "), deger_metni, lit(" verildi.")))
        parcalar.append(f"{dongu} {bos_kontrol} if ({negatif}) {neg_tuzak} }}")
        parcalar.append(f"if ({vN} == 0) {bos_veri}")
        parcalar.append(f"{el_ic.c_tur()} {vM} = {self._ilk_deger(el_ic)}; bool {vE} = false; int64_t {vW} = 0;")
        parcalar.append(f"{dongu} if (!{vE} || {buyuk(v_kod, vM)}) {{ {vM} = {v_kod}; {vE} = true; }} "
                        f"int64_t {vW}_e = p_egitim_metin_uzunluk({etiket}); if ({vW}_e > {vW}) {vW} = {vW}_e; }}")
        parcalar.append(f'p_metin_yapici {vV}_m = {{0}}; if ({vB}) {{ p_my_ekle(&{vV}_m, {vB}); p_my_ekle(&{vV}_m, "\\n"); }}')
        parcalar.append(f"{dongu} p_grafik_satir(&{vV}_m, {etiket}, {vW}, {sekizde(v_kod)}, {deger_metni}); }}")
        parcalar.append(f"fputs({vV}_m.veri, stdout);")
        return self._sarmala(on, f"({{ {' '.join(parcalar)} ((uint8_t)0); }})")

    def _kesir_cagri(self, cagri, e, args, turler):
        """kesir, pay, payda, kesir_mi (yerlesik_kesir ile birebir); başka çağrılarda None."""
        S, C = e.satir, e.sutun
        if cagri == "yerlesik_kesir":
            if len(args) == 2:
                ogeler = [(a, self._ifade_uret(a), t) for a, t in zip(args, turler)]
                on, kodlar = self._sirala(ogeler)
                vp, vq = self._yeni_gecici("kp"), self._yeni_gecici("kq")
                kp, dp = self._kesir_tam_parcasi(vp, turler[0], S, C)
                kq, dq = self._kesir_tam_parcasi(vq, turler[1], S, C)
                mesaj = "'kesir(pay, payda)' için pay ve payda tam sayı olmalıdır."
                return self._sarmala(on, (
                    f"({{ {turler[0].c_tur()} {vp} = {kodlar[0]}; {turler[1].c_tur()} {vq} = {kodlar[1]}; (void){vp}; (void){vq}; "
                    f'if (!({kp}) || !({kq})) p_egitim_tuzak("Çalışma Zamanı Hatası", "{c_egitim_metin_kacir(mesaj)}", {S}, {C}, '
                    f'"Örnek: kesir(3, 4)"); p_kesir_iki({dp}, {dq}, {S}, {C}); }})'))
            t = turler[0]
            t_ic = belkisiz(t)
            ak = self._ifade_uret(args[0])
            sablon = "'kesir' işlevi sayı ya da \"3/4\" biçiminde metin bekler, {} verildi."
            uygun = (TamTur, BosTur, KesirTur, GercekTur, MetinTur)
            if isinstance(t, BosDegerTur) or not isinstance(t_ic, uygun):
                return self._tur_hatasi_tuzak_kodu(ak, t, sablon, "Örnek: kesir(3, 4)", S, C, "((p_kesir){0, 0})")
            if isinstance(t, BelkiTur):
                ak = self._belki_ac(ak, t, sablon.format("boş"), "Örnek: kesir(3, 4)", S, C)
            if isinstance(t_ic, (TamTur, BosTur)):
                return f"((p_kesir){{ {ak}, 1 }})"
            if isinstance(t_ic, KesirTur):
                return f"p_kesir_kesirlestir({ak})"
            if isinstance(t_ic, GercekTur):
                return f"p_g_kesire({ak}, {S}, {C})"
            return f"p_g_kesir_metinden({ak}, {S}, {C})"
        if cagri in ("yerlesik_pay", "yerlesik_payda"):
            ad_tr = "pay" if cagri == "yerlesik_pay" else "payda"
            t = turler[0]
            t_ic = belkisiz(t)
            ak = self._ifade_uret(args[0])
            sablon = f"'{ad_tr}' işlevi bir sayı bekler, {{}} verildi."
            if isinstance(t, BosDegerTur) or not isinstance(t_ic, (TamTur, BosTur, KesirTur, GercekTur)):
                return self._tur_hatasi_tuzak_kodu(ak, t, sablon, None, S, C, "0LL")
            if isinstance(t, BelkiTur):
                ak = self._belki_ac(ak, t, sablon.format("boş"), None, S, C)
            if isinstance(t_ic, (TamTur, BosTur)):
                return ak if ad_tr == "pay" else f"({{ (void)({ak}); (int64_t)1; }})"
            k = ak if isinstance(t_ic, KesirTur) else f"p_g_kesire({ak}, {S}, {C})"
            return f"({k}).p" if ad_tr == "pay" else f"p_kesir_payda_al({k})"
        if cagri == "yerlesik_kume":
            sonuc = self._tur(e)
            tag = sonuc.etiket()
            r_el = TamTur() if isinstance(sonuc.eleman_turu, BosTur) else sonuc.eleman_turu
            if not args:
                return f"p_{tag}_yeni(8)"
            t = turler[0]
            ak = self._ifade_uret(args[0])
            vk, vl, vi = self._yeni_gecici("kume"), self._yeni_gecici("kl"), self._yeni_gecici("i")
            if isinstance(t, (BosTur, BosDegerTur)):
                return f"({{ (void)({ak}); p_{tag}_yeni(8); }})"
            if isinstance(t, SozlukTur):
                a_t = TamTur() if isinstance(t.anahtar_turu, BosTur) else t.anahtar_turu
                oge = self._donustur(f"{vl}->girdiler[{vi}].anahtar", a_t, r_el)
                return (f"({{ {t.c_tur()} {vl} = ({ak}); p_{tag} *{vk} = p_{tag}_yeni({vl} ? {vl}->uzunluk : 0); "
                        f"for (int64_t {vi} = 0; {vl} != NULL && {vi} < {vl}->girdi_sayisi; {vi}++) "
                        f"if ({vl}->girdiler[{vi}].dolu) p_{tag}_ekle({vk}, {oge}); {vk}; }})")
            if isinstance(t, MetinTur):
                self.ek_yardimcilar.setdefault("metin_harfleri", C_METIN_HARFLERI)
                ak, t = f"p_egitim_metin_harfleri({ak})", ListeTur(MetinTur())
            elif isinstance(t, KumeTur):
                ak, t = f"p_{t.etiket()}_listeye({ak})", ListeTur(t.hucre)
            s_el = TamTur() if isinstance(t.eleman_turu, BosTur) else t.eleman_turu
            oge = self._donustur(f"{vl}->elemanlar[{vi}]", s_el, r_el)
            return (f"({{ p_liste_{s_el.etiket()} *{vl} = ({ak}); p_{tag} *{vk} = p_{tag}_yeni({vl} ? {vl}->uzunluk : 0); "
                    f"for (int64_t {vi} = 0; {vl} != NULL && {vi} < {vl}->uzunluk; {vi}++) p_{tag}_ekle({vk}, {oge}); {vk}; }})")
        if cagri in ("yerlesik_birlesim", "yerlesik_kesisim", "yerlesik_fark", "yerlesik_alt_kume_mi"):
            if not all(isinstance(t, KumeTur) for t in turler):
                raise TurCikarimHatasi(f"{cagri[9:]}() türü belirlenemeyen değerle derlemede desteklenmiyor", satir=S)
            ogeler = [(a, self._ifade_uret(a), t) for a, t in zip(args, turler)]
            on, (ka, kb) = self._sirala(ogeler)
            ta, tb = turler
            if cagri == "yerlesik_birlesim":
                sonuc = self._tur(e)
                tag = sonuc.etiket()
                r_el = TamTur() if isinstance(sonuc.eleman_turu, BosTur) else sonuc.eleman_turu
                va, vb, vr, vi = (self._yeni_gecici(x) for x in ("ka", "kb", "kr", "i"))
                parcalar = [f"{ta.c_tur()} {va} = ({ka}); {tb.c_tur()} {vb} = ({kb}); p_{tag} *{vr} = p_{tag}_yeni(8);"]
                for v, t in ((va, ta), (vb, tb)):
                    s_el = TamTur() if isinstance(t.eleman_turu, BosTur) else t.eleman_turu
                    oge = self._donustur(f"{v}->girdiler[{vi}].oge", s_el, r_el)
                    parcalar.append(f"for (int64_t {vi} = 0; {v} != NULL && {vi} < {v}->girdi_sayisi; {vi}++) "
                                    f"if ({v}->girdiler[{vi}].dolu) p_{tag}_ekle({vr}, {oge});")
                return self._sarmala(on, f"({{ {' '.join(parcalar)} {vr}; }})")
            if ta.etiket() != tb.etiket():  # tür çıkarımı iki kümenin öğe hücrelerini birleştirir
                raise TurCikarimHatasi(f"farklı öğe türlü kümeler derlemede karşılaştırılamaz: {ta} ve {tb}", satir=S)
            if cagri == "yerlesik_alt_kume_mi":
                return self._sarmala(on, f"p_{ta.etiket()}_alt_kume_mi({ka}, {kb})")
            return self._sarmala(on, f"p_{ta.etiket()}_suz({ka}, {kb}, {'true' if cagri == 'yerlesik_kesisim' else 'false'})")
        if cagri == "yerlesik_grafik_ciz":
            return self._grafik_ciz_kodu(e, args, turler)
        if cagri in ("yerlesik_csv_oku", "yerlesik_csv_coz"):
            liste_t = self._tur(e)
            soz_t = liste_t.eleman_turu
            self.ek_yardimcilar.setdefault(
                f"csv_{soz_t.etiket()}",
                C_CSV.replace("@L@", liste_t.c_tur()[:-1]).replace("@SE@", soz_t.etiket()).replace("@S@", f"p_{soz_t.etiket()}"))
            ogeler = [(a, self._ifade_uret(a), t) for a, t in zip(args, turler)]
            on, kodlar = self._sirala(ogeler)
            vm, vu, va = self._yeni_gecici("cm"), self._yeni_gecici("cu"), self._yeni_gecici("ca")
            ayrac = kodlar[1] if len(args) > 1 and isinstance(turler[1], MetinTur) else "NULL"
            parcalar = []
            if len(args) > 1 and not isinstance(turler[1], MetinTur):
                parcalar.append(f"(void)({kodlar[1]});")
            if cagri == "yerlesik_csv_oku":
                self.ek_yardimcilar.setdefault("dosya", C_DOSYA)
                ipucu = c_egitim_metin_kacir("Excel'de 'Farklı Kaydet' → 'CSV UTF-8 (Virgülle ayrılmış)' seçeneğiyle kaydet.")
                parcalar.append(f"const char *{va} = ({kodlar[0]}); size_t {vu} = 0; "
                                f"const char *{vm} = p_dosya_oku_ic({va}, &{vu}, false, \"{ipucu}\", {S}, {C});")
                cagri_kodu = f"p_csv_coz({vm}, {vu}, {ayrac}, \"csv_oku\", {va}, {S}, {C})"
            else:
                parcalar.append(f"const char *{vm} = ({kodlar[0]});")
                cagri_kodu = f"p_csv_coz({vm}, strlen({vm}), {ayrac}, \"csv_çöz\", NULL, {S}, {C})"
            return self._sarmala(on, f"({{ {' '.join(parcalar)} {cagri_kodu}; }})")
        if cagri == "yerlesik_kume_mi":
            t = turler[0]
            ak = self._ifade_uret(args[0])
            if isinstance(t, KumeTur):
                return f"({{ (void)({ak}); true; }})"
            if isinstance(t, BelkiTur) and isinstance(t.ic_tur, KumeTur):
                return f"({ak}).var_mi"
            return f"({{ (void)({ak}); false; }})"
        if cagri == "yerlesik_kesir_mi":
            t = turler[0]
            ak = self._ifade_uret(args[0])
            if isinstance(t, KesirTur):
                return f"(({ak}).q != 0)"
            if isinstance(t, BelkiTur) and isinstance(t.ic_tur, KesirTur):
                vb = self._yeni_gecici("km")
                return f"({{ {t.c_tur()} {vb} = ({ak}); {vb}.var_mi && {vb}.deger.q != 0; }})"
            return f"({{ (void)({ak}); false; }})"
        return None

    def _asama31a_cagri(self, cagri, e, args, turler):
        """Aşama 3.1a/3.1b/3.4/4.1 yerleşikleri (yerlesik.py ile birebir); başka çağrılarda None."""
        if cagri is None or not cagri.startswith("yerlesik_"):
            return None
        S, C = e.satir, e.sutun
        bk = self._kesir_cagri(cagri, e, args, turler)
        if bk is not None:
            return bk
        b31 = self._asama31b_cagri(cagri, e, args, turler)
        if b31 is not None:
            return b31
        b34 = self._asama34_cagri(cagri, e, args, turler)
        if b34 is not None:
            return b34
        b41 = self._asama41_cagri(cagri, e, args, turler)
        if b41 is not None:
            return b41

        def belki_bos_mu(t):
            return isinstance(belkisiz(t), BosTur)

        if cagri == "yerlesik_tur":
            t = turler[0]
            ak = self._ifade_uret(args[0])
            if isinstance(t, BosTur) and isinstance(args[0], TuzakDugumu):
                return f'({{ (void)({ak}); ""; }})'
            if isinstance(t, KesirTur):
                return f"p_kesir_tur_adi({ak})"
            if isinstance(t, DegerTur):
                return f"p_deger_tur_adi({ak})"
            if isinstance(t, BelkiTur) and isinstance(t.ic_tur, KesirTur):
                vb = self._yeni_gecici("tb")
                return f'({{ {t.c_tur()} {vb} = ({ak}); {vb}.var_mi ? p_kesir_tur_adi({vb}.deger) : "boş"; }})'
            if isinstance(t, BelkiTur):
                ic_ad = self._tur_adi_sabiti(t.ic_tur)
                if ic_ad is None:
                    raise TurCikarimHatasi("tür() bu değerle derlemede desteklenmiyor", satir=S)
                vb = self._yeni_gecici("tb")
                return f'({{ {t.c_tur()} {vb} = ({ak}); {vb}.var_mi ? "{c_egitim_metin_kacir(ic_ad)}" : "boş"; }})'
            ad = self._tur_adi_sabiti(t)
            if ad is None:
                raise TurCikarimHatasi("tür() türü belirlenemeyen değerle derlemede desteklenmiyor", satir=S)
            return f'({{ (void)({ak}); "{c_egitim_metin_kacir(ad)}"; }})'

        if cagri in ("yerlesik_dogrula", "yerlesik_hata_firlat"):
            ogeler = [(a, self._ifade_uret(a), t) for a, t in zip(args, turler)]
            on, kodlar = self._sirala(ogeler)
            parcalar = []
            gecici = []
            for kod, t in zip(kodlar, turler):
                v = self._yeni_gecici("dg")
                parcalar.append(f"{t.c_tur()} {v} = ({kod});")
                gecici.append((v, t))
            if cagri == "yerlesik_hata_firlat":
                v, t = gecici[0]
                parcalar.append(f'p_egitim_tuzak("Çalışma Zamanı Hatası", {self._metne_kodu(v, t)}, {S}, {C}, NULL);')
                return self._sarmala(on, f"({{ {' '.join(parcalar)} ((uint8_t)0); }})")
            varsayilan = f'"{c_egitim_metin_kacir("Doğrulama başarısız.")}"'
            if len(gecici) > 1:
                vm, mt = gecici[1]
                if isinstance(mt, BosDegerTur):
                    mesaj = varsayilan
                elif isinstance(mt, BelkiTur):
                    mesaj = f"({vm}.var_mi ? {self._metne_kodu(f'{vm}.deger', mt.ic_tur)} : {varsayilan})"
                else:
                    mesaj = self._metne_kodu(vm, mt)
            else:
                mesaj = varsayilan
            vk, kt = gecici[0]
            parcalar.append(f'if (!({self._dogruluk(vk, kt)})) p_egitim_tuzak("Doğrulama Hatası", {mesaj}, {S}, {C}, NULL);')
            return self._sarmala(on, f"({{ {' '.join(parcalar)} ((uint8_t)0); }})")

        if cagri in ("yerlesik_ters", "yerlesik_ekli"):
            lt = turler[0]
            lt_ic = belkisiz(lt)
            if cagri == "yerlesik_ters" and isinstance(lt_ic, MetinTur):
                ak = self._ifade_uret(args[0])
                if isinstance(lt, BelkiTur):
                    ak = self._belki_ac(ak, lt, "boş türü ters çevrilemez.",
                                        "'ters' işlevi yalnızca dizi ve metinler için geçerlidir. Örnek: ters([1, 2, 3]) veya ters(\"abc\")", S, C)
                return f"p_egitim_metin_ters({ak})"
            sonuc = self._tur(e)
            if not isinstance(sonuc, ListeTur):
                raise TurCikarimHatasi(f"'{cagri[9:]}' sonucu derlemede belirlenemedi", satir=S)
            r_elem = sonuc.eleman_turu
            r_tag = r_elem.etiket()
            if cagri == "yerlesik_ters":
                ogeler = [(args[0], self._ifade_uret(args[0]), lt)]
            else:
                ogeler = [(args[0], self._ifade_uret(args[0]), lt), (args[1], self._ifade_uret(args[1], r_elem), r_elem)]
            on, kodlar = self._sirala(ogeler)
            lk = kodlar[0]
            if isinstance(lt, BelkiTur):
                if cagri == "yerlesik_ters":
                    lk = self._belki_ac(lk, lt, "boş türü ters çevrilemez.",
                                        "'ters' işlevi yalnızca dizi ve metinler için geçerlidir. Örnek: ters([1, 2, 3]) veya ters(\"abc\")", S, C)
                else:
                    lk = self._belki_ac(lk, lt, "İlk argüman dizi olmalı, ancak boş verildi.",
                                        "'ekli(dizi, eleman)' veya 'dizi.ekli(eleman)' şeklinde kullan.", S, C)
            vs, vr, vi, vn, vx = (self._yeni_gecici(x) for x in ("ls", "lr", "i", "n", "x"))
            if isinstance(lt_ic, BosTur):
                kopya = ""
                kaynak = f"(void)({lk}); int64_t {vn} = 0;"
            else:
                val = self._donustur(f"{vs}->elemanlar[{vi}]", lt_ic.eleman_turu, r_elem)
                kaynak = f"{lt_ic.c_tur()} {vs} = ({lk}); int64_t {vn} = {vs} ? {vs}->uzunluk : 0;"
                if cagri == "yerlesik_ters":
                    kopya = f"for (int64_t {vi} = {vn} - 1; {vi} >= 0; {vi}--) p_liste_{r_tag}_ekle({vr}, {val});"
                else:
                    kopya = f"for (int64_t {vi} = 0; {vi} < {vn}; {vi}++) p_liste_{r_tag}_ekle({vr}, {val});"
            if cagri == "yerlesik_ekli":
                kaynak = f"{kaynak} {r_elem.c_tur()} {vx} = ({kodlar[1]});"
                kopya = f"{kopya} p_liste_{r_tag}_ekle({vr}, {vx});"
            return self._sarmala(on, f"({{ {kaynak} p_liste_{r_tag} *{vr} = p_liste_{r_tag}_yeni({vn} + 1); {kopya} {vr}; }})")

        if cagri == "yerlesik_bicimle":
            if any(belki_bos_mu(t) for t in turler):
                raise TurCikarimHatasi("biçimle() türü belirlenemeyen değerle derlemede desteklenmiyor", satir=S)
            self.ek_yardimcilar.setdefault("bicimle", C_BICIMLE)
            ogeler = [(a, self._ifade_uret(a), t) for a, t in zip(args, turler)]
            on, kodlar = self._sirala(ogeler)
            vs = [self._yeni_gecici("bc") for _ in args]
            bild = " ".join(f"{t.c_tur()} {v} = ({k}); (void){v};" for t, v, k in zip(turler, vs, kodlar))
            t0 = turler[0]
            sayi_mi = isinstance(t0, (TamTur, GercekTur, KesirTur))
            denetim = ""
            if len(args) > 1 and isinstance(turler[1], TamTur):
                denetim = f"p_bicimle_basamak_denetle({vs[1]}, {S}, {C});"
                if sayi_mi:
                    g = f"p_g_tamdan({vs[0]})" if isinstance(t0, TamTur) else (
                        f"p_g_kesirden({vs[0]}, {S}, {C})" if isinstance(t0, KesirTur) else vs[0])
                    metin = f"p_g_sabit_metin({g}, {vs[1]}, {S}, {C})"
                else:
                    m = c_egitim_metin_kacir(f"'biçimle' işlevinde basamak yalnız sayılarla kullanılabilir, {self._tur_tr_adi(t0)} verildi.")
                    ip = c_egitim_metin_kacir("Metni hizalamak için yalnız genişlik ver: biçimle(ad, genişlik: 10)")
                    metin = f'(p_egitim_tuzak("Çalışma Zamanı Hatası", "{m}", {S}, {C}, "{ip}"), "")'
            else:
                metin = self._metne_kodu(vs[0], t0)
            genislik = vs[2] if len(args) > 2 else "0"
            hizala = vs[3] if len(args) > 3 and isinstance(turler[3], MetinTur) else "NULL"
            return self._sarmala(on, f"({{ {bild} {denetim} p_bicimle({metin}, {1 if sayi_mi else 0}, {genislik}, {hizala}, {S}, {C}); }})")
        if cagri == "yerlesik_kirp":
            t = turler[0]
            if belki_bos_mu(t):
                raise TurCikarimHatasi("kırp() türü belirlenemeyen değerle derlemede desteklenmiyor", satir=S)
            ak = self._ifade_uret(args[0])
            if isinstance(t, BelkiTur):
                ak = self._belki_ac(ak, t, "Argüman bir metin olmalıdır.", None, S, C)
            return f"p_egitim_metin_kirp({ak})"

        if cagri == "yerlesik_yuvarla":
            t = turler[0]
            t_ic = belkisiz(t)
            b = e.yuvarla_basamak
            if isinstance(t_ic, BosTur):
                raise TurCikarimHatasi("yuvarla() türü belirlenemeyen değerle derlemede desteklenmiyor", satir=S)
            ak = self._ifade_uret(args[0])
            if isinstance(t, BelkiTur):
                ak = self._belki_ac(ak, t, "Yuvarlama için bir sayı gereklidir.", None, S, C)
            if isinstance(t_ic, KesirTur):
                ak = f"p_g_kesirden({ak}, {S}, {C})"  # yerlesik_yuvarla: önce _kesir_ondalik
            if isinstance(t_ic, TamTur):
                if b <= 0:
                    return f"p_egitim_yuvarla_tam({ak}, {b}LL, {S}, {C})"
                return f"p_g_yuvarla(p_g_tamdan({ak}), {b}LL, {S}, {C})"
            r = f"p_g_yuvarla({ak}, {b}LL, {S}, {C})"
            if b <= 0:
                return f'p_g_tam_yap({r}, "Yuvarlama", {S}, {C})'
            return r

        if cagri in ("yerlesik_ortalama", "yerlesik_carpim"):
            t = turler[0]
            t_ic = belkisiz(t)
            ad_tr = "ortalama" if cagri == "yerlesik_ortalama" else "çarpım"
            if isinstance(t_ic, BosTur):
                raise TurCikarimHatasi(f"{ad_tr}() türü belirlenemeyen değerle derlemede desteklenmiyor", satir=S)
            ak = self._ifade_uret(args[0])
            if isinstance(t, BelkiTur):
                ak = self._belki_ac(ak, t, f"'{ad_tr}' işlevi bir dizi bekliyor, boş verildi.", None, S, C)
            et = t_ic.eleman_turu
            vl, vi, va = (self._yeni_gecici(x) for x in ("ol", "i", "acc"))
            if isinstance(et, BosTur):
                # Öğe türü hiç belirlenmemiş liste çalışma anında boştur ([]): çarpım 1, ortalama yorumlayıcının hatası
                bilinmeyen = (f'p_egitim_tuzak("Çalışma Zamanı Hatası", "Bu liste derlenmiş programda henüz desteklenmiyor.", {S}, {C}, '
                              f'"Bu programı yorumlayıcıda çalıştırabilirsin: petek program.bal");')
                if cagri == "yerlesik_carpim":
                    return f"({{ {t_ic.c_tur()} {vl} = ({ak}); if ({vl} && {vl}->uzunluk > 0) {bilinmeyen} 1LL; }})"
                return (f'({{ {t_ic.c_tur()} {vl} = ({ak}); if (!{vl} || {vl}->uzunluk == 0) '
                        f'p_egitim_tuzak("Çalışma Zamanı Hatası", "Boş dizinin ortalaması hesaplanamaz.", {S}, {C}, NULL); '
                        f'{bilinmeyen} P_G_SIFIR; }})')
            if isinstance(et, KesirTur):
                self.ek_yardimcilar.setdefault("kesir_liste", C_KESIR_LISTE)
            if cagri == "yerlesik_ortalama":
                top = f"p_liste_{et.etiket()}_toplam({vl}, {S}, {C})"
                bolum = self._ikili_kod("/", top, et, f"{vl}->uzunluk", TamTur(), S, C, GercekTur())
                return (f'({{ {t_ic.c_tur()} {vl} = ({ak}); if (!{vl} || {vl}->uzunluk == 0) '
                        f'p_egitim_tuzak("Çalışma Zamanı Hatası", "Boş dizinin ortalaması hesaplanamaz.", {S}, {C}, NULL); {bolum}; }})')
            if isinstance(et, TamTur):
                bas, adim = "1", f"{va} = p_egitim_carp_tam({va}, {vl}->elemanlar[{vi}], {S}, {C});"
            elif isinstance(et, KesirTur):
                bas, adim = "p_kesir_tamdan(1)", f"{va} = p_kesir_carp({va}, {vl}->elemanlar[{vi}], {S}, {C});"
            else:
                bas, adim = "p_g_tamdan(1)", f"{va} = p_g_carp({va}, {vl}->elemanlar[{vi}], {S}, {C});"
            return (f"({{ {t_ic.c_tur()} {vl} = ({ak}); {et.c_tur()} {va} = {bas}; "
                    f"for (int64_t {vi} = 0; {vl} != NULL && {vi} < {vl}->uzunluk; {vi}++) {{ {adim} }} {va}; }})")

        if cagri in ("yerlesik_taban", "yerlesik_tavan", "yerlesik_pozitif_mi", "yerlesik_negatif_mi", "yerlesik_asal_mi"):
            t = turler[0]
            t_ic = belkisiz(t)
            if isinstance(t_ic, BosTur):
                raise TurCikarimHatasi(f"{cagri[9:]}() türü belirlenemeyen değerle derlemede desteklenmiyor", satir=S)
            ak = self._ifade_uret(args[0])
            if isinstance(t, BelkiTur):
                mesaj = {
                    "yerlesik_taban": "Argüman bir sayı olmalıdır.",
                    "yerlesik_tavan": "Argüman bir sayı olmalıdır.",
                    "yerlesik_pozitif_mi": "'pozitif_mi' işlevi bir sayı bekliyor, boş verildi.",
                    "yerlesik_negatif_mi": "'negatif_mi' işlevi bir sayı bekliyor, boş verildi.",
                    "yerlesik_asal_mi": "'asal_mı' işlevi bir sayı bekliyor, boş verildi.",
                }[cagri]
                ak = self._belki_ac(ak, t, mesaj, None, S, C)
            gercek = isinstance(t_ic, GercekTur)
            if isinstance(t_ic, KesirTur):
                if cagri in ("yerlesik_taban", "yerlesik_tavan"):
                    return f"p_kesir_{cagri[9:]}({ak})"
                if cagri in ("yerlesik_pozitif_mi", "yerlesik_negatif_mi"):
                    return f"(({ak}).p {'>' if cagri == 'yerlesik_pozitif_mi' else '<'} 0)"
                vk = self._yeni_gecici("ak")
                return f"({{ p_kesir {vk} = ({ak}); {vk}.q <= 1 && p_egitim_asal_mi_tam({vk}.p); }})"
            if cagri in ("yerlesik_taban", "yerlesik_tavan"):
                if not gercek:
                    return ak
                return f"p_g_{cagri[9:]}({ak}, {S}, {C})"
            if cagri in ("yerlesik_pozitif_mi", "yerlesik_negatif_mi"):
                op = ">" if cagri == "yerlesik_pozitif_mi" else "<"
                if gercek:
                    return f"(p_g_karsilastir({ak}, p_g_tamdan(0)) {op} 0)"
                return f"(({ak}) {op} 0)"
            if not gercek:
                return f"p_egitim_asal_mi_tam({ak})"
            vg = self._yeni_gecici("ag")
            return (f'({{ p_gercek {vg} = ({ak}); p_g_tam_mi({vg}) && '
                    f'p_egitim_asal_mi_tam(p_g_tam_yap({vg}, "Tam sayı 64 bit sınırını aştı.", {S}, {C})); }})')

        if cagri in ("yerlesik_tam_mi", "yerlesik_sayi_mi", "yerlesik_metin_mi", "yerlesik_dizi_mi",
                     "yerlesik_sozluk_mu", "yerlesik_mantik_mi"):
            t = turler[0]

            def sinama(kod, tt):
                if isinstance(tt, BosTur):
                    raise TurCikarimHatasi(f"{cagri[9:]}() türü belirlenemeyen değerle derlemede desteklenmiyor", satir=S)
                if isinstance(tt, DegerTur):
                    return {"yerlesik_tam_mi": f"({kod}.tur == P_D_SAYI && p_g_tam_mi({kod}.s))",
                            "yerlesik_sayi_mi": f"({kod}.tur == P_D_SAYI)", "yerlesik_metin_mi": f"({kod}.tur == P_D_METIN)"
                            }.get(cagri, "false")
                if cagri == "yerlesik_tam_mi":
                    if isinstance(tt, TamTur):
                        return "true"
                    if isinstance(tt, KesirTur):
                        return f"({kod}.q <= 1)"
                    return f"p_g_tam_mi({kod})" if isinstance(tt, GercekTur) else "false"
                sinif = {"yerlesik_sayi_mi": (TamTur, GercekTur, KesirTur), "yerlesik_metin_mi": (MetinTur,),
                         "yerlesik_dizi_mi": (ListeTur,), "yerlesik_sozluk_mu": (SozlukTur, KayitSozlukTur),
                         "yerlesik_mantik_mi": (MantikTur,)}[cagri]
                return "true" if isinstance(tt, sinif) else "false"

            ak = self._ifade_uret(args[0])
            v = self._yeni_gecici("tm")
            if isinstance(t, BelkiTur):
                return f"({{ {t.c_tur()} {v} = ({ak}); {v}.var_mi && ({sinama(f'{v}.deger', t.ic_tur)}); }})"
            return f"({{ {t.c_tur()} {v} = ({ak}); (void){v}; {sinama(v, t)}; }})"

        if cagri in ("yerlesik_bol", "yerlesik_birlestir", "yerlesik_degistir", "yerlesik_baslar_mi", "yerlesik_biter_mi"):
            ogeler = [(a, self._ifade_uret(a), t) for a, t in zip(args, turler)]
            on, kodlar = self._sirala(ogeler)
            t0 = turler[0]
            t0_ic = belkisiz(t0)
            if isinstance(t0_ic, BosTur):
                raise TurCikarimHatasi(f"{cagri[9:]}() türü belirlenemeyen değerle derlemede desteklenmiyor", satir=S)
            parcalar = []
            v0 = self._yeni_gecici("m")
            parcalar.append(f"{t0.c_tur()} {v0} = ({kodlar[0]});")
            digerleri = []
            for kod, t in zip(kodlar[1:], turler[1:]):
                v = self._yeni_gecici("p")
                parcalar.append(f"{t.c_tur()} {v} = ({kod});")
                digerleri.append((v, t))
            if cagri in ("yerlesik_baslar_mi", "yerlesik_biter_mi"):
                (vo, to), = digerleri
                fn = "p_egitim_metin_baslar" if cagri == "yerlesik_baslar_mi" else "p_egitim_metin_biter"
                on_kod = self._str_kodu(vo, to, S)
                if isinstance(t0, BelkiTur) and isinstance(t0.ic_tur, MetinTur):
                    sonuc = f"({v0}.var_mi && {fn}({v0}.deger, {on_kod}))"
                elif isinstance(t0, MetinTur):
                    sonuc = f"{fn}({v0}, {on_kod})"
                else:
                    sonuc = f"((void){v0}, (void){vo}, false)"
                return self._sarmala(on, f"({{ {' '.join(parcalar)} {sonuc}; }})")
            if cagri == "yerlesik_birlestir":
                if isinstance(t0, BelkiTur):
                    v0b = self._belki_ac(v0, t0, "İlk argüman bir dizi olmalıdır.", None, S, C)
                    parcalar.append(f"{t0_ic.c_tur()} {v0}_l = {v0b};")
                    v0 = f"{v0}_l"
                ay = self._str_kodu(*digerleri[0], S) if digerleri else '""'
                et = t0_ic.eleman_turu
                vm, vi, va = (self._yeni_gecici(x) for x in ("my", "i", "ay"))
                oge = self._metne_kodu(f"{v0}->elemanlar[{vi}]", et)
                parcalar += [f"const char *{va} = {ay};", f"p_metin_yapici {vm} = {{0}}; p_my_ekle(&{vm}, \"\");",
                             f"for (int64_t {vi} = 0; {v0} != NULL && {vi} < {v0}->uzunluk; {vi}++) {{ "
                             f"if ({vi}) p_my_ekle(&{vm}, {va}); p_my_ekle(&{vm}, {oge}); }}"]
                return self._sarmala(on, f"({{ {' '.join(parcalar)} (const char*){vm}.veri; }})")
            # böl / değiştir: ilk argüman metin olmalı
            mk = v0
            if isinstance(t0, BelkiTur):
                mk = self._belki_ac(v0, t0, "İlk argüman bir metin olmalıdır.", None, S, C)
            if cagri == "yerlesik_degistir":
                (ve, te), (vy, ty) = digerleri
                return self._sarmala(on, f"({{ {' '.join(parcalar)} p_egitim_metin_degistir({mk}, {self._str_kodu(ve, te, S)}, {self._str_kodu(vy, ty, S)}); }})")
            sonuc_t = self._tur(e)
            if not (isinstance(sonuc_t, ListeTur) and isinstance(sonuc_t.eleman_turu, MetinTur)):
                raise TurCikarimHatasi("böl() sonucu metin listesi dışında kullanılıyor (derlemede desteklenmiyor)", satir=S)
            if not digerleri or isinstance(digerleri[0][1], BosDegerTur):
                return self._sarmala(on, f"({{ {' '.join(parcalar)} p_egitim_metin_bol_bosluk({mk}); }})")
            va, ta = digerleri[0]
            if isinstance(ta, BelkiTur):
                ayrac_var, ayrac = f"({va}.var_mi && {va}.deger[0] != '\\0')", f"{va}.deger"
            else:
                ayrac_var, ayrac = f"({va}[0] != '\\0')", va
            return self._sarmala(on, f"({{ {' '.join(parcalar)} const char *{v0}_m = {mk}; "
                                     f"{ayrac_var} ? p_egitim_metin_bol({v0}_m, {ayrac}) : p_egitim_metin_bol_bosluk({v0}_m); }})")

        return None

    def _cagri_uret(self, e):
        cagri = getattr(e, "cagri_turu", None)
        args = self._cagri_argumanlari(e)
        if getattr(e, "kume_listesi", False) and args and isinstance(self._tur(args[0]), KumeTur):
            sarmal = KumeListesiDugumu(args[0], satir=getattr(args[0], "satir", 0), sutun=getattr(args[0], "sutun", 0))
            sarmal.cikarilan_tur = ListeTur(self._tur(args[0]).hucre)
            args = [sarmal] + args[1:]

        hz_cagri = self._hazir_tuzak_kodu(e.hedef) if isinstance(e.hedef, DegiskenDugumu) else ""

        if cagri == "belki_ufcs":
            # Boş olabilen kalıp alıcısında işlev/yerleşik adıyla çakışan o.m(...): alıcı bir kez hesaplanır; boşsa
            # m(o, ...) (UFCS), değilse kalıbın metodu ya da alanı (yorumlayıcıdaki gibi argümanlar alıcıdan sonra)
            gecici_dolu, gecici_bos, dolu_c, bos_c = e.belki_ufcs
            alici_d = e.hedef.hedef
            sonuc = self._tur(e)
            va = self._yeni_gecici("ua")
            on = f"{self._tur(alici_d).c_tur()} {va} = ({self._ifade_uret(alici_d)});"
            self._ortaklik_gecici_adlari[id(gecici_dolu)] = f"{va}.deger"
            # Yerleşiğe alıcı 'boş' olarak, kullanıcı işlevine boş olabilen kalıp olarak geçer
            self._ortaklik_gecici_adlari[id(gecici_bos)] = (
                "((uint8_t)0)" if isinstance(self._tur(gecici_bos), BosDegerTur) else va
            )
            tuzak = getattr(e, "belki_ufcs_tuzak", None)
            if tuzak is not None:
                # Yerleşik boşla her değerde hata verir: argümanlar hesaplanır, yorumlayıcının iletisiyle durulur
                mesaj, ipucu = tuzak
                parcalar = []
                for a in e.argumanlar:
                    ifade = a.deger if isinstance(a, AdliArgumanDugumu) else a
                    parcalar.append(f"(void)({self._ifade_uret(ifade)});")
                ip_k = f'"{c_egitim_metin_kacir(ipucu)}"' if ipucu else "NULL"
                parcalar.append(
                    f'p_egitim_tuzak("Çalışma Zamanı Hatası", "{c_egitim_metin_kacir(mesaj)}", {e.satir}, {e.sutun}, {ip_k});'
                )
                bos_k = f"({{ {' '.join(parcalar)} {self._ilk_deger(sonuc)}; }})"
            else:
                bos_k = self._ifade_uret(bos_c, sonuc)
            dolu_k = self._ifade_uret(dolu_c, sonuc)
            return f"({{ {on} (!{va}.var_mi) ? ({bos_k}) : ({dolu_k}); }})"

        if cagri == "nitelik_yok":
            n = e.hedef
            alici_t = self._tur(n.hedef)
            ak = self._ifade_uret(n.hedef)
            if isinstance(alici_t, BelkiTur):
                ak = self._belki_ac(ak, alici_t, "'boş' nesnesinde nitelik erişimi yapılamaz.", None, n.satir, n.sutun)
            return self._nitelik_yok_kodu(n.nitelik_yok_kalip, belkisiz(alici_t), ak, n.nitelik, n.satir, n.sutun, self._tur(e))

        if cagri == "tanimsiz":
            if isinstance(e.hedef, NitelikErisimDugumu):
                # x.ad(): ad hiçbir yerde tanımlı değil. Yorumlayıcı alıcıyı hesaplar, argümanlara geçmeden x.ad'ın
                # konumunda alıcının nitelik hatasını verir ('eklen'de tanımsız ad iletisini)
                alici_d = e.hedef.hedef
                at = self._tur(alici_d)
                va = self._yeni_gecici("ua")
                tuzak = None if e.hedef.nitelik == "eklen" else self._alici_nitelik_tuzagi(e, alici_d, va, at)
                if tuzak is not None:
                    return f"({{ {at.c_tur()} {va} = ({self._ifade_uret(alici_d)}); {tuzak} ({self._tur(e).c_tur()})0; }})"
                return (f"({{ (void)({self._ifade_uret(alici_d)}); {self._tanimsiz_tuzak(e, e.hedef.satir, e.hedef.sutun)}; "
                        f"({self._tur(e).c_tur()})0; }})")
            konum = e.hedef if isinstance(e.hedef, DegiskenDugumu) else e
            return f"({{ {self._tanimsiz_tuzak(e, konum.satir, konum.sutun)}; ({self._tur(e).c_tur()})0; }})"

        if cagri == "zincir_nitelik_tuzak":
            # a()ince(x.ad), x kalıp örneği değil: yorumlayıcı x.ad'ı değer olarak okurken (calisma.nitelik_al) alıcıyı
            # hesaplar, x.ad'ın konumunda nitelik hatası verir; UFCS'ye geçmez
            alici_d = e.hedef.hedef
            at = self._tur(alici_d)
            va = self._yeni_gecici("ua")
            tuzak = self._alici_nitelik_tuzagi(e, alici_d, va, at, deger_konumu=True)
            if tuzak is None:
                raise TurCikarimHatasi(
                    f"zincirdeki '.{e.hedef.nitelik}' işleyicisi bu alıcıyla derlemede desteklenmiyor", satir=e.satir
                )
            return f"({{ {at.c_tur()} {va} = ({self._ifade_uret(alici_d)}); {tuzak} {self._ilk_deger(self._tur(e))}; }})"

        if cagri == "sozluk_nokta_tuzak":
            # Sözlükte tanımsız adla nokta çağrısı (s.ad()): yorumlayıcı alıcıyı hesaplar, argümanlara geçmeden s.ad'ın
            # konumunda durur; boş olabilen sözlük boşsa nitelik hatasıyla (calisma.nitelik_al)
            S, C = e.hedef.satir, e.hedef.sutun
            mesaj, ipucu = e.sozluk_nokta_tuzak
            alici_k = self._belki_ac(self._ifade_uret(e.hedef.hedef), self._tur(e.hedef.hedef),
                                     "'boş' nesnesinde nitelik erişimi yapılamaz.", None, S, C)
            m_k, ip_k = c_egitim_metin_kacir(mesaj), c_egitim_metin_kacir(ipucu)
            return (f'({{ (void)({alici_k}); p_egitim_tuzak("Çalışma Zamanı Hatası", "{m_k}", {S}, {C}, "{ip_k}"); '
                    f'{self._ilk_deger(self._tur(e))}; }})')

        if cagri == "ortaklik_tuzak":
            S, C = e.satir, e.sutun
            mesaj, ipucu = e.ortaklik_tuzak
            parcalar = []
            if isinstance(e.hedef, NitelikErisimDugumu):
                alici_t = self._tur(e.hedef.hedef)
                alici_k = self._ifade_uret(e.hedef.hedef)
                if getattr(e, "ortaklik_alici_belki", False) and isinstance(alici_t, BelkiTur):
                    alici_k = self._belki_ac(alici_k, alici_t, "'boş' nesnesinde nitelik erişimi yapılamaz.", None, e.hedef.satir, e.hedef.sutun)
                parcalar.append(f"(void)({alici_k});")
            for a in e.argumanlar:
                ifade = a.deger if isinstance(a, AdliArgumanDugumu) else a
                parcalar.append(f"(void)({self._ifade_uret(ifade)});")
            m_k = c_egitim_metin_kacir(mesaj)
            ip_k = f'"{c_egitim_metin_kacir(ipucu)}"' if ipucu else "NULL"
            parcalar.append(f'p_egitim_tuzak("Çalışma Zamanı Hatası", "{m_k}", {S}, {C}, {ip_k});')
            sonuc_tur = self._tur(e)
            return f"({{ {' '.join(parcalar)} {self._ilk_deger(sonuc_tur)}; }})"

        if cagri == "ortaklik_alan":
            S, C = e.satir, e.sutun
            kok = e.ortaklik_kok
            kb = e.hedef_kalip
            c_alan = c_ad_parcasi(kok)
            alici_t = self._tur(e.hedef.hedef)
            alici_ic = belkisiz(alici_t)
            parcalar = []
            va0 = self._yeni_gecici("oa")
            parcalar.append(f"{alici_t.c_tur()} {va0} = ({self._ifade_uret(e.hedef.hedef)});")
            b_bilgiler = []
            for a in e.argumanlar:
                bt = self._tur(a)
                vb = self._yeni_gecici("oa")
                parcalar.append(f"{bt.c_tur()} {vb} = ({self._ifade_uret(a)}); (void){vb};")
                b_bilgiler.append((vb, bt))
            k0_kod = va0
            if isinstance(alici_t, BelkiTur):
                k0_kod = self._belki_ac(va0, alici_t, "'boş' nesnesinde nitelik erişimi yapılamaz.", None, e.hedef.satir, e.hedef.sutun)
            vk0 = self._yeni_gecici("ok")
            parcalar.append(f"{alici_ic.c_tur()} {vk0} = {k0_kod};")
            if kok in kb.kurucu_alan_adlari:
                a_kac = c_egitim_metin_kacir(kok)
                parcalar.append(f'if (!{vk0}->var_{c_alan}) p_{alici_ic.etiket()}_eksik_alan({vk0}, "{a_kac}", {S}, {C});')
            v0_t = kb.alan_turleri[kok]
            vv0 = self._yeni_gecici("ov")
            parcalar.append(f"{v0_t.c_tur()} {vv0} = {vk0}->a_{c_alan}; (void){vv0};")
            vs = self._yeni_gecici("os")
            parcalar.append(f"bool {vs} = true;")
            for vb, bt in b_bilgiler:
                bt_ic = belkisiz(bt)
                adim = []
                if isinstance(bt_ic, KalipTur):
                    kb_i = self.tc.kalip_bilgileri[bt_ic.ad]
                    bk_kod = self._belki_ac(vb, bt, "'boş' nesnesinde nitelik erişimi yapılamaz.", None, S, C) if isinstance(bt, BelkiTur) else vb
                    if kok in kb_i.alan_turleri:
                        vki = self._yeni_gecici("ok")
                        adim.append(f"{bt_ic.c_tur()} {vki} = {bk_kod};")
                        if kok in kb_i.kurucu_alan_adlari:
                            a_kac = c_egitim_metin_kacir(kok)
                            adim.append(f'if (!{vki}->var_{c_alan}) p_{bt_ic.etiket()}_eksik_alan({vki}, "{a_kac}", {S}, {C});')
                        vi_t = kb_i.alan_turleri[kok]
                        vvi = self._yeni_gecici("ov")
                        adim.append(f"{vi_t.c_tur()} {vvi} = {vki}->a_{c_alan};")
                        esit_k = self._ikili_kod("==", vv0, v0_t, vvi, vi_t, S, C)
                        adim.append(f"{vs} = ({esit_k});")
                    elif kok in kb_i.metotlar:
                        adim.append(f"(void)({bk_kod}); {vs} = false;")
                    else:
                        adim.append(f"(void)({self._nitelik_yok_kodu(kb_i, bt_ic, bk_kod, kok, S, C, MantikTur())});")
                elif isinstance(bt_ic, SozlukTur):
                    if isinstance(bt, BelkiTur):
                        adim.append(f"(void)({self._belki_ac(vb, bt, chr(39) + 'boş' + chr(39) + ' nesnesinde nitelik erişimi yapılamaz.', None, S, C)});")
                    m_k = c_egitim_metin_kacir(f'Sözlükte nokta erişimi desteklenmiyor; sözlük["{kok}"] yaz.')
                    ip_k = c_egitim_metin_kacir("Nokta erişimi yalnızca kalıp alanları, metotlar ve modüller içindir.")
                    adim.append(f'p_egitim_tuzak("Çalışma Zamanı Hatası", "{m_k}", {S}, {C}, "{ip_k}");')
                elif isinstance(bt_ic, BosDegerTur):
                    m_k = c_egitim_metin_kacir("'boş' nesnesinde nitelik erişimi yapılamaz.")
                    adim.append(f'p_egitim_tuzak("Çalışma Zamanı Hatası", "{m_k}", {S}, {C}, NULL);')
                else:
                    if isinstance(bt, BelkiTur):
                        adim.append(f"(void)({self._belki_ac(vb, bt, chr(39) + 'boş' + chr(39) + ' nesnesinde nitelik erişimi yapılamaz.', None, S, C)});")
                    t_ad = self._tur_adi_sabiti(bt_ic) or "değer"
                    m_k = c_egitim_metin_kacir(f"'{t_ad}' nesnesinde nitelik erişimi yapılamaz.")
                    adim.append(f'p_egitim_tuzak("Çalışma Zamanı Hatası", "{m_k}", {S}, {C}, NULL);')
                parcalar.append(f"if ({vs}) {{ {' '.join(adim)} }}")
            parcalar.append(f"{vs};")
            return f"({{ {' '.join(parcalar)} }})"

        if cagri == "ortaklik_islev":
            S, C = e.satir, e.sutun
            ufcs = getattr(e, "ortaklik_ufcs", False)
            aday_yer = e.ortaklik_aday_yer
            adli_yer = e.ortaklik_adli_yer
            cagrilar = e.ortaklik_cagrilar
            parcalar = []
            yer_esleme = {}
            aday_idx = 0
            adli_idx = 0
            if ufcs:
                at0 = self._tur(e.hedef.hedef)
                va0 = self._yeni_gecici("oa")
                parcalar.append(f"{at0.c_tur()} {va0} = ({self._ifade_uret(e.hedef.hedef)}); (void){va0};")
                yer_esleme[id(aday_yer[0])] = va0
                aday_idx = 1
            for a in e.argumanlar:
                if isinstance(a, AdliArgumanDugumu):
                    if adli_yer[adli_idx] is not None:
                        at = self._tur(a.deger)
                        va = self._yeni_gecici("oa")
                        parcalar.append(f"{at.c_tur()} {va} = ({self._ifade_uret(a.deger)}); (void){va};")
                        yer_esleme[id(adli_yer[adli_idx])] = va
                    adli_idx += 1
                else:
                    at = self._tur(a)
                    va = self._yeni_gecici("oa")
                    parcalar.append(f"{at.c_tur()} {va} = ({self._ifade_uret(a)}); (void){va};")
                    yer_esleme[id(aday_yer[aday_idx])] = va
                    aday_idx += 1
            eski_harita = dict(self._ortaklik_gecici_adlari)
            self._ortaklik_gecici_adlari.update(yer_esleme)
            try:
                r0_t = self._tur(cagrilar[0])
                vr0 = self._yeni_gecici("or")
                parcalar.append(f"{r0_t.c_tur()} {vr0} = ({self._ifade_uret(cagrilar[0])}); (void){vr0};")
                vs = self._yeni_gecici("os")
                parcalar.append(f"bool {vs} = true;")
                for ci in cagrilar[1:]:
                    ri_t = self._tur(ci)
                    vri = self._yeni_gecici("or")
                    ci_kod = self._ifade_uret(ci)
                    esit_k = self._ikili_kod("==", vr0, r0_t, vri, ri_t, S, C)
                    parcalar.append(f"if ({vs}) {{ {ri_t.c_tur()} {vri} = ({ci_kod}); (void){vri}; {vs} = ({esit_k}); }}")
                parcalar.append(f"{vs};")
            finally:
                self._ortaklik_gecici_adlari = eski_harita
            return f"({{ {' '.join(parcalar)} }})"

        if cagri == "baglama_hatasi":
            kod_bh = self._baglama_hatasi_kodu(e)
            return f"({{ {hz_cagri}{kod_bh}; }})" if hz_cagri else kod_bh

        if cagri == "kalip_kur" and getattr(e, "baglama", None) is not None:
            # Yorumlayıcı (KalipNesnesi): argümanlar, örnek + alan varsayılanları, kurucu varsayılanları, kurucu/alan ataması
            kb = e.hedef_kalip
            ornek = getattr(e, "secilen_ornek", None)
            plan = e.baglama
            k_tag = KalipTur(kb.ad, kb).etiket()
            vo = self._yeni_gecici("ko")
            parcalar, kaynaklar = self._plan_on_kodlari(plan)
            if hz_cagri:
                parcalar.insert(0, hz_cagri)
            parcalar.append(f"p_{k_tag} *{vo} = p_{k_tag}_yeni();")
            varsayilanlar = self._plan_varsayilan_kodlari(plan, parcalar)
            if ornek is not None:
                degerler = self._plan_degerleri(plan, kaynaklar, varsayilanlar, ornek.param_turleri[1:])
                parcalar.append(f"{ornek.c_fonk_adi}({', '.join([vo] + degerler)});")
            else:
                for alan_ad, (k, v) in zip(kb.bildirilen_alan_adlari, plan["parametre"]):
                    if k == "kaynak":
                        kod, t = kaynaklar[v]
                        parcalar.append(f"{vo}->a_{c_ad_parcasi(alan_ad)} = {self._donustur(kod, t, kb.alan_turleri[alan_ad])};")
            parcalar.append(f"{vo};")
            return f"({{ {' '.join(parcalar)} }})"

        if cagri == "kalip_kur":
            kb = e.hedef_kalip
            ornek = getattr(e, "secilen_ornek", None)
            k_tag = KalipTur(kb.ad, kb).etiket()
            vo = self._yeni_gecici("ko")
            if ornek is not None:
                parcalar = [hz_cagri] if hz_cagri else []
                arg_adlari = []
                for a, pt in zip(e.argumanlar, ornek.param_turleri[1:]):
                    va = self._yeni_gecici("ka")
                    parcalar.append(f"{pt.c_tur()} {va} = {self._ifade_uret(a, pt)};")
                    arg_adlari.append(va)
                parcalar.append(f"p_{k_tag} *{vo} = p_{k_tag}_yeni();")
                parcalar.append(f"{ornek.c_fonk_adi}({', '.join([vo] + arg_adlari)});")
                parcalar.append(f"{vo};")
                return f"({{ {' '.join(parcalar)} }})"
            parcalar = [hz_cagri] if hz_cagri else []
            atanacak = []
            for alan_ad, a in zip(kb.bildirilen_alan_adlari, e.argumanlar):
                ft = kb.alan_turleri[alan_ad]
                va = self._yeni_gecici("ka")
                parcalar.append(f"{ft.c_tur()} {va} = {self._ifade_uret(a, ft)};")
                atanacak.append((c_ad_parcasi(alan_ad), va))
            parcalar.append(f"p_{k_tag} *{vo} = p_{k_tag}_yeni();")
            for c_a, va in atanacak:
                parcalar.append(f"{vo}->a_{c_a} = {va};")
            parcalar.append(f"{vo};")
            return f"({{ {' '.join(parcalar)} }})"

        if cagri == "kalip_metot" and getattr(e, "baglama", None) is not None and not self._plan_sade_mi(e, e.baglama):
            # Bağlama planlı metot çağrısı: alıcı, argümanlar kaynak sırasıyla, varsayılanlar, çağrı
            ornek = e.secilen_ornek
            plan = e.baglama
            alici_turu = self._tur(e.hedef.hedef)
            va = self._yeni_gecici("ma")
            alici_kod = va
            if isinstance(alici_turu, BelkiTur):
                alici_kod = self._belki_ac(va, alici_turu, "'boş' nesnesinde nitelik erişimi yapılamaz.", None, e.hedef.satir, e.hedef.sutun)
            parcalar = [f"{alici_turu.c_tur()} {va} = ({self._ifade_uret(e.hedef.hedef)});"]
            on, kaynaklar = self._plan_on_kodlari(plan)
            parcalar.extend(on)
            varsayilanlar = self._plan_varsayilan_kodlari(plan, parcalar)
            vb = self._yeni_gecici("mb")
            parcalar.append(f"{ornek.param_turleri[0].c_tur()} {vb} = {alici_kod};")
            has_bu = bool(plan["parametre"]) and plan["parametre"][0][0] == "alici"
            p_turleri = ([ornek.param_turleri[0]] if has_bu else []) + list(ornek.param_turleri[1:])
            degerler = self._plan_degerleri(plan, kaynaklar, varsayilanlar, p_turleri, alici_kodu=vb)
            if has_bu:
                degerler = degerler[1:]
            return f"({{ {' '.join(parcalar)} {ornek.c_fonk_adi}({', '.join([vb] + degerler)}); }})"

        if cagri == "kalip_metot":
            ornek = e.secilen_ornek
            alici_turu = self._tur(e.hedef.hedef)
            alici_kod = self._ifade_uret(e.hedef.hedef)
            if isinstance(alici_turu, BelkiTur):
                alici_kod = self._belki_ac(alici_kod, alici_turu, "'boş' nesnesinde nitelik erişimi yapılamaz.", None, e.hedef.satir, e.hedef.sutun)
            ogeler = [(e.hedef.hedef, alici_kod, ornek.param_turleri[0])] + [
                (a, self._ifade_uret(a, pt), pt) for a, pt in zip(e.argumanlar, ornek.param_turleri[1:])
            ]
            on, kodlar = self._sirala(ogeler)
            return self._sarmala(on, f"{ornek.c_fonk_adi}({', '.join(kodlar)})")

        if cagri == "kalip_alan_cagri":
            hedef_turu = getattr(e, "hedef_islev_turu", None) or self._tur(e.hedef)
            hedef_ic = belkisiz(hedef_turu)
            hk = self._ifade_uret(e.hedef)
            if isinstance(hedef_turu, BelkiTur):
                # Yorumlayıcı alanı okuyunca çağrılabilir mi diye bakar, argümanları ancak ondan sonra değerlendirir:
                # boş denetimi alanın değerlendirildiği yerde (argümanlardan önce)
                S, C = self._islev_degil_konumu(e)
                msg = f"'{e.hedef.nitelik}' bir işlev değildir (boş türünde)."
                hk = self._belki_ac(hk, hedef_turu, msg, islev_degil_ipucu(), S, C)
            ogeler = [(e.hedef, hk, hedef_ic)] + [
                (a, self._ifade_uret(a, pt), pt) for a, pt in zip(e.argumanlar, hedef_ic.param_turleri)
            ]
            on, kodlar = self._sirala(ogeler)
            vfn = self._yeni_gecici("f")
            hk_kod = kodlar[0]
            cagri_args = [f"{vfn}->ortam"] + kodlar[1:]
            return self._sarmala(on, f"({{ {hedef_ic.c_tur()} {vfn} = {hk_kod}; {vfn}->fn({', '.join(cagri_args)}); }})")

        if cagri == "kullanici_islevi" and getattr(e, "baglama", None) is not None:
            # Bağlama planlı çağrı: (UFCS alıcısı) argümanlar kaynak sırasıyla, varsayılanlar, çağrı (parametre sırasıyla)
            ornek = e.secilen_ornek
            plan = e.baglama
            parcalar = [hz_cagri] if hz_cagri else []
            alici_kodu = None
            if isinstance(e.hedef, NitelikErisimDugumu):
                at = self._tur(e.hedef.hedef)
                alici_kodu = self._yeni_gecici("ua")
                parcalar.append(f"{at.c_tur()} {alici_kodu} = ({self._ifade_uret(e.hedef.hedef)});")
                alici_kodu = self._donustur(alici_kodu, at, ornek.param_turleri[0])
            on, kaynaklar = self._plan_on_kodlari(plan)
            parcalar.extend(on)
            varsayilanlar = self._plan_varsayilan_kodlari(plan, parcalar)
            degerler = self._plan_degerleri(plan, kaynaklar, varsayilanlar, ornek.param_turleri, alici_kodu=alici_kodu)
            return f"({{ {' '.join(parcalar)} {ornek.c_fonk_adi}({', '.join(degerler)}); }})"

        if cagri == "kullanici_islevi":
            ornek = e.secilen_ornek
            ogeler = [(a, self._ifade_uret(a, p_tur), p_tur) for a, p_tur in zip(args, ornek.param_turleri)]
            on, kodlar = self._sirala(ogeler)
            if hz_cagri:
                on = f"{hz_cagri} {on}" if on else hz_cagri
            return self._sarmala(on, f"{ornek.c_fonk_adi}({', '.join(kodlar)})")

        if cagri == "islev_degeri_bos":
            hedef_d = getattr(e, "ufcs_islev_hedef", None) or e.hedef
            parcalar = [f"(void)({self._ifade_uret(hedef_d)});"] + [f"(void)({self._ifade_uret(a)});" for a in args]
            return f"({{ {' '.join(parcalar)} 0LL; }})"

        if cagri == "islev_degeri":
            ufcs_d = getattr(e, "ufcs_islev_hedef", None)
            hedef_d = ufcs_d or e.hedef
            hedef_turu = getattr(e, "hedef_islev_turu", None) or self._tur(hedef_d)
            hedef_ic = belkisiz(hedef_turu)
            # Tür çıkarımı küresel işlev değerinin düz çağrısına da (f(x)) ufcs_islev_hedef notu düşer; alıcıyı öne alan
            # UFCS sırası yalnız gerçek x.f() sözdiziminde geçerlidir (düz çağrıda yorumlayıcı önce hedefi okur)
            ufcs_sira = ufcs_d is not None and bool(args) and isinstance(e.hedef, NitelikErisimDugumu)
            if isinstance(hedef_turu, BelkiTur):
                return self._belki_islev_degeri_cagri(e, hedef_d, hedef_turu, args, ufcs_sira)
            hk = self._ifade_uret(hedef_d)
            arg_ogeler = [
                (a, self._ifade_uret(a, pt), pt) for a, pt in zip(args, hedef_ic.param_turleri)
            ]
            if ufcs_sira:
                # UFCS değerlendirme sırası: önce alıcı (args[0]), sonra işlev hedefi, sonra kalan argümanlar
                ogeler = [arg_ogeler[0], (hedef_d, hk, hedef_turu)] + arg_ogeler[1:]
                on, kodlar = self._sirala(ogeler)
                hk_kod = kodlar[1]
                arg_kodlar = [kodlar[0]] + kodlar[2:]
            else:
                ogeler = [(hedef_d, hk, hedef_turu)] + arg_ogeler
                on, kodlar = self._sirala(ogeler)
                hk_kod = kodlar[0]
                arg_kodlar = kodlar[1:]
            vfn = self._yeni_gecici("f")
            cagri_args = [f"{vfn}->ortam"] + arg_kodlar
            return self._sarmala(on, f"({{ {hedef_ic.c_tur()} {vfn} = ({hk_kod}); {vfn}->fn({', '.join(cagri_args)}); }})")

        turler = [self._tur(a) for a in args]

        if cagri == "yerlesik_yazdir":
            parcalar = []
            gecici = []
            for arg in args:
                t = self._tur(arg)
                v = self._yeni_gecici("y")
                parcalar.append(f"{t.c_tur()} {v} = {self._ifade_uret(arg)};")
                gecici.append((v, t))
            for i, (v, t) in enumerate(gecici):
                if i:
                    parcalar.append("p_egitim_yazdir_bosluk();")
                parcalar.append(f"p_egitim_yazdir_{t.etiket()}({v});")
            parcalar.append("p_egitim_yazdir_satir_sonu();")
            return f"({{ {' '.join(parcalar)} ((uint8_t)0); }})"

        if cagri == "yerlesik_hata_yaz":
            parcalar = ["p_metin_yapici _hm = {0};"]
            gecici = []
            for arg in args:
                t = self._tur(arg)
                v = self._yeni_gecici("hy")
                parcalar.append(f"{t.c_tur()} {v} = {self._ifade_uret(arg)};")
                gecici.append((v, t))
            for i, (v, t) in enumerate(gecici):
                if i:
                    parcalar.append('p_my_ekle(&_hm, " ");')
                parcalar.append(f"p_my_ekle(&_hm, {self._metne_kodu(v, t)});")
            parcalar.append('p_my_ekle(&_hm, "\\n");')
            parcalar.append('if (_hm.veri) fputs(_hm.veri, stderr); fflush(stderr);')
            return f"({{ {' '.join(parcalar)} ((uint8_t)0); }})"

        if cagri == "yerlesik_bos_mu":
            return self._bos_mu_kodu(self._ifade_uret(args[0]), turler[0])

        if cagri == "ic_coz_denetle":
            # İndirgenmiş çoklu atama: a, b = kaynak -> $çN = kaynak; $çöz($çN, 2); a = $çN[1]; b = $çN[2]
            kt = turler[0]
            k_ic = belkisiz(kt)
            ak = self._ifade_uret(args[0])
            if isinstance(kt, BelkiTur):
                ak = self._belki_ac(ak, kt, "boş türü çoklu atamada çözülemez.",
                                    "Çoklu atamada sağ taraf virgüllü değerler (a, b = 1, 2) ya da uygun uzunlukta bir liste/metin olmalıdır.",
                                    e.satir, e.sutun)
            v = self._yeni_gecici("cz")
            if isinstance(k_ic, MetinTur):
                uz, metin_mi = f"p_egitim_metin_uzunluk({v})", 1
            elif isinstance(k_ic, ListeTur):
                uz, metin_mi = f"({v} ? {v}->uzunluk : 0)", 0
            else:
                raise TurCikarimHatasi(f"çoklu atamada {kt} türü çözülemez (yalnız dizi ve metin)", satir=e.satir)
            n = int(args[1].deger)
            return (f"({{ {k_ic.c_tur()} {v} = {ak}; p_egitim_coz_denetle((int64_t)({uz}), {n}LL, {metin_mi}, {e.satir}, {e.sutun}); "
                    f"((uint8_t)0); }})")

        if cagri == "ic_aralik_esles":
            # İndirgenmiş seçim aralığı $aralık(hedef, baş, bit): önce uçlar hesaplanır (yan etki ve hata sırası),
            # sonra türe göre karşılaştırma; uçlar karışıksa yorumlayıcının iletisiyle tuzak (calisma.secim_aralik_eslesir_mi)
            ht, bt, et = turler
            kodlar = [self._ifade_uret(a) for a in args]
            vh, vb, ve = (self._yeni_gecici("ar") for _ in range(3))
            on = (f"{ht.c_tur()} {vh} = {kodlar[0]}; {bt.c_tur()} {vb} = {kodlar[1]}; {et.c_tur()} {ve} = {kodlar[2]}; "
                  f"(void){vh}; (void){vb}; (void){ve};")

            def sayi_mi(t):
                return isinstance(t, (TamTur, GercekTur, KesirTur))
            if sayi_mi(bt) and sayi_mi(et):
                uyumlu = sayi_mi(ht)
            elif isinstance(bt, MetinTur) and isinstance(et, MetinTur):
                uyumlu = isinstance(ht, MetinTur)
            else:
                msg = c_egitim_metin_kacir("Seçim aralığının iki ucu da sayı veya ikisi de metin olmalıdır.")
                ip = c_egitim_metin_kacir('Örnek: 85 .. 100 veya "a" .. "z"')
                return f'({{ {on} p_egitim_tuzak("Çalışma Zamanı Hatası", "{msg}", {e.satir}, {e.sutun}, "{ip}"); ((uint8_t)0); }})'
            if not uyumlu:
                return f"({{ {on} ((uint8_t)0); }})"
            alt = self._ikili_kod("<=", vb, bt, vh, ht, e.satir, e.sutun)
            ust = self._ikili_kod("<=", vh, ht, ve, et, e.satir, e.sutun)
            return f"({{ {on} ((uint8_t)(({alt}) && ({ust}))); }})"

        if cagri == "yerlesik_deger_al":
            t = turler[0]
            arg_k = self._ifade_uret(args[0])
            msg = "'boş' olan bir 'belki' değerinden 'değer_al' ile değer alınamaz."
            ip = "Önce 'boş_mu(x)' ile denetle ya da 'x boşsa varsayılan' kullan."
            if isinstance(t, BosDegerTur):
                return f'({{ (void)({arg_k}); p_egitim_tuzak("Çalışma Zamanı Hatası", "{c_egitim_metin_kacir(msg)}", {e.satir}, {e.sutun}, "{c_egitim_metin_kacir(ip)}"); 0LL; }})'
            if isinstance(t, BelkiTur):
                return self._belki_ac(arg_k, t, msg, ip, e.satir, e.sutun)
            return arg_k

        if cagri == "yerlesik_uzunluk":
            t = turler[0]
            t_ic = belkisiz(t)
            if isinstance(t_ic, BosTur):
                return f"({{ (void)({self._ifade_uret(args[0])}); 0LL; }})"
            ak = self._ifade_uret(args[0])
            if isinstance(t, BelkiTur):
                ak = self._belki_ac(ak, t, "boş türünün uzunluğu bulunamaz.", "'uzunluk()' işlevi sadece metin, dizi, sözlük ve kümeler ile kullanılabilir.", e.satir, e.sutun)
            if isinstance(t_ic, MetinTur):
                return f"p_egitim_metin_uzunluk({ak})"
            if isinstance(t_ic, KayitSozlukTur):
                v = self._yeni_gecici("l")
                return f"({{ {t_ic.c_tur()} {v} = {ak}; {v} ? {len(t_ic.alanlar)}LL : 0LL; }})"
            v = self._yeni_gecici("l")
            return f"({{ {t_ic.c_tur()} {v} = {ak}; {v} ? {v}->uzunluk : 0; }})"

        if cagri == "yerlesik_ekle" and isinstance(belkisiz(turler[0]), KumeTur):
            lt = turler[0]
            lt_ic = belkisiz(lt)
            elem = lt_ic.eleman_turu
            ogeler = [(args[0], self._ifade_uret(args[0]), lt), (args[1], self._ifade_uret(args[1], elem), elem)]
            on, (lk, vk) = self._sirala(ogeler)
            if isinstance(lt, BelkiTur):
                lk = self._belki_ac(lk, lt, "İlk argüman dizi olmalı, ancak boş verildi.", "'ekle(dizi, eleman)' şeklinde kullan.", e.satir, e.sutun)
            vs = self._yeni_gecici("km")
            return self._sarmala(on, f"({{ {lt_ic.c_tur()} {vs} = ({lk}); p_{lt_ic.etiket()}_ekle({vs}, {vk}); {vs}; }})")

        if cagri == "yerlesik_cikar" and isinstance(belkisiz(turler[0]), KumeTur):
            lt = turler[0]
            lt_ic = belkisiz(lt)
            xt = turler[1]
            ogeler = [(args[0], self._ifade_uret(args[0]), lt), (args[1], self._ifade_uret(args[1]), xt)]
            on, (lk, xk) = self._sirala(ogeler)
            if isinstance(lt, BelkiTur):
                lk = self._belki_ac(lk, lt, "İlk argüman bir dizi veya sözlük olmalıdır.", None, e.satir, e.sutun)
            vs, vx = self._yeni_gecici("km"), self._yeni_gecici("kx")
            return self._sarmala(on, (
                f"({{ {lt_ic.c_tur()} {vs} = ({lk}); {xt.c_tur()} {vx} = ({xk}); "
                f"if (!p_{lt_ic.etiket()}_sil({vs}, {self._donustur(vx, xt, lt_ic.eleman_turu)})) {{ "
                f'p_egitim_tuzak("Çalışma Zamanı Hatası", p_egitim_metin_birlestir(p_egitim_metin_birlestir("Kümede \'", '
                f'{self._metne_kodu(vx, xt)}), "\' elemanı bulunamadı."), {e.satir}, {e.sutun}, '
                f'p_egitim_metin_birlestir("Mevcut elemanlar: ", p_egitim_metin_donustur_{lt_ic.etiket()}({vs}))); }} {vx}; }})'))

        if cagri == "yerlesik_ekle":
            lt = turler[0]
            lt_ic = belkisiz(lt)
            if isinstance(lt_ic, BosTur):
                ogeler = [(args[0], self._ifade_uret(args[0]), lt), (args[1], self._ifade_uret(args[1]), turler[1])]
                on, (lk, vk) = self._sirala(ogeler)
                return self._sarmala(on, f"({{ (void)({lk}); (void)({vk}); 0LL; }})")
            elem = lt_ic.eleman_turu if isinstance(lt_ic, ListeTur) else TamTur()
            ogeler = [(args[0], self._ifade_uret(args[0]), lt), (args[1], self._ifade_uret(args[1], elem), elem)]
            on, (lk, vk) = self._sirala(ogeler)
            if isinstance(lt, BelkiTur):
                lk = self._belki_ac(lk, lt, "İlk argüman dizi olmalı, ancak boş verildi.", "'ekle(dizi, eleman)' şeklinde kullan.", e.satir, e.sutun)
            return self._sarmala(on, f"p_liste_{elem.etiket()}_ekle({lk}, {vk})")

        if cagri == "yerlesik_cikar":
            lt = turler[0]
            lt_ic = belkisiz(lt)
            if isinstance(lt_ic, BosTur):
                ogeler = [(args[0], self._ifade_uret(args[0]), lt)]
                if len(args) > 1:
                    ogeler.append((args[1], self._ifade_uret(args[1]), turler[1]))
                on, kodlar = self._sirala(ogeler)
                degerler = " ".join(f"(void)({k});" for k in kodlar)
                return self._sarmala(on, f"({{ {degerler} 0LL; }})")
            if isinstance(lt_ic, SozlukTur):
                a_tur = lt_ic.anahtar_turu
                ogeler = [(args[0], self._ifade_uret(args[0]), lt)]
                if len(args) > 1:
                    ogeler.append((args[1], self._ifade_uret(args[1], a_tur), a_tur))
                on, kodlar = self._sirala(ogeler)
                sk = kodlar[0]
                if isinstance(lt, BelkiTur):
                    sk = self._belki_ac(sk, lt, "İlk argüman bir dizi veya sözlük olmalıdır.", None, e.satir, e.sutun)
                kk = kodlar[1] if len(kodlar) > 1 else self._donustur("-1LL", TamTur(), a_tur)
                return self._sarmala(on, f"p_{lt_ic.etiket()}_cikar({sk}, {kk}, {e.satir}, {e.sutun})")
            elem = lt_ic.eleman_turu if isinstance(lt_ic, ListeTur) else TamTur()
            ogeler = [(args[0], self._ifade_uret(args[0]), lt)]
            if len(args) > 1:
                ogeler.append((args[1], self._tam_kodu(args[1], "Dizi indeksi bir tamsayı olmalıdır.", e), TamTur()))
            on, kodlar = self._sirala(ogeler)
            lk = kodlar[0]
            if isinstance(lt, BelkiTur):
                lk = self._belki_ac(lk, lt, "İlk argüman bir dizi veya sözlük olmalıdır.", None, e.satir, e.sutun)
            idx = kodlar[1] if len(kodlar) > 1 else "-1"
            return self._sarmala(on, f"p_liste_{elem.etiket()}_cikar({lk}, {idx}, {e.satir}, {e.sutun})")

        if cagri == "yerlesik_al":
            st = turler[0]
            st_ic = belkisiz(st)
            kt = turler[1]
            vt = turler[2] if len(args) == 3 else BosDegerTur()
            sonuc_tur = self._tur(e)
            sk = self._ifade_uret(args[0])
            kk = self._ifade_uret(args[1])
            sirali_girdi = [(args[0], sk, st), (args[1], kk, kt)]
            if len(args) == 3:
                vk_raw = self._ifade_uret(args[2])
                sirali_girdi.append((args[2], vk_raw, vt))
            on, sirali = self._sirala(sirali_girdi)
            sk, kk = sirali[0], sirali[1]
            vk_raw = sirali[2] if len(args) == 3 else "((uint8_t)0)"
            vs_ham = self._yeni_gecici("sh")
            vk = self._yeni_gecici("k")
            hazir = f"{st.c_tur()} {vs_ham} = ({sk}); {kt.c_tur()} {vk} = ({kk}); "
            if len(args) == 3:
                vv = self._yeni_gecici("dv")
                hazir += f"{vt.c_tur()} {vv} = ({vk_raw}); "
                vv_sonuc = self._donustur(vv, vt, sonuc_tur)
            else:
                vv_sonuc = self._donustur("((uint8_t)0)", vt, sonuc_tur)
            sk_ac = self._belki_ac(vs_ham, st, "İlk argüman sözlük olmalı, ancak boş verildi.", 'Örnek: al(sözlük, "anahtar", 0)', e.satir, e.sutun) if isinstance(st, BelkiTur) else vs_ham
            if isinstance(st_ic, KayitSozlukTur):
                if getattr(e, "al_kesin_yok", False):
                    return self._sarmala(on, f"({{ {hazir}(void)({sk_ac}); (void)({vk}); {vv_sonuc}; }})")
                c_ad, alan_t = st_ic.alan_bul(args[1].deger)
                vd_sonuc = self._donustur(f"({sk_ac})->{c_ad}", alan_t, sonuc_tur)
                vv_at = f"(void){vv}; " if len(args) == 3 else ""
                return self._sarmala(on, f"({{ {hazir}(void){vk}; {vv_at}{vd_sonuc}; }})")
            if getattr(e, "al_kesin_yok", False) or isinstance(st_ic, BosTur) or isinstance(st_ic.anahtar_turu, BosTur):
                return self._sarmala(on, f"({{ {hazir}(void)({sk_ac}); (void)({vk}); {vv_sonuc}; }})")
            vs = self._yeni_gecici("soz")
            vgi = self._yeni_gecici("gi")
            ka_tur = st_ic.anahtar_turu
            vd_sonuc = self._donustur(f"{vs}->girdiler[{vgi}].deger", st_ic.deger_turu, sonuc_tur)
            if self._donusturulebilir_mi(kt, ka_tur):
                k_conv = self._donustur(vk, kt, ka_tur)
                govde = (
                    f"{hazir}{st_ic.c_tur()} {vs} = ({sk_ac}); "
                    f"int64_t {vgi} = p_{st_ic.etiket()}_bul_slot({vs}, {k_conv}); "
                    f"{vgi} >= 0 ? ({vd_sonuc}) : ({vv_sonuc});"
                )
            else:
                vi = self._yeni_gecici("i")
                esit = self._ikili_kod("==", f"{vs}->girdiler[{vi}].anahtar", ka_tur, vk, kt, e.satir, e.sutun)
                govde = (
                    f"{hazir}{st_ic.c_tur()} {vs} = ({sk_ac}); int64_t {vgi} = -1; "
                    f"for (int64_t {vi} = 0; {vs} != NULL && {vi} < {vs}->girdi_sayisi; {vi}++) {{ "
                    f"if ({vs}->girdiler[{vi}].dolu && ({esit})) {{ {vgi} = {vi}; break; }} }} "
                    f"{vgi} >= 0 ? ({vd_sonuc}) : ({vv_sonuc});"
                )
            return self._sarmala(on, f"({{ {govde} }})")

        if cagri in ("yerlesik_anahtarlar", "yerlesik_degerler"):
            st = turler[0]
            st_ic = belkisiz(st)
            sonuc_tur = self._tur(e)
            r_elem = sonuc_tur.eleman_turu if isinstance(sonuc_tur, ListeTur) else TamTur()
            r_tag = r_elem.etiket()
            ak = self._ifade_uret(args[0])
            if isinstance(st_ic, BosTur):
                return f"({{ (void)({ak}); p_liste_{r_tag}_yeni(0); }})"
            if isinstance(st, BelkiTur):
                ak = self._belki_ac(ak, st, "İlk argüman sözlük olmalı, ancak boş verildi.", None, e.satir, e.sutun)
            if isinstance(st_ic, KayitSozlukTur):
                return f"({{ (void)({ak}); p_{st_ic.etiket()}_anahtarlar(); }})"
            vs, vr, vi = self._yeni_gecici("soz"), self._yeni_gecici("res"), self._yeni_gecici("i")
            alan = "anahtar" if cagri == "yerlesik_anahtarlar" else "deger"
            kaynak_t = st_ic.anahtar_turu if cagri == "yerlesik_anahtarlar" else st_ic.deger_turu
            val_c = self._donustur(f"{vs}->girdiler[{vi}].{alan}", kaynak_t, r_elem)
            return (
                f"({{ {st_ic.c_tur()} {vs} = ({ak}); p_liste_{r_tag} *{vr} = p_liste_{r_tag}_yeni({vs} ? {vs}->uzunluk : 8); "
                f"for (int64_t {vi} = 0; {vs} != NULL && {vi} < {vs}->girdi_sayisi; {vi}++) {{ "
                f"if ({vs}->girdiler[{vi}].dolu) p_liste_{r_tag}_ekle({vr}, {val_c}); }} {vr}; }})"
            )

        if cagri == "yerlesik_toplam":
            t = turler[0]
            t_ic = belkisiz(t)
            if isinstance(t_ic, BosTur):
                return f"({{ (void)({self._ifade_uret(args[0])}); 0LL; }})"
            ak = self._ifade_uret(args[0])
            if isinstance(t, BelkiTur):
                ak = self._belki_ac(ak, t, "'toplam' işlevi bir dizi bekliyor, boş verildi.", None, e.satir, e.sutun)
            if isinstance(t_ic.eleman_turu, KesirTur):
                self.ek_yardimcilar.setdefault("kesir_liste", C_KESIR_LISTE)
            return f"p_liste_{t_ic.eleman_turu.etiket()}_toplam({ak}, {e.satir}, {e.sutun})"

        if cagri in ("yerlesik_en_buyuk", "yerlesik_en_kucuk"):
            yon = "buyuk" if cagri == "yerlesik_en_buyuk" else "kucuk"
            ad_tr = "en_büyük" if cagri == "yerlesik_en_buyuk" else "en_küçük"
            if len(args) == 1:
                t = turler[0]
                t_ic = belkisiz(t)
                if isinstance(t_ic, BosTur):
                    return f"({{ (void)({self._ifade_uret(args[0])}); 0LL; }})"
                ak = self._ifade_uret(args[0])
                if isinstance(t, BelkiTur):
                    ak = self._belki_ac(ak, t, f"boş türü üzerinde '{ad_tr}' yapılamaz.", f"'{ad_tr}()' dizi veya metin ile kullanılır.", e.satir, e.sutun)
                if isinstance(t_ic.eleman_turu, KesirTur):
                    self.ek_yardimcilar.setdefault("kesir_liste", C_KESIR_LISTE)
                return f"p_liste_{t_ic.eleman_turu.etiket()}_en_{yon}({ak}, {e.satir}, {e.sutun})"
            sonuc = self._tur(e)
            ad = f"p_g_en_{yon}" if isinstance(sonuc, GercekTur) else (
                f"p_kesir_en_{yon}" if isinstance(sonuc, KesirTur) else f"p_egitim_en_{yon}_tam")
            on, kodlar = self._sirala([(a, self._ifade_uret(a, sonuc), sonuc) for a in args])
            return self._sarmala(on, f"{ad}({kodlar[0]}, {kodlar[1]})")

        if cagri == "yerlesik_mutlak":
            t = turler[0]
            t_ic = belkisiz(t)
            ak = self._ifade_uret(args[0])
            if isinstance(t, BelkiTur):
                ak = self._belki_ac(ak, t, "Mutlak değer için bir sayı gereklidir.", None, e.satir, e.sutun)
            if isinstance(t_ic, GercekTur):
                return f"p_g_mutlak({ak}, {e.satir}, {e.sutun})"
            if isinstance(t_ic, KesirTur):
                return f"p_kesir_mutlak({ak}, {e.satir}, {e.sutun})"
            return f"p_egitim_mutlak_tam({ak}, {e.satir}, {e.sutun})"

        if cagri == "yerlesik_karekok":
            t = turler[0]
            ak = self._ifade_uret(args[0])
            if isinstance(t, BelkiTur):
                ak = self._belki_ac(ak, t, "Karekök için bir sayı gereklidir.", None, e.satir, e.sutun)
            if isinstance(belkisiz(t), KesirTur):
                ak = f"p_g_kesirden({ak}, {e.satir}, {e.sutun})"
            ak = self._donustur(ak, belkisiz(t), GercekTur())
            return f"p_g_karekok({ak}, {e.satir}, {e.sutun})"

        if cagri in ("yerlesik_cift_mi", "yerlesik_tek_mi"):
            t = turler[0]
            t_ic = belkisiz(t)
            ad_tr = "çift_mi" if cagri == "yerlesik_cift_mi" else "tek_mi"
            ak = self._ifade_uret(args[0])
            if isinstance(t, BelkiTur):
                ak = self._belki_ac(ak, t, f"'{ad_tr}' işlevi bir sayı bekliyor, boş verildi.", None, e.satir, e.sutun)
            if isinstance(t_ic, GercekTur):
                ad = "p_g_cift_mi" if cagri == "yerlesik_cift_mi" else "p_g_tek_mi"
                return f"{ad}({ak})"
            if isinstance(t_ic, KesirTur):
                return f"p_kesir_{'cift' if cagri == 'yerlesik_cift_mi' else 'tek'}_mi({ak})"
            ad = "p_egitim_cift_mi" if cagri == "yerlesik_cift_mi" else "p_egitim_tek_mi"
            return f"{ad}({ak})"

        if cagri == "yerlesik_metin":
            return f"p_egitim_metin_donustur_{turler[0].etiket()}({self._ifade_uret(args[0])})"

        if cagri == "yerlesik_sayi":
            t = turler[0]
            t_ic = belkisiz(t)
            ak = self._ifade_uret(args[0])
            if isinstance(t, BelkiTur):
                ak = self._belki_ac(ak, t, "boş türü sayıya dönüştürülemez.", None, e.satir, e.sutun)
            if isinstance(t_ic, MetinTur):
                return f"p_g_sayi_coz({ak}, {e.satir}, {e.sutun})"
            if isinstance(t_ic, KesirTur):
                return f"p_g_kesirden({ak}, {e.satir}, {e.sutun})"
            if isinstance(t_ic, DegerTur):
                return f"p_deger_sayiya({ak}, {e.satir}, {e.sutun})"
            return ak

        if cagri in ("yerlesik_oku", "yerlesik_sayi_oku"):
            if args:
                istem = self._ifade_uret(args[0])
                if isinstance(turler[0], (TamTur, BosTur)):
                    istem = f"p_egitim_metin_donustur_tam({istem})"
            else:
                istem = '""'
            if cagri == "yerlesik_oku":
                return f"p_egitim_oku({istem})"
            return f"p_egitim_sayi_oku({istem}, {e.satir}, {e.sutun})"

        if cagri == "yerlesik_rastgele":
            mesaj = "'rastgele' işlevinin sınırları tamsayı olmalıdır."
            on, kodlar = self._sirala([(a, self._tam_kodu(a, mesaj, e), TamTur()) for a in args])
            return self._sarmala(on, f"p_egitim_rastgele({kodlar[0]}, {kodlar[1]})")

        if cagri == "yerlesik_aralik":
            mesaj = "Aralık parametreleri tamsayı olmalıdır."
            ogeler = [(a, self._tam_kodu(a, mesaj, e), TamTur()) for a in args]
            on, kodlar = self._sirala(ogeler)
            adim = kodlar[2] if len(kodlar) > 2 else "1"
            return self._sarmala(on, self._aralik_kodu(kodlar[0], kodlar[1], adim, self._tur(e), e.satir, e.sutun))

        uc = self._asama31a_cagri(cagri, e, args, turler)
        if uc is not None:
            return uc

        if cagri in ("yerlesik_esle", "yerlesik_suz", "yerlesik_suzul"):
            ad_tr = {"yerlesik_esle": "eşle", "yerlesik_suz": "süz", "yerlesik_suzul": "süzül"}[cagri]
            ornek_ip = {
                "yerlesik_esle": "Örnek: eşle(sayılar, n => n * 2)",
                "yerlesik_suz": "Örnek: süz(notlar, n => n >= 50)",
                "yerlesik_suzul": "Örnek: süz(notlar, n => n >= 50)",
            }[cagri]
            kt, ft = turler[0], turler[1]
            kt_ic, ft_ic = belkisiz(kt), belkisiz(ft)
            ogeler = [(args[0], self._ifade_uret(args[0]), kt), (args[1], self._ifade_uret(args[1]), ft)]
            on, (kk, fk) = self._sirala(ogeler)
            sonuc_tur = self._tur(e)
            if isinstance(kt_ic, BosTur) or isinstance(ft_ic, BosTur):
                if cagri == "yerlesik_suzul":
                    return self._sarmala(on, f"({{ (void)({kk}); (void)({fk}); ({sonuc_tur.c_tur()}){self._ilk_deger(sonuc_tur)}; }})")
                r_tag = sonuc_tur.eleman_turu.etiket() if isinstance(sonuc_tur, ListeTur) else "tam"
                return self._sarmala(on, f"({{ (void)({kk}); (void)({fk}); p_liste_{r_tag}_yeni(0); }})")
            if isinstance(kt, BelkiTur):
                if cagri == "yerlesik_suzul":
                    kk = self._belki_ac(kk, kt, "'süzül' işlevi yalnızca dizi üzerinde çalışır, boş verildi.", "Metin gibi değişmez türler için 'süz()' kullanabilirsin.", e.satir, e.sutun)
                else:
                    kk = self._belki_ac(kk, kt, f"boş türü üzerinde '{ad_tr}' yapılamaz.", f"'{ad_tr}()' dizi veya metin ile kullanılır.", e.satir, e.sutun)
            if isinstance(ft, BelkiTur):
                fn_ad_err = "süz" if cagri == "yerlesik_suzul" else ad_tr
                fk = self._belki_ac(fk, ft, f"'{fn_ad_err}' işlevinin ikinci argümanı bir işlev olmalıdır, boş verildi.", ornek_ip, e.satir, e.sutun)
            vk, vf, vi, vn, vr = (self._yeni_gecici(x) for x in ("kol", "fn", "i", "n", "res"))
            elem_t = MetinTur() if isinstance(kt_ic, MetinTur) else kt_ic.eleman_turu
            param_t = ft_ic.param_turleri[0]
            if cagri == "yerlesik_esle":
                r_elem = sonuc_tur.eleman_turu
                r_tag = r_elem.etiket()
                parcalar = [f"{kt_ic.c_tur()} {vk} = ({kk});", f"{ft_ic.c_tur()} {vf} = ({fk});", f"p_liste_{r_tag} *{vr} = p_liste_{r_tag}_yeni(16);"]
                if isinstance(kt_ic, MetinTur):
                    ve = self._yeni_gecici("el")
                    parcalar += [
                        f"int64_t {vn} = p_egitim_metin_uzunluk({vk});",
                        f"for (int64_t {vi} = 0; {vi} < {vn}; {vi}++) {{",
                        f"const char *{ve} = p_egitim_metin_indeks({vk}, {vi}, {e.satir}, {e.sutun});",
                        f"p_liste_{r_tag}_ekle({vr}, {self._donustur(f'{vf}->fn({vf}->ortam, {self._donustur(ve, elem_t, param_t)})', ft_ic.donus_turu, r_elem)}); }}",
                    ]
                else:
                    arg_c = self._donustur(f"{vk}->elemanlar[{vi}]", elem_t, param_t)
                    parcalar += [
                        f"for (int64_t {vi} = 0; {vk} != NULL && {vi} < {vk}->uzunluk; {vi}++) {{",
                        f"p_liste_{r_tag}_ekle({vr}, {self._donustur(f'{vf}->fn({vf}->ortam, {arg_c})', ft_ic.donus_turu, r_elem)}); }}",
                    ]
                return self._sarmala(on, f"({{ {' '.join(parcalar)} {vr}; }})")
            # süz / süzül
            r_elem = sonuc_tur.eleman_turu if isinstance(sonuc_tur, ListeTur) else elem_t
            r_tag = r_elem.etiket()
            parcalar = [f"{kt_ic.c_tur()} {vk} = ({kk});", f"{ft_ic.c_tur()} {vf} = ({fk});", f"p_liste_{r_tag} *{vr} = p_liste_{r_tag}_yeni(16);"]
            if isinstance(kt_ic, MetinTur):
                ve = self._yeni_gecici("el")
                kos = self._dogruluk(f"{vf}->fn({vf}->ortam, {self._donustur(ve, elem_t, param_t)})", ft_ic.donus_turu)
                parcalar += [
                    f"int64_t {vn} = p_egitim_metin_uzunluk({vk});",
                    f"for (int64_t {vi} = 0; {vi} < {vn}; {vi}++) {{",
                    f"const char *{ve} = p_egitim_metin_indeks({vk}, {vi}, {e.satir}, {e.sutun});",
                    f"if ({kos}) p_liste_{r_tag}_ekle({vr}, {self._donustur(ve, elem_t, r_elem)}); }}",
                ]
            else:
                ve = self._yeni_gecici("el")
                kos = self._dogruluk(f"{vf}->fn({vf}->ortam, {self._donustur(ve, elem_t, param_t)})", ft_ic.donus_turu)
                parcalar += [
                    f"for (int64_t {vi} = 0; {vk} != NULL && {vi} < {vk}->uzunluk; {vi}++) {{",
                    f"{elem_t.c_tur()} {ve} = {vk}->elemanlar[{vi}];",
                    f"if ({kos}) p_liste_{r_tag}_ekle({vr}, {self._donustur(ve, elem_t, r_elem)}); }}",
                ]
            if cagri == "yerlesik_suzul":
                parcalar += [f"if ({vk}) {{ {vk}->elemanlar = {vr}->elemanlar; {vk}->uzunluk = {vr}->uzunluk; {vk}->kapasite = {vr}->kapasite; }}"]
                return self._sarmala(on, f"({{ {' '.join(parcalar)} {vk}; }})")
            return self._sarmala(on, f"({{ {' '.join(parcalar)} {vr}; }})")

        if cagri in ("yerlesik_hepsi_mi", "yerlesik_herhangi_mi"):
            hepsi = (cagri == "yerlesik_hepsi_mi")
            ad_tr = "hepsi_mi" if hepsi else "herhangi_mi"
            kt = turler[0]
            kt_ic = belkisiz(kt)
            has_fn = len(args) == 2 and not isinstance(turler[1], BosDegerTur)
            ft = turler[1] if has_fn else None
            ft_ic = belkisiz(ft) if has_fn else None
            ogeler = [(args[0], self._ifade_uret(args[0]), kt)]
            if len(args) == 2:
                ogeler.append((args[1], self._ifade_uret(args[1]), turler[1]))
            on, kodlar = self._sirala(ogeler)
            kk = kodlar[0]
            if isinstance(kt_ic, BosTur) or (has_fn and isinstance(ft_ic, BosTur)):
                bos_atla = " ".join(f"(void)({k});" for k in kodlar)
                return self._sarmala(on, f"({{ {bos_atla} {'true' if hepsi else 'false'}; }})")
            if isinstance(kt, BelkiTur):
                kk = self._belki_ac(kk, kt, f"boş türü üzerinde '{ad_tr}' yapılamaz.", f"'{ad_tr}()' dizi veya metin ile kullanılır.", e.satir, e.sutun)
            vk, vi, vn, vr, ve = (self._yeni_gecici(x) for x in ("kol", "i", "n", "res", "el"))
            elem_t = MetinTur() if isinstance(kt_ic, MetinTur) else kt_ic.eleman_turu
            parcalar = [f"{kt_ic.c_tur()} {vk} = ({kk});", f"bool {vr} = {'true' if hepsi else 'false'};"]
            if len(args) == 2 and not has_fn:
                parcalar.append(f"(void)({kodlar[1]});")
            if has_fn:
                vf = self._yeni_gecici("fn")
                parcalar.append(f"{ft.c_tur()} {vf} = ({kodlar[1]});")
                param_t = ft_ic.param_turleri[0]
                if isinstance(ft, BelkiTur):
                    dog_fn = self._dogruluk(f"{vf}.deger->fn({vf}.deger->ortam, {self._donustur(ve, elem_t, param_t)})", ft_ic.donus_turu)
                    dog_yok = self._dogruluk(ve, elem_t)
                    test_c = f"({vf}.var_mi ? ({dog_fn}) : ({dog_yok}))"
                else:
                    test_c = self._dogruluk(f"{vf}->fn({vf}->ortam, {self._donustur(ve, elem_t, param_t)})", ft_ic.donus_turu)
            else:
                test_c = self._dogruluk(ve, elem_t)
            kir_kos = f"(!({test_c}))" if hepsi else f"({test_c})"
            kir_val = "false" if hepsi else "true"
            if isinstance(kt_ic, MetinTur):
                parcalar += [
                    f"int64_t {vn} = p_egitim_metin_uzunluk({vk});",
                    f"for (int64_t {vi} = 0; {vi} < {vn}; {vi}++) {{",
                    f"const char *{ve} = p_egitim_metin_indeks({vk}, {vi}, {e.satir}, {e.sutun});",
                    f"if {kir_kos} {{ {vr} = {kir_val}; break; }} }}",
                ]
            else:
                parcalar += [
                    f"for (int64_t {vi} = 0; {vk} != NULL && {vi} < {vk}->uzunluk; {vi}++) {{",
                    f"{elem_t.c_tur()} {ve} = {vk}->elemanlar[{vi}];",
                    f"if {kir_kos} {{ {vr} = {kir_val}; break; }} }}",
                ]
            return self._sarmala(on, f"({{ {' '.join(parcalar)} {vr}; }})")

        raise TurCikarimHatasi(f"bu çağrı için C üretilemedi ({cagri})", satir=getattr(e, "satir", None))


def c_uret_egitim_ayrintili(kaynak_kod, dosya_adi="<kod>", hizli_gercek=False, uyarilar=None, renkli=None):
    """Eğitim kipi kaynağından (C kaynak kodu, libmpdec'e bağlanmalı mı) üretir. uyarilar bir liste ise yorumlayıcının
    uyarıları (boş aralık, işlevde küresel değiştirme) onun biçimiyle metin olarak eklenir; standart hataya yazılacakları
    için renkli verilmezse renkli_mi() karar verir."""
    from petek.belirtec import SozcukCozumleyici
    from petek.ayristirici import SozdizimCozumleyici

    b_list = SozcukCozumleyici(kaynak_kod, dosya_adi=dosya_adi).belirtecleri_al()
    ast = SozdizimCozumleyici(b_list, kaynak_kod=kaynak_kod, dosya_adi=dosya_adi).ayristir()
    akis = io.StringIO()
    r = renkli_mi() if renkli is None else renkli
    if uyarilar is not None:
        # Yorumlayıcı da programı çalıştırmadan önce aynı taramayı yapar (modüller genişletilmeden: ana dosya)
        from petek.calisma import bos_aralik_taramasi
        bos_aralik_taramasi(ast, dosya_adi=dosya_adi, uyari_akisi=akis, renkli=r)
    tc = TurCikarici(ast, kaynak_kod=kaynak_kod, dosya_adi=dosya_adi).cikar()
    ureteci = CEgitimUretici(ast, tc, dosya_adi=dosya_adi, kaynak_kod=kaynak_kod, hizli_gercek=hizli_gercek)
    c_kod = ureteci.uret()
    if uyarilar is not None:
        from petek.calisma import kapsam_uyarisi_yaz
        for dosya, satir, ad in ureteci.kapsam_uyarilari:
            kapsam_uyarisi_yaz(ad, dosya_adi=dosya, satir=satir, uyari_akisi=akis, renkli=r)
        if akis.getvalue():
            uyarilar.append(akis.getvalue())
    return c_kod, ureteci.mpdec_gerekir


def c_uret_egitim(kaynak_kod, dosya_adi="<kod>", hizli_gercek=False):
    """
    Petek eğitim kipi kaynak kodunu analiz eder, tür çıkarımı yapar
    ve bağımsız tek bir C11 (.c) metni üretir.
    Hata durumunda TurCikarimHatasi veya PetekHatasi fırlatır.
    """
    from petek.belirtec import SozcukCozumleyici
    from petek.ayristirici import SozdizimCozumleyici

    b_list = SozcukCozumleyici(kaynak_kod, dosya_adi=dosya_adi).belirtecleri_al()
    ast = SozdizimCozumleyici(b_list, kaynak_kod=kaynak_kod, dosya_adi=dosya_adi).ayristir()

    return c_uret_egitim_ayrintili(kaynak_kod, dosya_adi=dosya_adi, hizli_gercek=hizli_gercek)[0]


def derle_egitim_cli(dosya_yolu, cikti=None, c_birak=False, hizli_gercek=False):
    """
    'petek derle' komutunu eğitim kipi dosyaları için çalıştırır.
    - C kodu üretilir ve gcc/clang ile derlenir.
    - c_birak False ise üretilen C dosyası silinir.
    - Derlenemeyen programda 'Bu program henüz derlenemiyor: <neden> (Satır N)' yazar.
    - Çıkış kodu: 0 (başarı), 1 (hata).
    """
    if not os.path.exists(dosya_yolu):
        print(f"{boya('[Hata]', '1;31', renkli_mi())} '{dosya_yolu}' dosyası bulunamadı.", file=sys.stderr)
        return 1

    try:
        with open(dosya_yolu, "r", encoding="utf-8") as f:
            kaynak_kod = f.read()
    except Exception as e:
        print(f"{boya('[Dosya Okuma Hatası]', '1;31', renkli_mi())} {dosya_hatasi_satiri('dosyası okunamadı', dosya_yolu, e, renkli_mi())}", file=sys.stderr)
        return 1

    uyarilar = []
    try:
        c_kod, mpdec = c_uret_egitim_ayrintili(kaynak_kod, dosya_adi=dosya_yolu, hizli_gercek=hizli_gercek, uyarilar=uyarilar)
    except TurCikarimHatasi as tch:
        print(tch.bicimlendir(), file=sys.stderr)
        return 1
    except PetekHatasi as ph:
        print(ph.bicimlendir(renkli_mi()), file=sys.stderr)
        return 1
    except Exception as e:
        print(f"{boya('[Üretim Hatası]', '1;31', renkli_mi())} {uretim_hatasi_iletisi(e)}", file=sys.stderr)
        return 1
    # Yorumlayıcının uyarıları derleme sırasında bir kez (derlenmiş program çalışırken uyarı yazmaz)
    for metin in uyarilar:
        print(metin, end="", file=sys.stderr)

    kok = dosya_yolu[:-4] if dosya_yolu.endswith(".bal") else dosya_yolu

    import tempfile
    if c_birak:
        c_yolu = kok + ".c"
        gecici_c = False
    else:
        fd, c_yolu = tempfile.mkstemp(suffix=".c", prefix="petek_egitim_")
        os.close(fd)
        gecici_c = True

    try:
        with open(c_yolu, "w", encoding="utf-8") as f:
            f.write(c_kod)
    except Exception as e:
        print(f"{boya('[C Dosyası Yazma Hatası]', '1;31', renkli_mi())} {dosya_hatasi_satiri('dosyasına yazılamadı', c_yolu, e, renkli_mi())}", file=sys.stderr)
        if gecici_c and os.path.exists(c_yolu): os.remove(c_yolu)
        return 1

    derleyici = c_derleyici_bul()
    if not derleyici:
        print(f"PATH'te C derleyicisi (cc, gcc, clang) bulunamadı. Yalnızca .c dosyası üretildi: {c_yolu}")
        return 0

    ikili_yolu = cikti if cikti else kok
    # -fno-optimize-sibling-calls: kuyruk özyinelemesi döngüye çevrilmesin; yığın koruması sonsuz özyinelemeyi durdurur
    cmd = [derleyici, "-std=c11", "-O2", "-ffp-contract=off", "-fno-fast-math", "-fno-optimize-sibling-calls",
           c_yolu, "-o", ikili_yolu, "-lm"]
    if mpdec:
        cmd.append("-lmpdec")
    # libgc varsa çöp toplayıcı: döngüde geçici liste/metin kuran program belleği tüketmez (yoksa arena)
    gc = gc_kullanilabilir_mi(derleyici)
    try:
        p = subprocess.run(cmd[:1] + ["-DP_GC"] + cmd[1:] + ["-lgc"] if gc else cmd,
                           capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL)
        if p.returncode != 0 and gc and re.search(r"gc\.h|-lgc\b", p.stderr):
            p = subprocess.run(cmd, capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL)
        if p.returncode != 0 and mpdec and ("mpdecimal.h" in p.stderr or "lmpdec" in p.stderr):
            print(f"{boya('[Derleme]', '1;31', renkli_mi())} Gerçek sayıları yorumlayıcıyla birebir hesaplamak için libmpdec gerekiyor "
                  "ama bulunamadı. 'mpdecimal' paketini kur (Debian/Ubuntu: libmpdec-dev) ya da "
                  "'petek derle --hızlı-gerçek' ile double kullan.", file=sys.stderr)
            return 1
        if p.returncode != 0:
            print(f"{boya('[C Derleme Hatası]', '1;31', renkli_mi())} Derleyici '{derleyici}' hata verdi:", file=sys.stderr)
            print(p.stderr or p.stdout, file=sys.stderr)
            return 1
    except subprocess.TimeoutExpired:
        print(f"{boya('[Zaman Aşımı]', '1;31', renkli_mi())} C derleme işlemi 60 saniyeyi aştı.", file=sys.stderr)
        return 1
    except Exception as e:
        print(f"{boya('[Derleme Çağrı Hatası]', '1;31', renkli_mi())} {istisna_turkce(e)}", file=sys.stderr)
        return 1
    finally:
        if gecici_c and os.path.exists(c_yolu):
            try:
                os.remove(c_yolu)
            except OSError:
                pass

    return 0
