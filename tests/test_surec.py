"""Dış program yerleşikleri (komut_çalıştır girdisi, süreç_başlat, süreç_yaz, süreç_oku, süreç_girdiyi_kapat, süreç_bitir):
yorumlayıcı, --hızlı ve derlenmiş program (surec.py ≡ c_arka_uc.C_SUREC_KONUSMA) aynı çıktıyı verir."""
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest

PETEK_DIZINI = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ANA = os.path.join(PETEK_DIZINI, "ana.py")
C_DERLEYICI = shutil.which("cc") or shutil.which("gcc") or shutil.which("clang")

PROGRAM = '''r = komut_çalıştır(["sort"], girdi: "ş\\nb\\na\\n")
yaz(r["kod"], böl(r["çıktı"], "\\n"))
yaz(komut_çalıştır(["cat"], boş, "")["çıktı"] == "")
büyük = "0123456789abcdef" * 20000
yaz(uzunluk(komut_çalıştır(["cat"], 20, büyük)["çıktı"]), komut_çalıştır(["true"], 5, büyük)["kod"])
no = süreç_başlat(["cat"])
süreç_yaz(no, "merhaba arı")
yaz(süreç_oku(no), no)
süreç_yaz(no, "iki\\nsatır")
yaz(süreç_oku(no, 5), süreç_oku(no, 5))
dene
    süreç_oku(no, 0.05)
yakala h
    yaz(h)
süreç_yaz(no, büyük)
süreç_yaz(no, "")
yaz(uzunluk(süreç_oku(no)), süreç_oku(no) == "")
süreç_girdiyi_kapat(no)
süreç_girdiyi_kapat(no)
yaz(süreç_oku(no), süreç_oku(no))
dene
    süreç_yaz(no, "x")
yakala h
    yaz(h)
yaz(süreç_bitir(no))
dene
    süreç_oku(no)
yakala h
    yaz(h)
s = süreç_başlat(["sh", "-c", "read a; printf 'son:%s\\\\nyarım' \\"$a\\"; exit 3"])
süreç_yaz(s, "x y")
yaz(süreç_oku(s), süreç_oku(s), süreç_oku(s), süreç_bitir(s))
u = süreç_başlat(["sleep", "30"])
yaz(süreç_bitir(u, 0.1))
y = süreç_başlat(["yes"])
yaz(süreç_oku(y), süreç_bitir(y, 0))
t = süreç_başlat(["true"])
yaz(süreç_oku(t))
dene
    1 .. 3 arası her i için
        süreç_yaz(t, "x")
yakala h
    yaz(h)
yaz(süreç_bitir(t))
a = süreç_başlat(["cat"])
b = süreç_başlat(["sort", "-r"])
["bir", "iki", "üç"] içinden her k için
    süreç_yaz(a, k)
    süreç_yaz(b, süreç_oku(a))
süreç_girdiyi_kapat(b)
yaz([süreç_oku(b) her i için 1 .. 4 arası], süreç_bitir(a), süreç_bitir(b))
dene
    süreç_başlat(["olmayan_xyz"])
yakala h
    yaz(h)
dene
    süreç_başlat([""])
yakala h
    yaz(h)
dene
    süreç_oku(99)
yakala h
    yaz(h)
dene
    süreç_oku(1.5)
yakala h
    yaz(h)
dene
    süreç_başlat(["a" + bayttan_metin([0])])
yakala h
    yaz(h)
dene
    süreç_başlat([])
yakala h
    yaz(h)
dene
    süreç_başlat(boş)
yakala h
    yaz(h)
dene
    komut_çalıştır(["cat"], 0.2)
yakala h
    yaz(h)
dene
    komut_çalıştır(["sleep", "3"], 0.2, "a")
yakala h
    yaz(h)
dene
    süreç_girdiyi_kapat(7)
yakala h
    yaz(h)
dene
    süreç_bitir(7)
yakala h
    yaz(h)
n = süreç_başlat(["cat"])
dene
    süreç_oku(n, -1)
yakala h
    yaz(h)
yaz(süreç_bitir(n, 5))
z = süreç_başlat(["printf", "a\\\\000b\\\\n\\\\342\\\\202z\\\\r\\\\n\\\\n\\\\nson"])
yaz([süreç_oku(z) her i için 1 .. 6 arası], süreç_bitir(z))
w = süreç_başlat(["cat"])
süreç_yaz(w, "a" + bayttan_metin([0]) + "b")
yaz(süreç_oku(w), uzunluk(süreç_oku(w, 1) olmazsa "zaman"), süreç_bitir(w))
q = süreç_başlat(["seq", "20000"])
toplam_s = 0
satır = süreç_oku(q)
satır != boş iken
    toplam_s += sayı(satır)
    satır = süreç_oku(q)
yaz(toplam_s, süreç_bitir(q))
'''

