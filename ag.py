"""
Petek Programlama Dili - HTTP sunucusu yerleşikleri (http_dinle, http_bekle, http_yanıtla, ...)

Tek döngüde birçok bağlantı: soketler beklemesizdir, hepsi 'http_bekle' içinde yürür. Böylece duraklatılmış bir müzik
ya da yarım kalmış bir istek ötekileri bekletmez ve derlenmiş program (c_arka_uc.C_HTTP) iş parçacığı kullanmadan
birebir aynı davranır. Yalnız bu bilgisayardan (127.0.0.1) erişilir. Buradaki kural ya da ileti değişince C_HTTP de
değişir; ICERIK_TURLERI, SEBEPLER, RET_ILETILERI ve sınırlar oraya
buradan aktarılır.
"""

import errno
import os
import re
import select
import socket
import stat
import threading
import time

AZAMI_KAFA = 64 * 1024                 # istek satırı ve başlıklar
AZAMI_GOVDE = 16 * 1024 * 1024
AZAMI_BAGLANTI = 200
PARCA = 256 * 1024
OKUMA_SURESI = 30.0                    # yarım kalan istek bu kadar sessiz kalırsa bağlantı kapanır
SON_SURE = 2.0                         # yanıttan sonra istemcinin kapatması beklenir (erken kapatmak yanıtı kesebilir)
KAPATMA_SURESI = 5.0

ICERIK_TURLERI = (
    ("txt", "text/plain; charset=utf-8"), ("html", "text/html; charset=utf-8"), ("htm", "text/html; charset=utf-8"),
    ("css", "text/css; charset=utf-8"), ("js", "text/javascript; charset=utf-8"), ("mjs", "text/javascript; charset=utf-8"),
    ("json", "application/json; charset=utf-8"), ("csv", "text/csv; charset=utf-8"), ("md", "text/markdown; charset=utf-8"),
    ("xml", "application/xml; charset=utf-8"), ("svg", "image/svg+xml; charset=utf-8"), ("png", "image/png"),
    ("jpg", "image/jpeg"), ("jpeg", "image/jpeg"), ("gif", "image/gif"), ("webp", "image/webp"), ("avif", "image/avif"),
    ("ico", "image/x-icon"), ("mp3", "audio/mpeg"), ("ogg", "audio/ogg"), ("opus", "audio/ogg"), ("wav", "audio/wav"),
    ("flac", "audio/flac"), ("m4a", "audio/mp4"), ("mp4", "video/mp4"), ("webm", "video/webm"), ("pdf", "application/pdf"),
    ("wasm", "application/wasm"), ("woff", "font/woff"), ("woff2", "font/woff2"), ("ttf", "font/ttf"),
    ("zip", "application/zip"),
)
BILINMEYEN_TUR = "application/octet-stream"
SEBEPLER = (
    (200, "OK"), (201, "Created"), (202, "Accepted"), (204, "No Content"), (206, "Partial Content"),
    (301, "Moved Permanently"), (302, "Found"), (303, "See Other"), (304, "Not Modified"), (307, "Temporary Redirect"),
    (308, "Permanent Redirect"), (400, "Bad Request"), (401, "Unauthorized"), (403, "Forbidden"), (404, "Not Found"),
    (405, "Method Not Allowed"), (409, "Conflict"), (410, "Gone"), (413, "Content Too Large"), (415, "Unsupported Media Type"),
    (416, "Range Not Satisfiable"), (422, "Unprocessable Content"), (429, "Too Many Requests"),
    (431, "Request Header Fields Too Large"), (500, "Internal Server Error"), (501, "Not Implemented"),
    (503, "Service Unavailable"),
)
SUNUCU_BASLIKLARI = ("content-type", "content-length", "connection", "transfer-encoding")
# Sunucunun kendiliğinden verdiği yanıtların gövdesi
RET_ILETILERI = (
    (400, "Geçersiz istek"), (403, "Bu sunucuya yalnız localhost ya da 127.0.0.1 adıyla erişilir"), (413, "İstek gövdesi çok büyük"),
    (416, "İstenen aralık dosyada yok"), (431, "İstek başlıkları çok büyük"), (501, "Parçalı gövde desteklenmiyor"),
)

_TURLER = dict(ICERIK_TURLERI)
_SEBEP = dict(SEBEPLER)
_RET = dict(RET_ILETILERI)
_AD_KALIBI = re.compile(rb"[!#$%&'*+.^_`|~0-9A-Za-z-]+\Z")
_OKU, _BEKLER, _YAZ, _SON, _KAPALI = range(5)
_ACILAN = (errno.EAGAIN, errno.EWOULDBLOCK, errno.EINTR)


