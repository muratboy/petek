"""
Petek Programlama Dili - Görsel / Eğitici "Arı Çizim" Modülü
Logo / Turtle esintili, 60 derecelik altıgen petek geometrisi ve çizim kütüphanesi.
"""

import sys
import os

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

import math
import re
import threading
from decimal import Decimal

from petek.hata import CalismaZamaniHatasi
from petek.calisma import metne, tamsayiya_donustur, turkce_tur_adi, ekrana_yaz

# SVG'ye yazılan renk: #hex, düz renk adı veya rgb(...). Başka bir şey SVG/HTML içine kod sızdırabilir.
GECERLI_RENK = re.compile(r"#[0-9a-fA-F]{3,8}|[a-zA-Z]+|rgb\(\s*\d{1,3}\s*,\s*\d{1,3}\s*,\s*\d{1,3}\s*\)")


def _ekran_boyutu(deger, ad):
    """ekrana_çiz genişlik/yükseklik değeri: 1-500 arası tam sayı; değilse Türkçe hata."""
    boyut = None if isinstance(deger, bool) else tamsayiya_donustur(deger)
    if boyut is None or not 1 <= boyut <= 500:
        raise CalismaZamaniHatasi(
            f"'ekrana_çiz' için {ad} 1 ile 500 arasında bir tam sayı olmalıdır, {metne(deger)} verildi.",
            ipucu="Örnek: ekrana_çiz(45, 18)"
        )
    return boyut


def _cizim_sayisi(deger, islev_adi):
    """float(deger); çevrilemezse Python'un İngilizce iletisi yerine Türkçe hata verir."""
    try:
        return float(deger)
    except OverflowError:
        raise CalismaZamaniHatasi(f"'{islev_adi}' için verilen sayı çok büyük.") from None
    except (TypeError, ValueError):
        from petek.calisma import turkce_tur_adi
        raise CalismaZamaniHatasi(
            f"'{islev_adi}' bir sayı bekliyor, {turkce_tur_adi(deger)} verildi.",
            ipucu=f"Örnek: {islev_adi}(50)" if islev_adi != "git" else "Örnek: git(100, 50)"
        ) from None


def _to_petek_sayi(val):
    d = Decimal(str(round(val, 10)))
    if d == int(d):
        return int(d)
    return d


