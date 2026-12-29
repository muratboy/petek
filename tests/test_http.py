"""HTTP sunucusu yerleşikleri (http_dinle, http_bekle, http_yanıtla, ...): istekler ham soketle gönderilir; yorumlayıcının
yanıtları beklenenle, --hızlı ve derlenmiş programın yanıtları (ag.py ≡ c_arka_uc.C_HTTP) yorumlayıcınınkiyle bayt bayt karşılaştırılır."""
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest

PETEK_DIZINI = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ANA = os.path.join(PETEK_DIZINI, "ana.py")
C_DERLEYICI = shutil.which("cc") or shutil.which("gcc") or shutil.which("clang")

SUNUCU = '''kök = ortam_al("KOK", ".")
kapı = http_dinle()
yaz(kapı, http_dinle(kapı) == kapı, http_bekle(kapı, 0), http_bekle(kapı, 0.01))
bitti = yanlış
bekleyen = 0
bitti == yanlış iken
    istek = http_bekle(kapı)
    no = istek["no"]
    yol = istek["yol"]
    yol == "/yankı" ise
        g = http_gövde(no)
        http_yanıt_başlığı(no, "X-Boy", metin(uzunluk(g)))
        http_yanıt_başlığı(no, "X-Ad", "arı şöleni")
        http_yanıtla(no, 200, "{istek['yöntem']}|{yol}|{istek['sorgu']}|{http_başlık(no, 'X-Deneme') boşsa 'yok'}|{bayttan_metin(g)}")
    yoksa yol == "/bayt" ise
        http_yanıtla(no, 200, http_gövde(no), "application/octet-stream")
    yoksa yol == "/html" ise
        http_yanıtla(no, 201, "<b>ç</b>", "html")
    yoksa yol == "/bos" ise
        http_yanıtla(no, 204)
    yoksa yol == "/git" ise
        http_yanıt_başlığı(no, "Location", "/html")
        http_yanıtla(no, 302, tür: "txt")
    yoksa yol == "/sakla" ise
        bekleyen = no
    yoksa yol == "/bırak" ise
        http_yanıtla(bekleyen, 200, "geç yanıt")
        http_yanıtla(no, 200, "tamam")
    yoksa yol == "/hatalar" ise
        l = []
        dene
            http_yanıtla(no, 99)
        yakala h
            l.ekle(h)
        dene
            http_yanıtla(no, 200, "x", "olmayan")
        yakala h
            l.ekle(h)
        dene
            http_yanıtla(no, 200, [256])
        yakala h
            l.ekle(h)
        dene
            http_yanıt_başlığı(no, "a b", "c")
        yakala h
            l.ekle(h)
        dene
            http_yanıt_başlığı(no, "content-length", "3")
        yakala h
            l.ekle(h)
        dene
            http_yanıt_başlığı(no, "X", "a\\nb")
        yakala h
            l.ekle(h)
        dene
            http_gövde(no + 1000)
        yakala h
            l.ekle(değiştir(h, metin(no + 1000), "N"))
        dene
            http_bekle(1)
        yakala h
            l.ekle(h)
        dene
            http_bekle(kapı, -1)
        yakala h
            l.ekle(h)
        dene
            http_dinle(65536)
        yakala h
            l.ekle(h)
        dene
            http_dosya_gönder(no, kök)
            http_dosya_gönder(no, kök + "/yok")
            http_dosya_gönder(no, kök + "/a.txt/x")
        yakala h
            l.ekle(değiştir(h, kök, "K"))
        http_yanıtla(no, 200, birleştir(l, "\\n"))
    yoksa yol == "/kapat" ise
        http_yanıtla(no, 200, "bitti")
        bitti = doğru
    yoksa yol == "/tur" ise
        http_dosya_gönder(no, kök + "/a.txt", "image/png")
    yoksa http_dosya_gönder(no, kök + yol) == yanlış ise
        http_yanıtla(no, 404, "yok: {yol}")
yaz(http_kapat(kapı), http_kapat(kapı))
'''