class Ret(Exception):
    """İsteği sunucu kendisi reddeder."""

    def __init__(self, kod):
        super().__init__(kod)
        self.kod = kod


class Baglanti:
    __slots__ = ("soket", "kapi", "durum", "gelen", "kafa_sonu", "govde_boyu", "no", "yontem", "yol", "sorgu", "basliklar",
                 "ek_basliklar", "giden", "konum", "dosya", "kalan", "son_an")

    def __init__(self, soket, kapi):
        self.soket, self.kapi, self.durum = soket, kapi, _OKU
        self.gelen, self.kafa_sonu, self.govde_boyu = bytearray(), -1, 0
        self.no, self.yontem, self.yol, self.sorgu, self.basliklar = 0, "", "", "", {}
        self.ek_basliklar, self.giden, self.konum, self.dosya, self.kalan = [], b"", 0, None, 0
        self.son_an = time.monotonic() + OKUMA_SURESI


_kilit = threading.RLock()
_dinleyenler = {}      # kapı -> dinleyen soket
_baglantilar = []
_istekler = {}         # istek numarası -> yanıt bekleyen bağlantı
_hazir = []            # programa henüz verilmemiş istekler (geliş sırasıyla)
_son_no = 0
_uyandir = None        # başka bir arı yanıt verdiğinde bekleyen poll'u uyandıran soket çifti


# ---------------------------------------------------------------- istek çözme
def _yuzde_coz(ham):
    """Yüzde kodlu yolu çözer; bozuk kodlama, UTF-8 olmayan ad, NUL ve '..' parçası reddedilir."""
    parcalar, i = bytearray(), 0
    while i < len(ham):
        b = ham[i]
        if b == 0x25:
            onalti = ham[i + 1:i + 3]
            if len(onalti) != 2 or not all(c in b"0123456789abcdefABCDEF" for c in onalti):
                raise Ret(400)
            b = int(onalti, 16)
            i += 2
        parcalar.append(b)
        i += 1
    try:
        yol = parcalar.decode("utf-8")
    except UnicodeDecodeError:
        raise Ret(400) from None
    if "\0" in yol or ".." in yol.replace("\\", "/").split("/"):
        raise Ret(400)
    return yol


def _kafa_coz(bag, kafa):
    """İstek satırını ve başlıkları çözer (kafa: boş satıra kadarki baytlar)."""
    satirlar = kafa.split(b"\r\n")
    ilk = satirlar[0].split(b" ")
    if len(ilk) != 3 or ilk[2] not in (b"HTTP/1.1", b"HTTP/1.0"):
        raise Ret(400)
    yontem, hedef = ilk[0], ilk[1]
    if not 0 < len(yontem) <= 20 or not all(0x41 <= c <= 0x5A for c in yontem):
        raise Ret(400)
    if hedef[:1] != b"/" or any(c < 0x21 or c == 0x7F for c in hedef):
        raise Ret(400)
    basliklar = {}
    for satir in satirlar[1:]:
        ad, iki_nokta, deger = satir.partition(b":")
        if not iki_nokta or not _AD_KALIBI.match(ad) or any((c < 0x20 and c != 9) or c == 0x7F for c in deger):
            raise Ret(400)
        ad, deger = ad.lower().decode("ascii"), deger.strip(b" \t")
        basliklar[ad] = basliklar[ad] + b", " + deger if ad in basliklar else deger
    if "host" not in basliklar:
        raise Ret(400)
    # Başka bir sitenin, kendi adını 127.0.0.1'e çevirerek (DNS yeniden bağlama) buraya ulaşması engellenir
    ad = basliklar["host"].lower()
    kok, iki_nokta, kapi = ad.rpartition(b":")
    if iki_nokta and all(0x30 <= c <= 0x39 for c in kapi):
        ad = kok
    if ad not in (b"localhost", b"127.0.0.1", b"[::1]"):
        raise Ret(403)
    if "transfer-encoding" in basliklar:
        raise Ret(501)
    boy = basliklar.get("content-length", b"0")
    if not boy or not all(0x30 <= c <= 0x39 for c in boy):
        raise Ret(400)
    if len(boy) > 18 or int(boy) > AZAMI_GOVDE:
        raise Ret(413)
    hedef, _, sorgu = hedef.partition(b"#")[0].partition(b"?")
    bag.yol = _yuzde_coz(hedef)
    bag.sorgu = sorgu.decode("utf-8", errors="replace")
    bag.yontem, bag.basliklar, bag.govde_boyu = yontem.decode("ascii"), basliklar, int(boy)


