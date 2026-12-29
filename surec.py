"""
Petek Programlama Dili - Çalışan programla konuşma yerleşikleri (süreç_başlat, süreç_yaz, süreç_oku, ...)

Alt programın standart girdisi ve çıktısı borudur; hata çıktısı (stderr) bu programınkiyle aynı yere gider. Çıktıyı bir
okuyucu iş parçacığı toplar: program yazarken ('süreç_yaz') alt program çıktısını boşaltmak için beklese de ikisi
birbirini kilitlemez. Derlenmiş programda aynı işi poll yapar (c_arka_uc.C_SUREC_KONUSMA); buradaki kural değişince o
da değişir.
"""

import subprocess
import threading

AZAMI_BIRIKEN = 1024 * 1024            # kimse satır beklemezken en çok bu kadar çıktı bellekte tutulur

_surecler = {}
_son_no = 0
_kilit = threading.Lock()


class ZamanAsimi(Exception):
    """'süreç_oku' süresinde satır gelmedi."""


class Surec:
    """Başlatılmış alt program. 'kosul' okuyucu iş parçacığı ile Petek programı arasındaki ortak durumu korur."""

    def __init__(self, komut):
        self.ad = komut[0]
        self.surec = subprocess.Popen(komut, stdin=subprocess.PIPE, stdout=subprocess.PIPE, bufsize=0, shell=False)
        self.girdi_acik = True
        self.kosul = threading.Condition()
        self.tampon = bytearray()
        self.aranan = 0                # tamponun satır sonu aranmış baş bölümü
        self.bitti = False             # alt programın çıktısı kapandı
        self.bekleyen = False          # Petek programı satır bekliyor ya da yazıyor: çıktı sınırsız toplanır
        self.birak = False             # süreç_bitir: kalan çıktı atılır
        threading.Thread(target=self._topla, daemon=True).start()

    def _topla(self):
        with self.surec.stdout as cikti:
            while True:
                with self.kosul:
                    self.kosul.wait_for(lambda: self.bekleyen or self.birak or len(self.tampon) < AZAMI_BIRIKEN)
                try:
                    parca = cikti.read(65536)
                except OSError:
                    parca = b""
                with self.kosul:
                    if parca and not self.birak:
                        self.tampon += parca
                    self.bitti = not parca
                    self.kosul.notify_all()
                if not parca:
                    return

    def _bekliyor(self, deger):
        with self.kosul:
            self.bekleyen = deger
            self.kosul.notify_all()

    def yaz(self, veri):
        """Veriyi alt programın girdisine yazar; alt program artık okumuyorsa yanlış döner."""
        self._bekliyor(True)
        try:
            gorunum = memoryview(veri)
            while gorunum:
                gorunum = gorunum[self.surec.stdin.write(gorunum):]
            return True
        except OSError:                # BrokenPipeError; Windows'ta OSError
            return False
        finally:
            self._bekliyor(False)

    def _satir_hazir(self):
        yer = self.tampon.find(b"\n", self.aranan)
        self.aranan = len(self.tampon) if yer < 0 else yer
        return yer >= 0 or self.bitti

    def oku(self, sure):
        """Çıktının sıradaki satırı (satır sonu olmadan) ya da çıktı bittiyse None; süre dolarsa ZamanAsimi."""
        with self.kosul:
            self.bekleyen = True
            self.kosul.notify_all()
            try:
                if not self.kosul.wait_for(self._satir_hazir, sure):
                    raise ZamanAsimi()
                if self.aranan < len(self.tampon):
                    satir = bytes(self.tampon[:self.aranan])
                    del self.tampon[:self.aranan + 1]
                elif self.tampon:      # son satırın sonunda satır sonu yok
                    satir = bytes(self.tampon)
                    self.tampon.clear()
                else:
                    satir = None
                self.aranan = 0
                return satir
            finally:
                self.bekleyen = False

    def girdiyi_kapat(self):
        self.girdi_acik = False
        try:
            self.surec.stdin.close()
        except OSError:
            pass

    def bitir(self, sure):
        """Girdiyi kapatır, alt programın bitmesini bekler (süre dolarsa zorla durdurur) ve çıkış kodunu döndürür."""
        self.girdiyi_kapat()
        with self.kosul:
            self.birak = True
            self.tampon.clear()
            self.kosul.notify_all()
        try:
            return self.surec.wait(sure)
        except subprocess.TimeoutExpired:
            self.surec.kill()
            return self.surec.wait()


def baslat(komut):
    global _son_no
    s = Surec(komut)
    with _kilit:
        _son_no += 1
        _surecler[_son_no] = s
        return _son_no


def bul(no):
    return _surecler.get(no)


def unut(no):
    _surecler.pop(no, None)