HATALAR = '''işlev belki_bos(x)
    x > 0 ise
        döndür boş
    döndür x
kapı = http_dinle(0.0)
dolu = sayı(ortam_al("DOLU", "1"))
dene
    http_dinle(dolu)
yakala h
    yaz(değiştir(h, metin(dolu), "D"))
dene
    http_dinle(1.5)
yakala h
    yaz(h)
dene
    http_dinle(belki_bos(1))
yakala h
    yaz(h)
dene
    http_dinle(-1)
yakala h
    yaz(h)
yaz(http_bekle(kapı, kesir(1, 100)), http_bekle(kapı, boş_mu(1) ise 1 yoksa 0), http_bekle(süre: 0.02, kapı: kapı))
dene
    http_yanıtla(5, 200, "x")
yakala h
    yaz(h)
dene
    http_yanıtla(boş, 200, "x")
yakala h
    yaz(h)
dene
    http_başlık(2.5, "a")
yakala h
    yaz(h)
dene
    http_kapat(kapı + 0.5)
yakala h
    yaz(h)
yaz(http_kapat(kapı), http_kapat(70 * 2), http_dinle(kapı) == kapı)
k = http_bekle(kapı, 0)
yaz(tür(k), k == boş, http_kapat(kapı))
'''
HATALAR_CIKTI = """'D' kapısı dinlenemedi: adres zaten kullanımda.
'http_dinle' kapısı 0 ile 65535 arasında bir tam sayı olmalıdır.
'http_dinle' kapısı 0 ile 65535 arasında bir tam sayı olmalıdır.
'http_dinle' kapısı 0 ile 65535 arasında bir tam sayı olmalıdır.
boş boş boş
5 numaralı HTTP isteği yok ya da zaten yanıtlandı.
'http_yanıtla' istek numarası bir tam sayı olmalıdır.
'http_başlık' istek numarası bir tam sayı olmalıdır.
'http_kapat' kapısı 0 ile 65535 arasında bir tam sayı olmalıdır.
doğru yanlış doğru
boş doğru doğru
"""
SUNUCU_HATALARI = """'http_yanıtla' kodu 200 ile 599 arasında bir tam sayı olmalıdır.
'http_yanıtla' içerik türü tanınmıyor: 'olmayan'.
Bayt değeri 0 ile 255 arasında bir tam sayı olmalıdır.
'http_yanıt_başlığı' başlık adı geçersiz: 'a b'.
'content-length' başlığını sunucu kendisi yazar.
'http_yanıt_başlığı' başlık değerinde satır sonu ya da denetim karakteri olamaz.
N numaralı HTTP isteği yok ya da zaten yanıtlandı.
1 kapısı dinlenmiyor.
'http_bekle' süresi 0 ya da daha büyük bir sayı olmalıdır.
'http_dinle' kapısı 0 ile 65535 arasında bir tam sayı olmalıdır."""


def _baglan(kapi):
    return socket.create_connection(("127.0.0.1", kapi), 20)


def _hepsi(s):
    parcalar = []
    with s:
        while parca := s.recv(1 << 16):
            parcalar.append(parca)
    return b"".join(parcalar)


def _iste(kapi, ham):
    s = _baglan(kapi)
    s.sendall(ham)
    return _hepsi(s)


def _al(yol, ek=b"", yontem=b"GET"):
    return yontem + b" " + yol + b" HTTP/1.1\r\nHost: localhost:1\r\n" + ek + b"\r\n"