def _istegi_ilerlet(bag):
    """Gelen baytlar bir isteği tamamladıysa hazır sırasına koyar."""
    global _son_no
    try:
        if bag.kafa_sonu < 0:
            son = bag.gelen.find(b"\r\n\r\n")
            if son < 0 and len(bag.gelen) <= AZAMI_KAFA:
                return
            if son < 0 or son > AZAMI_KAFA:
                raise Ret(431)
            bag.kafa_sonu = son + 4
            _kafa_coz(bag, bytes(bag.gelen[:son]))
            if bag.govde_boyu > len(bag.gelen) - bag.kafa_sonu and bag.basliklar.get("expect", b"").lower() == b"100-continue":
                try:
                    bag.soket.send(b"HTTP/1.1 100 Continue\r\n\r\n")
                except OSError:
                    pass
        if len(bag.gelen) - bag.kafa_sonu < bag.govde_boyu:
            return
    except Ret as r:
        _reddet(bag, r.kod)
        return
    _son_no += 1
    bag.no, bag.durum = _son_no, _BEKLER
    _istekler[bag.no] = bag
    _hazir.append(bag)


# ---------------------------------------------------------------- yanıt
def _kafa_yaz(bag, kod, tur, uzunluk, ekler=()):
    satirlar = [f"HTTP/1.1 {kod} {_SEBEP.get(kod, '')}"]
    if kod not in (204, 304):
        satirlar += [f"Content-Type: {tur}", f"Content-Length: {uzunluk}"]
    satirlar += [f"{ad}: {deger}" for ad, deger in ekler]
    satirlar += [f"{ad}: {deger}" for ad, deger in bag.ek_basliklar]
    satirlar.append("Connection: close\r\n\r\n")
    return "\r\n".join(satirlar).encode("utf-8")


def _yanita_gec(bag, giden, dosya=None, kalan=0):
    _istekler.pop(bag.no, None)
    if bag in _hazir:
        _hazir.remove(bag)
    bag.giden, bag.konum, bag.dosya, bag.kalan, bag.durum = giden, 0, dosya, kalan, _YAZ
    bag.gelen = bytearray()
    _gonder(bag)
    if bag.durum == _YAZ and _uyandir is not None:
        try:
            _uyandir[1].send(b"x")
        except OSError:
            pass


def _reddet(bag, kod):
    govde = f"{kod} {_RET[kod]}\n".encode("utf-8")
    bag.ek_basliklar = []
    _yanita_gec(bag, _kafa_yaz(bag, kod, _TURLER["txt"], len(govde)) + (b"" if bag.yontem == "HEAD" else govde))


def _kapat(bag):
    bag.durum = _KAPALI
    if bag.dosya is not None:
        bag.dosya.close()
        bag.dosya = None
    bag.soket.close()
    _istekler.pop(bag.no, None)
    if bag in _hazir:
        _hazir.remove(bag)
    if bag in _baglantilar:
        _baglantilar.remove(bag)


def _gonder(bag):
    """Soket aldığı sürece (bir seferde en çok 4 parça: öteki bağlantılar beklemesin) yanıtı gönderir."""
    try:
        for _ in range(4):
            if bag.konum == len(bag.giden):
                if bag.kalan == 0:
                    bag.soket.shutdown(socket.SHUT_WR)
                    if bag.dosya is not None:
                        bag.dosya.close()
                        bag.dosya = None
                    bag.giden, bag.durum, bag.son_an = b"", _SON, time.monotonic() + SON_SURE
                    return
                bag.giden, bag.konum = bag.dosya.read(min(PARCA, bag.kalan)), 0
                if not bag.giden:              # dosya gönderilirken kısaldı: eksik yanıt bağlantı kesilerek belli edilir
                    _kapat(bag)
                    return
                bag.kalan -= len(bag.giden)
            bag.konum += bag.soket.send(memoryview(bag.giden)[bag.konum:])
    except OSError as e:
        if e.errno not in _ACILAN:
            _kapat(bag)


def _oku(bag):
    try:
        parca = bag.soket.recv(PARCA)
    except OSError as e:
        if e.errno not in _ACILAN:
            _kapat(bag)
        return
    if not parca:
        _kapat(bag)
    elif bag.durum == _OKU:
        bag.gelen += parca
        bag.son_an = time.monotonic() + OKUMA_SURESI
        _istegi_ilerlet(bag)