CIKTI = '''0 ["a", "b", "ş", ""]
doğru
320000 0
merhaba arı 1
iki satır
'cat' komutu zaman aşımına uğradı (0.05 sn).
320000 doğru
boş boş
1 numaralı sürecin girdisi kapatıldı, artık yazılamaz.
0
1 numaralı süreç yok ya da bitirildi.
son:x y yarım boş 3
-9
y -9
boş
'true' komutu artık girdi okumuyor: bitmiş ya da girdisini kapatmış.
0
["üç", "iki", "bir", boş] 0 0
'olmayan_xyz' komutu bulunamadı.
'süreç_başlat' program adı boş olamaz.
99 numaralı süreç yok ya da bitirildi.
'süreç_oku' süreç numarası bir tam sayı olmalıdır.
'a\0' komutu çalıştırılamadı: metin boş karakter (NUL) içeremez.
'süreç_başlat' boş komut listesiyle çağrılamaz.
'süreç_başlat' argüman listesi bekliyor, boş verildi.
'sleep' komutu zaman aşımına uğradı (0.2 sn).
7 numaralı süreç yok ya da bitirildi.
7 numaralı süreç yok ya da bitirildi.
'süreç_oku' süresi 0 ya da daha büyük bir sayı olmalıdır.
0
["a\0b", "�z\r", "", "", "son", boş] 0
a\0b 5 0
200010000 0
'''

# Satır bekleyen program: önce kendi yazdığı görünür, alt programın hata çıktısı aynı yere gider
BEKLEYEN = '''yaz("önce")
no = süreç_başlat(["sh", "-c", "echo uyarı >&2; read a; echo yanıt $a"])
süreç_yaz(no, oku())
yaz(süreç_oku(no))
'''


class TestSurecKonusmasi(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._klasor = tempfile.TemporaryDirectory(prefix="petek_surec_")
        for ad, kod in (("p.bal", PROGRAM), ("b.bal", BEKLEYEN)):
            with open(os.path.join(cls._klasor.name, ad), "w", encoding="utf-8") as f:
                f.write(kod)

    @classmethod
    def tearDownClass(cls):
        cls._klasor.cleanup()

    def _yol(self, ad):
        return os.path.join(self._klasor.name, ad)

    def _derle(self, kaynak, *secenekler):
        ikili = self._yol(kaynak + "".join(secenekler) + ".out")
        d = subprocess.run([sys.executable, ANA, "derle", self._yol(kaynak), "-o", ikili, *secenekler], capture_output=True, text=True,
                           timeout=180, stdin=subprocess.DEVNULL)
        self.assertEqual(d.returncode, 0, d.stdout + d.stderr)
        return [ikili]

    def _komutlar(self, kaynak):
        yield [sys.executable, ANA, self._yol(kaynak)]
        yield [sys.executable, ANA, "--hızlı", self._yol(kaynak)]
        if C_DERLEYICI:
            yield self._derle(kaynak, "--hızlı-gerçek")
            yield self._derle(kaynak)

    def test_butun_kiplerde_ayni(self):
        for komut in self._komutlar("p.bal"):
            r = subprocess.run(komut, capture_output=True, timeout=60, stdin=subprocess.DEVNULL)
            self.assertEqual((r.returncode, r.stdout.decode(), r.stderr.decode()), (0, CIKTI, ""), komut)

    def test_yazilanlar_beklerken_gorunur(self):
        for komut in self._komutlar("b.bal"):
            p = subprocess.Popen(komut, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            self.assertEqual(p.stdout.readline().decode(), "önce\n", komut)
            self.assertEqual(p.stderr.readline().decode(), "uyarı\n", komut)
            cikti, hata = p.communicate("beş\n".encode(), timeout=30)
            self.assertEqual((p.returncode, cikti.decode(), hata.decode()), (0, "yanıt beş\n", ""), komut)

    def test_bitirilmeyen_surec_programi_bekletmez(self):
        """Ana program biterken alt program girdisinin kapandığını görür; ana program onu beklemez."""
        with open(self._yol("k.bal"), "w", encoding="utf-8") as f:
            f.write('no = süreç_başlat(["cat"])\nsüreç_yaz(no, "a")\nyaz(süreç_oku(no))\nsüreç_başlat(["sleep", "20"])\n')
        for komut in self._komutlar("k.bal"):
            an = time.monotonic()
            r = subprocess.run(komut, stdout=subprocess.PIPE, timeout=60, stdin=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            self.assertEqual((r.returncode, r.stdout), (0, b"a\n"), komut)
            self.assertLess(time.monotonic() - an, 15, komut)


if __name__ == "__main__":
    unittest.main()