BUYUK = bytes(range(256)) * 20000      # 5 MB: soketin tamponuna sığmaz
GOVDE = BUYUK[:3_000_000]
ISTEKLER = {
    "yankı": _al(b"/yank%C4%B1?a=%20b#c", b"x-deneme:  \xc3\xa7 \xff \r\nX-DENEME: iki\r\nContent-Length: 5\r\n", b"POST") + "çay ".encode(),
    "gövdesiz": _al(b"/yank%c4%b1"), "bayt": _al(b"/bayt", b"Content-Length: 4\r\n", b"PUT") + b"\0\xff\r\n",
    "büyük gövde": _al(b"/bayt", b"Content-Length: %d\r\n" % len(GOVDE), b"POST") + GOVDE,
    **{y: _al(y.encode()) for y in ("/html", "/bos", "/git", "/yok", "/a.txt", "/bos.txt", "/%c5%9fe%20ker.html", "/adsiz",
                                    "/alt/.gizli.CSS", "/alt", "/tur", "/hatalar", "/b.mp3", "/a..b/...")},
    **{"HEAD " + y: _al(y.encode(), yontem=b"HEAD") for y in ("/html", "/a.txt", "/yok", "/../a")},
    **{"bölüm " + r: _al(b"/a.txt", b"Range: bytes=" + r.encode() + b"\r\n") for r in (
        "0-", "2-5", "-4", "-99", "5-99", "99-", "-0", "5-2", "-", "0-1,3-4", "99999999999999999-", "1-9999999999999999999")},
    "boş dosyada bölüm": _al(b"/bos.txt", b"Range: bytes=0-\r\n"), "bölüm HEAD": _al(b"/a.txt", b"Range: bytes=1-2\r\n", b"HEAD"),
    "büyük bölüm": _al(b"/b.mp3", b"Range: bytes=1000-4000000\r\n"),
    "değişmemiş": _al(b"/a.txt", b"If-None-Match: \"x\", W/@@ETIKET@@\r\n"), "yıldız": _al(b"/a.txt", b"If-None-Match: *\r\n"),
    "değişmiş": _al(b"/a.txt", b"If-None-Match: \"x\"\r\n"),
    "if-range": _al(b"/a.txt", b"Range: bytes=1-2\r\nIf-Range: @@ETIKET@@\r\n"),
    "if-range eski": _al(b"/a.txt", b"Range: bytes=1-2\r\nIf-Range: \"x\"\r\n"),
    "ip": b"GET /html HTTP/1.0\r\nHost: 127.0.0.1\r\n\r\n", "ip6": b"GET /html HTTP/1.1\r\nHost: [::1]:9\r\n\r\n",
    "büyük harfli ad": b"GET /html HTTP/1.1\r\nHOST: LocalHost:1\r\n\r\n", "uzun başlık": _al(b"/a.txt", b"A: " + b"x" * 60000 + b"\r\n"),
}
REDLER = {
    400: (b"GET /\r\n\r\n", b"GET / HTTP/2.0\r\nHost: localhost\r\n\r\n", b"GET / HTTP/1.1\r\n\r\n", _al(b"/../a.txt"), _al(b"/alt/%2e%2E/a.txt"),
          _al(b"/x%5c..%5cy"), _al(b"/%00"), _al(b"/%4"), _al(b"/%zz"), _al(b"/%ff"), _al(b"http://localhost/a.txt"), _al(b"/a.txt", yontem=b"get"),
          _al(b"/a.txt", b"a b: c\r\n"), _al(b"/a.txt", b"A: b\r\n c\r\n"), _al(b"/a.txt", b"abc\r\n"), _al(b"/a.txt", b"A: b\x01\r\n"),
          _al(b"/bayt", b"Content-Length: -1\r\n"), _al(b"/bayt", b"Content-Length: 1\r\nContent-Length: 2\r\n")),
    403: (b"GET /a.txt HTTP/1.1\r\nHost: baska.example\r\n\r\n", b"GET /a.txt HTTP/1.1\r\nHost: localhost.baska.example:80\r\n\r\n",
          _al(b"/a.txt", b"Host: x\r\n")),
    413: (_al(b"/bayt", b"Content-Length: 16777217\r\n"), _al(b"/bayt", b"Content-Length: 99999999999999999999999\r\n")),
    431: (_al(b"/a.txt", b"A: " + b"x" * 70000 + b"\r\n"),),
    501: (_al(b"/bayt", b"Transfer-Encoding: chunked\r\n"),),
}