def _kabul_et(kapi, soket):
    while len(_baglantilar) < AZAMI_BAGLANTI:
        try:
            yeni, _ = soket.accept()
        except OSError as e:
            if e.errno in (errno.EMFILE, errno.ENFILE, errno.ENOMEM):
                raise
            return
        yeni.setblocking(False)
        _baglantilar.append(Baglanti(yeni, kapi))


def _yokla(okunacak, yazilacak, sure):
    """Hazır olan dosya tanımlayıcıları (okunur, yazılır); sure None ise sınırsız bekler."""
    if hasattr(select, "poll"):
        p = select.poll()
        for fd in okunacak:
            p.register(fd, select.POLLIN)
        for fd in yazilacak:
            p.register(fd, select.POLLOUT)
        olan = {fd for fd, _ in p.poll(None if sure is None else int(sure * 1000) + 1 if sure > 0 else 0)}
        return olan
    o, y, h = select.select(okunacak, yazilacak, yazilacak, sure)
    return set(o) | set(y) | set(h)


def _bir_tur(bitis):
    """Bağlantıları bir kez yoklar ve ilerletir; bitis: en geç bu ana kadar beklenir (None: sınırsız)."""
    global _uyandir
    with _kilit:
        if _uyandir is None:
            _uyandir = socket.socketpair()
            for s in _uyandir:
                s.setblocking(False)
        simdi = time.monotonic()
        for bag in list(_baglantilar):
            if bag.durum in (_OKU, _SON) and simdi >= bag.son_an:
                _kapat(bag)
        anlar = [b.son_an for b in _baglantilar if b.durum in (_OKU, _SON)] + ([] if bitis is None else [bitis])
        okur = {b.soket.fileno(): b for b in _baglantilar if b.durum in (_OKU, _SON)}
        yazar = {b.soket.fileno(): b for b in _baglantilar if b.durum == _YAZ}
        dinler = {s.fileno(): (k, s) for k, s in _dinleyenler.items()} if len(_baglantilar) < AZAMI_BAGLANTI else {}
        zil = _uyandir[0].fileno()
    try:
        olan = _yokla([*okur, *dinler, zil], list(yazar), min(3600.0, max(0.0, min(anlar) - simdi)) if anlar else None)
    except (OSError, ValueError):              # bu sırada başka bir arı bir soketi kapattı
        return
    with _kilit:
        for fd in olan:
            if fd == zil:
                try:
                    _uyandir[0].recv(4096)
                except OSError:
                    pass
            elif fd in dinler:
                kapi, s = dinler[fd]
                if _dinleyenler.get(kapi) is s:
                    _kabul_et(kapi, s)
            else:
                bag = okur.get(fd) or yazar[fd]
                if bag.durum in (_OKU, _SON):
                    _oku(bag)
                elif bag.durum == _YAZ:
                    _gonder(bag)


# ---------------------------------------------------------------- yerleşiklerin kullandığı işlevler
def dinle(kapi):
    """127.0.0.1 üzerinde kapıyı dinlemeye başlar, dinlenen kapıyı döndürür (0: işletim sistemi boş bir kapı seçer)."""
    with _kilit:
        if kapi in _dinleyenler:
            return kapi
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            if os.name == "posix":
                s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            s.bind(("127.0.0.1", kapi))
            s.listen(128)
            s.setblocking(False)
        except OSError:
            s.close()
            raise
        kapi = s.getsockname()[1]
        _dinleyenler[kapi] = s
        return kapi


def dinliyor_mu(kapi):
    return kapi in _dinleyenler


def bekle(kapi, sure):
    """Kapıya gelen sıradaki isteği (Baglanti) döndürür; sure saniye içinde gelmezse ya da kapı kapatılırsa None."""
    bitis = None if sure is None else time.monotonic() + sure
    while True:
        with _kilit:
            for i, bag in enumerate(_hazir):
                if bag.kapi == kapi:
                    return _hazir.pop(i)
            if kapi not in _dinleyenler:
                return None
        _bir_tur(bitis)
        if bitis is not None and time.monotonic() >= bitis:
            with _kilit:
                if not any(b.kapi == kapi for b in _hazir):
                    return None


def istek(no):
    """Yanıt bekleyen isteğin bağlantısı; yoksa None."""
    return _istekler.get(no)


def govde(bag):
    return bytes(bag.gelen[bag.kafa_sonu:bag.kafa_sonu + bag.govde_boyu])