class AriCizim:
    """Arı çizim durumunu yöneten ve SVG / Terminal çıktısı üreten motor."""

    RENKLER = {
        "bal": "#FFB300",
        "altın": "#FFD700",
        "altin": "#FFD700",
        "sarı": "#FDD835",
        "sari": "#FDD835",
        "turuncu": "#FB8C00",
        "kehribar": "#FF6F00",
        "siyah": "#212121",
        "kırmızı": "#E53935",
        "kirmizi": "#E53935",
        "mavi": "#1E88E5",
        "yeşil": "#43A047",
        "yesil": "#43A047",
        "mor": "#8E24AA",
        "beyaz": "#FAFAFA",
        "kahverengi": "#6D4C41",
    }

    def __init__(self):
        self._kilit = threading.RLock()
        self.sifirla()

    def sifirla(self):
        """Çizim durumunu başlangıç konumuna sıfırlar."""
        with self._kilit:
            self.x = 0.0
            self.y = 0.0
            self.yon = 90.0  # 90 derece = Yukarı (Kuzey)
            self.kalem = True  # Kalem aşağıda mı?
            self.aktif_renk = "#FFB300"  # Bal sarısı
            self.kalinlik = 2.0
            self.cizgiler = []  # (x1, y1, x2, y2, renk, kalinlik)
            self.noktalar = [(0.0, 0.0)]

    def ileri(self, adim=50):
        """Arıyı mevcut baktığı yönde belirtilen adım kadar ileri taşır."""
        with self._kilit:
            adim = _cizim_sayisi(adim, "ileri")
            rad = math.radians(self.yon)
            yeni_x = self.x + adim * math.cos(rad)
            yeni_y = self.y + adim * math.sin(rad)

            if self.kalem:
                self.cizgiler.append((self.x, self.y, yeni_x, yeni_y, self.aktif_renk, self.kalinlik))
                self.noktalar.append((yeni_x, yeni_y))

            self.x = round(yeni_x, 4)
            self.y = round(yeni_y, 4)
            return [_to_petek_sayi(self.x), _to_petek_sayi(self.y)]

    def geri(self, adim=50):
        """Arıyı geriye doğru taşır."""
        return self.ileri(-_cizim_sayisi(adim, "geri"))

    def saga_don(self, derece=60):
        """Arıyı saat yönünde (sağa) döndürür. Varsayılan: 60° (Altıgen petek açısı)."""
        with self._kilit:
            self.yon = (self.yon - _cizim_sayisi(derece, "sağa_dön")) % 360
            return _to_petek_sayi(self.yon)

    def sola_don(self, derece=60):
        """Arıyı saat yönünün tersine (sola) döndürür. Varsayılan: 60° (Altıgen petek açısı)."""
        with self._kilit:
            self.yon = (self.yon + _cizim_sayisi(derece, "sola_dön")) % 360
            return _to_petek_sayi(self.yon)

    def petek_ciz(self, kenar=40):
        """Bulunulan noktadan başlayarak tam bir altıgen petek hücresi çizer."""
        kenar = _cizim_sayisi(kenar, "petek_çiz")
        for _ in range(6):
            self.ileri(kenar)
            self.saga_don(60)
        return [_to_petek_sayi(self.x), _to_petek_sayi(self.y)]

    def renk(self, renk_adi):
        """Kalem rengini ayarlar (Türkçe renk isimleri veya hex kodları desteklenir)."""
        with self._kilit:
            metin = metne(renk_adi)  # doğru/boş gibi değerler Petek adıyla denetlenir (sessizce "True" rengi olmaz)
            kucuk = metin.lower().strip()
            if kucuk in self.RENKLER:
                self.aktif_renk = self.RENKLER[kucuk]
            elif GECERLI_RENK.fullmatch(metin.strip()):
                self.aktif_renk = metin.strip()
            else:
                raise CalismaZamaniHatasi(
                    f"'{metin}' geçerli bir renk değil.",
                    ipucu="Türkçe bir renk adı (altın, mavi, kırmızı...), '#FFB300' gibi bir kod veya 'rgb(255, 179, 0)' kullan."
                )
            return self.aktif_renk

    def kalem_kaldir(self):
        """Kalemi kaldırır (hareket ederken çizgi çizilmez)."""
        with self._kilit:
            self.kalem = False
            return False

    def kalem_indir(self):
        """Kalemi indirir (hareket ederken çizgi çizilir)."""
        with self._kilit:
            self.kalem = True
            return True

    def git(self, x, y):
        """Arıyı doğrudan belirtilen koordinatlara taşır."""
        with self._kilit:
            x, y = _cizim_sayisi(x, "git"), _cizim_sayisi(y, "git")
            if self.kalem:
                self.cizgiler.append((self.x, self.y, x, y, self.aktif_renk, self.kalinlik))
                self.noktalar.append((x, y))
            self.x = x
            self.y = y
            return [_to_petek_sayi(self.x), _to_petek_sayi(self.y)]

    def konum(self):
        """Mevcut [x, y] koordinatlarını döndürür."""
        with self._kilit:
            return [_to_petek_sayi(self.x), _to_petek_sayi(self.y)]

    def aci(self):
        """Mevcut yön açısını döndürür."""
        with self._kilit:
            return _to_petek_sayi(self.yon)

    def svg_uret(self):
        """Tüm çizimi modern ve ölçeklenebilir SVG metni olarak üretip döndürür."""
        with self._kilit:
            if not self.cizgiler and not self.noktalar:
                tum_x = [0.0]
                tum_y = [0.0]
            else:
                tum_x = [p[0] for p in self.noktalar] + [c[0] for c in self.cizgiler] + [c[2] for c in self.cizgiler]
                tum_y = [p[1] for p in self.noktalar] + [c[1] for c in self.cizgiler] + [c[3] for c in self.cizgiler]

            # Çizim büyüdükçe kenar payı, çizgi, parıltı ve arı da aynı oranda büyür: ekranda hep aynı kalınlıkta
            # görünürler, kenardaki arı ve parıltı kesilmez (200 birime sığan çizimde ölçek 1, pay 40)
            olcek = max(200, max(tum_x) - min(tum_x) + 80, max(tum_y) - min(tum_y) + 80) / 200
            pay = 40 * olcek
            min_x = min(tum_x) - pay
            max_x = max(tum_x) + pay
            min_y = min(tum_y) - pay
            max_y = max(tum_y) + pay

            genislik = max(200, max_x - min_x)
            yukseklik = max(200, max_y - min_y)

            # SVG'de Y ekseni aşağı doğrudur, kartezyen koordinatı çevirelim
            def svg_y(y):
                return max_y - (y - min_y)

            # Parıltı süzgeci bütün çizgileri saran tek grupta ve bölgesi bütün çizim alanı (userSpaceOnUse). Çizgi
            # başına, çizginin kendi sınır kutusuna göre (objectBoundingBox) verilen süzgeçte yatay ve dikey çizgilerin
            # kutusu sıfır genişlikte ya da yükseklikte olduğundan tarayıcı onları hiç çizmiyor, parıltıyı da kırpıyordu.
            svg_satirlari = [
                f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{min_x} {min_y} {genislik} {yukseklik}" width="100%" height="100%" style="background: #18181B; border-radius: 12px; font-family: sans-serif;">',
                f'  <defs>',
                f'    <filter id="glow" filterUnits="userSpaceOnUse" x="{min_x}" y="{min_y}" width="{genislik}" height="{yukseklik}">',
                f'      <feGaussianBlur stdDeviation="{3 * olcek:.2f}" result="glow"/>',
                f'      <feMerge><feMergeNode in="glow"/><feMergeNode in="SourceGraphic"/></feMerge>',
                f'    </filter>',
                f'  </defs>',
                f'  <!-- Petek Çizim Çizgileri -->',
                f'  <g filter="url(#glow)" stroke-linecap="round">',
            ]

            for x1, y1, x2, y2, renk, kalinlik in self.cizgiler:
                sy1 = svg_y(y1)
                sy2 = svg_y(y2)
                svg_satirlari.append(
                    f'    <line x1="{x1:.2f}" y1="{sy1:.2f}" x2="{x2:.2f}" y2="{sy2:.2f}" '
                    f'stroke="{renk}" stroke-width="{kalinlik * olcek:.2f}" />'
                )
            svg_satirlari.append('  </g>')

            # Arı konumu göstergesi
            son_y = svg_y(self.y)
            svg_satirlari.append(
                f'  <text x="{self.x:.2f}" y="{son_y:.2f}" font-size="{24 * olcek:.2f}" text-anchor="middle" dominant-baseline="central">🐝</text>'
            )
            svg_satirlari.append('</svg>')

            return "\n".join(svg_satirlari)

    def cizim_kaydet(self, dosya_yolu="petek.svg"):
        """Tüm çizimi modern ve ölçeklenebilir SVG dosyası olarak kaydeder."""
        if not isinstance(dosya_yolu, str):
            raise CalismaZamaniHatasi(f"Dosya yolu bir metin olmalıdır, {turkce_tur_adi(dosya_yolu)} verildi.")
        svg_icerik = self.svg_uret()
        try:
            with open(dosya_yolu, "w", encoding="utf-8") as f:
                f.write(svg_icerik)
        except OSError:
            raise CalismaZamaniHatasi(
                f"Çizim '{dosya_yolu}' dosyasına kaydedilemedi.",
                ipucu="Klasörün var olduğundan ve yazma iznin olduğundan emin ol."
            )

        return os.path.abspath(dosya_yolu)

    def ekrana_ciz(self, genislik=45, yukseklik=18):
        """Çizimi terminal konsolunda ASCII / blok karakterlerle gösterir."""
        genislik = _ekran_boyutu(genislik, "genişlik")
        yukseklik = _ekran_boyutu(yukseklik, "yükseklik")
        with self._kilit:
            if not self.cizgiler:
                ekrana_yaz("[Arı Çizim] Henüz çizilmiş bir çizgi yok.\n")
                return

            tum_x = [c[0] for c in self.cizgiler] + [c[2] for c in self.cizgiler]
            tum_y = [c[1] for c in self.cizgiler] + [c[3] for c in self.cizgiler]

            min_x, max_x = min(tum_x), max(tum_x)
            min_y, max_y = min(tum_y), max(tum_y)

            dx = max(1.0, max_x - min_x)
            dy = max(1.0, max_y - min_y)

            grid = [[" " for _ in range(genislik)] for _ in range(yukseklik)]

            def grid_koordinat(x, y):
                gx = int(((x - min_x) / dx) * (genislik - 1))
                gy = int(((max_y - y) / dy) * (yukseklik - 1))
                return max(0, min(genislik - 1, gx)), max(0, min(yukseklik - 1, gy))

            # Çizgileri örnekleyerek ızgaraya yerleştirelim
            # Örnek sayısı ızgara boyutuyla sınırlı: ileri(10 ** 12) gibi dev bir çizgi milyarlarca adım döndürmez
            # (bir çizgi en çok ızgaranın bir ucundan öbürüne uzanır; 4 * (genişlik + yükseklik) örnek her gözü kapsar).
            ust_sinir = 4 * (genislik + yukseklik)
            for x1, y1, x2, y2, _, _ in self.cizgiler:
                mesafe = max(1, min(ust_sinir, int(math.hypot(x2 - x1, y2 - y1))))
                for adim in range(mesafe + 1):
                    t = adim / mesafe
                    cx = x1 + t * (x2 - x1)
                    cy = y1 + t * (y2 - y1)
                    gx, gy = grid_koordinat(cx, cy)
                    grid[gy][gx] = "✦"

            # Arı konumu
            bx, by = grid_koordinat(self.x, self.y)
            grid[by][bx] = "🐝"

            # Çizim tek parça yazılır: aynı anda ekrana yazan arıların satırları çizimin arasına girmez
            satirlar = ["┌" + "─" * genislik + "┐"] + ["│" + "".join(satir) + "│" for satir in grid]
            satirlar.append("└" + "─" * genislik + "┘")
            ekrana_yaz("\n".join(satirlar) + "\n")