class TestHttpSunucusu(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._klasor = tempfile.TemporaryDirectory(prefix="petek_http_")
        cls.kok = os.path.join(cls._klasor.name, "kok")
        os.makedirs(os.path.join(cls.kok, "alt"))
        for ad, veri in {"a.txt": "merhaba dünya\n".encode(), "bos.txt": b"", "şe ker.html": b"x\n", "adsiz": b"n", "alt/.gizli.CSS": b"q",
                         "b.mp3": BUYUK}.items():
            yol = os.path.join(cls.kok, ad)
            with open(yol, "wb") as f:
                f.write(veri)
            os.utime(yol, ns=(0, 1_767_312_245_123_456_789))
        for ad, kod in (("s.bal", SUNUCU), ("h.bal", HATALAR)):
            with open(os.path.join(cls._klasor.name, ad), "w", encoding="utf-8") as f:
                f.write(kod)
        cls._yanitlar = None

    @classmethod
    def tearDownClass(cls):
        cls._klasor.cleanup()

    def _yol(self, ad):
        return os.path.join(self._klasor.name, ad)

    def _derle(self, kaynak, *secenekler):
        ikili = self._yol("p" + "".join(secenekler))
        d = subprocess.run([sys.executable, ANA, "derle", self._yol(kaynak), "-o", ikili, *secenekler], capture_output=True, text=True,
                           timeout=180, stdin=subprocess.DEVNULL)
        self.assertEqual(d.returncode, 0, d.stdout + d.stderr)
        return [ikili]

    def _sor(self, komut):
        """Sunucuyu başlatır, bütün istekleri gönderir, kapatır: ad -> yanıt."""
        p = subprocess.Popen(komut, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=dict(os.environ, KOK=self.kok, NO_COLOR="1"))
        try:
            ilk = p.stdout.readline().decode()
            kapi = int(ilk.split()[0])
            y = {"ilk": ilk.split()[1:]}
            etiket = re.search(rb"ETag: (.*?)\r", _iste(kapi, ISTEKLER["/a.txt"]))[1]
            for ad, ham in ISTEKLER.items():
                y[ad] = _iste(kapi, ham.replace(b"@@ETIKET@@", etiket))
            for kod, liste in REDLER.items():
                for i, ham in enumerate(liste):
                    y[f"ret {kod} {i}"] = _iste(kapi, ham)
            # Susan, büyük yanıtı okumayan ve yarıda bırakan istemciler ötekileri bekletmez; istek parça parça gelebilir
            susan, duran, kesen, yavas = (_baglan(kapi) for _ in range(4))
            duran.sendall(ISTEKLER["/b.mp3"])
            kesen.sendall(ISTEKLER["/b.mp3"])
            kesen.recv(10)
            kesen.close()
            yavas.sendall(b"GET /html HT")
            an = time.monotonic()
            y["arada"] = _iste(kapi, ISTEKLER["/a.txt"])
            self.assertLess(time.monotonic() - an, 5)
            yavas.sendall(b"TP/1.1\r\nHost: localhost\r\n\r")
            time.sleep(0.02)
            yavas.sendall(b"\n")
            y["yavaş"] = _hepsi(yavas)
            # Yanıtı sonraya bırakılan istek
            saklanan = _baglan(kapi)
            saklanan.sendall(_al(b"/sakla"))
            time.sleep(0.05)
            y["bırak"] = _iste(kapi, _al(b"/b%c4%b1rak"))
            y["geç"] = _hepsi(saklanan)
            y["duran"] = _hepsi(duran)
            s = _baglan(kapi)
            s.sendall(_al(b"/yank%c4%b1", b"Expect: 100-continue\r\nContent-Length: 3\r\n", b"POST"))
            y["devam"] = s.recv(99)
            s.sendall(b"abc")
            y["devam sonrası"] = _hepsi(s)
            y["kapat"] = _iste(kapi, _al(b"/kapat"))
            y["susan"] = _hepsi(susan)
            cikti, hata = p.communicate(timeout=20)
            y["son"] = (p.returncode, cikti.decode(), hata.decode())
            return y
        finally:
            if p.poll() is None:
                p.kill()
                p.communicate()

    def _basvuru(self):
        if TestHttpSunucusu._yanitlar is None:
            TestHttpSunucusu._yanitlar = self._sor([sys.executable, ANA, self._yol("s.bal")])
        return TestHttpSunucusu._yanitlar

    def test_yanitlar(self):
        y = self._basvuru()
        govde = {ad: v.partition(b"\r\n\r\n")[2] for ad, v in y.items() if isinstance(v, bytes)}
        kod = {ad: int(v[9:12]) for ad, v in y.items() if isinstance(v, bytes) and v}
        self.assertEqual(y["ilk"], ["doğru", "boş", "boş"])
        self.assertEqual(y["son"], (0, "doğru yanlış\n", ""))
        self.assertEqual(y["yankı"].decode(), "HTTP/1.1 200 OK\r\nContent-Type: text/plain; charset=utf-8\r\nContent-Length: 37\r\nX-Boy: 5\r\n"
                         "X-Ad: arı şöleni\r\nConnection: close\r\n\r\nPOST|/yankı|a=%20b|ç \ufffd, iki|çay ")
        self.assertEqual(govde["gövdesiz"].decode(), "GET|/yankı||yok|")
        self.assertEqual((govde["bayt"], govde["büyük gövde"] == GOVDE), (b"\0\xff\r\n", True))
        self.assertEqual(y["/bos"], b"HTTP/1.1 204 No Content\r\nConnection: close\r\n\r\n")
        self.assertIn(b"302 Found\r\n", y["/git"])
        self.assertIn(b"\r\nLocation: /html\r\n", y["/git"])
        self.assertEqual((kod["/yok"], kod["/alt"], kod["/a..b/..."], kod["/html"]), (404, 404, 404, 201))
        self.assertEqual(govde["/hatalar"].decode(), SUNUCU_HATALARI)
        self.assertEqual((govde["/b.mp3"] == BUYUK, govde["duran"] == BUYUK, govde["büyük bölüm"] == BUYUK[1000:4000001]), (True,) * 3)
        for ad, tur in (("/a.txt", "text/plain; charset=utf-8"), ("/%c5%9fe%20ker.html", "text/html; charset=utf-8"),
                        ("/adsiz", "application/octet-stream"), ("/alt/.gizli.CSS", "text/css; charset=utf-8"), ("/tur", "image/png"),
                        ("/b.mp3", "audio/mpeg")):
            self.assertIn(f"\r\nContent-Type: {tur}\r\n".encode(), y[ad])
        for ad in ("/html", "/a.txt", "/yok"):
            self.assertEqual(y["HEAD " + ad], y[ad].partition(b"\r\n\r\n")[0] + b"\r\n\r\n")
        self.assertEqual((kod["HEAD /../a"], govde["HEAD /../a"]), (400, "400 Geçersiz istek\n".encode()))
        tam = "merhaba dünya\n".encode()
        for r, (k, bas, son) in {"0-": (206, 0, 15), "2-5": (206, 2, 6), "-4": (206, 11, 15), "-99": (206, 0, 15), "5-99": (206, 5, 15), "5-2": (200, 0, 15),
                                 "-": (200, 0, 15), "0-1,3-4": (200, 0, 15), "1-9999999999999999999": (200, 0, 15)}.items():
            self.assertEqual((kod["bölüm " + r], govde["bölüm " + r]), (k, tam[bas:son]), r)
            if k == 206:
                self.assertIn(f"Content-Range: bytes {bas}-{son - 1}/15\r\n".encode(), y["bölüm " + r])
        for ad in ("bölüm 99-", "bölüm -0", "bölüm 99999999999999999-", "boş dosyada bölüm"):
            self.assertEqual(kod[ad], 416, ad)
        self.assertEqual([(kod[a], govde[a]) for a in ("değişmemiş", "yıldız", "değişmiş", "if-range", "if-range eski", "bölüm HEAD")],
                         [(304, b""), (304, b""), (200, tam), (206, b"er"), (200, tam), (206, b"")])
        self.assertEqual([kod[a] for a in ("ip", "ip6", "büyük harfli ad", "uzun başlık", "arada", "yavaş")], [201, 201, 201, 200, 200, 201])
        for k, liste in REDLER.items():
            for i in range(len(liste)):
                self.assertEqual(kod[f"ret {k} {i}"], k, liste[i][:80])
        self.assertEqual((govde["bırak"], govde["geç"].decode(), govde["kapat"], y["susan"]), (b"tamam", "geç yanıt", b"bitti", b""))
        self.assertEqual((y["devam"], govde["devam sonrası"].decode()), (b"HTTP/1.1 100 Continue\r\n\r\n", "POST|/yankı||yok|abc"))

    def _ayni(self, komut):
        beklenen, y = self._basvuru(), self._sor(komut)
        for ad in beklenen:
            self.assertTrue(y[ad] == beklenen[ad], f"{ad}: {y[ad][:400]!r} != {beklenen[ad][:400]!r}")

    def test_hizli_kipte_ayni(self):
        self._ayni([sys.executable, ANA, "--hızlı", self._yol("s.bal")])

    @unittest.skipUnless(C_DERLEYICI, "C derleyicisi bulunamadı")
    def test_derlenen_program_ayni(self):
        self._ayni(self._derle("s.bal", "--hızlı-gerçek"))

    def test_argumanlar_ve_hatalar(self):
        komutlar = [[sys.executable, ANA, self._yol("h.bal")], [sys.executable, ANA, "--hızlı", self._yol("h.bal")]]
        if C_DERLEYICI:
            komutlar.append(self._derle("h.bal", "--hızlı-gerçek"))
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            s.listen()
            for komut in komutlar:
                r = subprocess.run(komut, capture_output=True, text=True, timeout=30, env=dict(os.environ, DOLU=str(s.getsockname()[1])))
                self.assertEqual((r.returncode, r.stdout), (0, HATALAR_CIKTI), r.stderr)

    def test_baska_ari_yanitlar(self):
        """Bir arı istek beklerken ötekinin verdiği yanıt gider; kapatma bekleyen arıyı uyandırır."""
        with open(self._yol("a.bal"), "w", encoding="utf-8") as f:
            f.write('kapı = http_dinle()\nişlev yanıtla(no)\n    bekle(0.1)\n    http_yanıtla(no, 200, "arı " * 500000)\n'
                    'işlev kapa()\n    bekle(0.3)\n    http_kapat(kapı)\n'
                    'yaz(kapı)\nistek = http_bekle(kapı)\narı başlat yanıtla(istek["no"])\nyaz(http_bekle(kapı)["yol"])\n'
                    'arı başlat kapa()\nyaz(http_bekle(kapı))\n')
        p = subprocess.Popen([sys.executable, ANA, self._yol("a.bal")], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        try:
            kapi, sonuc = int(p.stdout.readline()), []
            t = threading.Thread(target=lambda: sonuc.append(_iste(kapi, _al(b"/1"))))
            t.start()
            t.join(20)
            self.assertEqual(sonuc[0].partition(b"\r\n\r\n")[2], "arı ".encode() * 500000)
            s = _baglan(kapi)
            s.sendall(_al(b"/2"))
            cikti, hata = p.communicate(timeout=20)
            s.close()
            self.assertEqual((p.returncode, cikti.decode(), hata), (0, "/2\nboş\n", b""))
        finally:
            if p.poll() is None:
                p.kill()
                p.communicate()


if __name__ == "__main__":
    unittest.main()