def icerik_turu(tur):
    """'html' gibi kısa ad ya da 'image/png' gibi tam tür -> Content-Type değeri; tanınmıyorsa None."""
    if "/" in tur:
        return tur if deger_gecerli_mi(tur) else None
    return _TURLER.get(tur)


def ad_gecerli_mi(ad):
    return _AD_KALIBI.match(ad.encode("utf-8", "replace")) is not None


def deger_gecerli_mi(deger):
    return not any((c < " " and c != "\t") or c == "\x7f" for c in deger)


def yanitla(bag, kod, tur, icerik):
    with _kilit:
        kafa = _kafa_yaz(bag, kod, tur, len(icerik))
        _yanita_gec(bag, kafa if bag.yontem == "HEAD" or kod in (204, 304) else kafa + icerik)


def dosya_gonder(bag, yol, tur):
    """Dosyayı (istenmişse yalnız bir bölümünü) gönderir; öyle bir dosya yoksa False döner ve istek yanıt beklemeyi sürdürür."""
    try:
        if not stat.S_ISREG(os.stat(yol).st_mode):
            return False
        dosya = open(yol, "rb", buffering=0)
    except (FileNotFoundError, NotADirectoryError):
        return False
    with _kilit:
        st = os.fstat(dosya.fileno())
        boy, etiket = st.st_size, f'"{st.st_mtime_ns:x}-{st.st_size:x}"'
        if tur is None:
            tur = _TURLER.get(os.path.basename(yol).rpartition(".")[2].lower() if "." in os.path.basename(yol) else "", BILINMEYEN_TUR)
        ekler = [("ETag", etiket), ("Accept-Ranges", "bytes")]
        if not any(ad.lower() == "cache-control" for ad, _ in bag.ek_basliklar):
            ekler.append(("Cache-Control", "no-cache"))    # tarayıcı her seferinde sorar; değişmemişse 304 alır
        eslesen = [e.strip().removeprefix("W/") for e in bag.basliklar.get("if-none-match", b"").decode("utf-8", "replace").split(",")]
        kod, bas, adet = 200, 0, boy
        if etiket in eslesen or eslesen == ["*"]:
            kod, adet = 304, 0
        elif bag.basliklar.get("if-range", etiket.encode()) == etiket.encode():
            m = re.match(rb"bytes=(\d{0,18})-(\d{0,18})\Z", bag.basliklar.get("range", b""))
            if m and m.groups() != (b"", b""):
                if m[1]:
                    bas, son = int(m[1]), min(int(m[2]) if m[2] else boy - 1, boy - 1)
                    gecerli = not m[2] or int(m[2]) >= bas
                else:
                    bas, son, gecerli = max(0, boy - int(m[2])), boy - 1, True
                if not gecerli:
                    bas = 0
                elif bas > son:
                    dosya.close()
                    govde_ = f"416 {_RET[416]}\n".encode("utf-8")
                    kafa = _kafa_yaz(bag, 416, _TURLER["txt"], len(govde_), [("Content-Range", f"bytes */{boy}")])
                    _yanita_gec(bag, kafa if bag.yontem == "HEAD" else kafa + govde_)
                    return True
                else:
                    kod, adet = 206, son - bas + 1
                    ekler.append(("Content-Range", f"bytes {bas}-{son}/{boy}"))
        kafa = _kafa_yaz(bag, kod, tur, adet, ekler)
        if bag.yontem == "HEAD" or adet == 0:
            dosya.close()
            _yanita_gec(bag, kafa)
        else:
            dosya.seek(bas)
            _yanita_gec(bag, kafa, dosya, adet)
        return True


def kapat(kapi):
    """Dinlemeyi bitirir. Başlamış yanıtların gitmesi en çok KAPATMA_SURESI beklenir, yanıtlanmamış istekler kapanır."""
    with _kilit:
        s = _dinleyenler.pop(kapi, None)
        if s is None:
            return False
        s.close()
        for bag in list(_baglantilar):
            if bag.kapi == kapi and bag.durum in (_OKU, _BEKLER):
                _kapat(bag)
        if _uyandir is not None:
            try:
                _uyandir[1].send(b"x")          # bu kapıyı bekleyen arı varsa uyansın
            except OSError:
                pass
    bitis = time.monotonic() + KAPATMA_SURESI
    while time.monotonic() < bitis and any(b.kapi == kapi and b.durum in (_YAZ, _SON) for b in list(_baglantilar)):
        _bir_tur(bitis)
    with _kilit:
        for bag in list(_baglantilar):
            if bag.kapi == kapi:
                _kapat(bag)
    return True