# Tekil küresel örnek
ARI = AriCizim()

# Kolay erişim fonksiyonları
def ileri(adim=50): return ARI.ileri(adim)
def geri(adim=50): return ARI.geri(adim)
def saga_don(derece=60): return ARI.saga_don(derece)
def sağa_dön(derece=60): return ARI.saga_don(derece)
def sola_don(derece=60): return ARI.sola_don(derece)
def sola_dön(derece=60): return ARI.sola_don(derece)
def petek_ciz(kenar=40): return ARI.petek_ciz(kenar)
def petek_çiz(kenar=40): return ARI.petek_ciz(kenar)
def renk(renk_adi): return ARI.renk(renk_adi)
def kalem_kaldir(): return ARI.kalem_kaldir()
def kalem_kaldır(): return ARI.kalem_kaldir()
def kalem_indir(): return ARI.kalem_indir()
def git(x, y): return ARI.git(x, y)
def konum(): return ARI.konum()
def aci(): return ARI.aci()
def açı(): return ARI.aci()
def cizim_kaydet(dosya="petek.svg"): return ARI.cizim_kaydet(dosya)
def çizim_kaydet(dosya="petek.svg"): return ARI.cizim_kaydet(dosya)
def ekrana_ciz(gen=45, yuk=18): return ARI.ekrana_ciz(gen, yuk)
def ekrana_çiz(gen=45, yuk=18): return ARI.ekrana_ciz(gen, yuk)
def cizim_temizle(): return ARI.sifirla()
def çizim_temizle(): return ARI.sifirla()
def cizim_svg(): return ARI.svg_uret()
def çizim_svg(): return ARI.svg_uret()

