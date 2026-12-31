/*
 * Petek Çevrimdışı Güvenli Motoru (ogretici_motor.js)
 *
 * docs/ogretici.html ve petek_oyun_alani.html sunucusuz (file://) açıldığında Petek kodunu
 * tarayıcıda çalıştırır. Temel kural: motor bir programı ya başvuru yorumlayıcısıyla
 * (yorumlayici.py, web.py'deki petek_kodu_calistir) BİREBİR aynı sonuçla çalıştırır
 * ya da "çevrimdışı motorda desteklenmiyor" diyerek açıkça reddeder; asla sessizce
 * farklı çıktı vermez.
 *
 * Yapı: belirtec.py / ayristirici.py / yorumlayici.py / calisma.py / yerlesik.py / cizim.py
 * işlevleri aynı adlar ve aynı akışla JS'ye taşınmıştır. Anahtar kelime tabloları ve
 * yerleşik işlev bilgileri Python tarafından üretilip VERI olarak gömülür
 * (ogretici.py: motor_js_uret). Motor ≡ yorumlayıcı denkliği test_ogretici_motor.py ile
 * sınanır.
 */
(function (kok) {
"use strict";

const VERI = /*__PETEK_MOTOR_VERISI__*/null;

// ===========================================================================
// 0. Ret ve Petek hataları
// ===========================================================================

class Desteklenmiyor extends Error {
  constructor(neden) { super(neden); this.neden = neden; }
}
function ret(neden) { throw new Desteklenmiyor(neden); }

class PHata extends Error {
  constructor(sinif, mesaj, o) {
    super(mesaj);
    o = o || {};
    this.sinif = sinif;
    this.mesaj = mesaj;
    this.satir = (o.satir === undefined) ? null : o.satir;
    this.sutun = (o.sutun === undefined) ? null : o.sutun;
    this.dosya = o.dosya || "<kod>";
    this.kaynak = (o.kaynak === undefined) ? null : o.kaynak;
    this.ipucu = (o.ipucu === undefined) ? null : o.ipucu;
  }
  // İpucu metni ya da null; işlev verildiyse ilk okunduğunda hesaplanır (hata.PetekHatasi.ipucu)
  get ipucu() { if (typeof this._ipucu === "function") this._ipucu = this._ipucu(); return this._ipucu; }
  set ipucu(deger) { this._ipucu = deger; }
}
function czh(mesaj, o) { return new PHata("CalismaZamaniHatasi", mesaj, o); }
function czhMi(e) {
  return e instanceof PHata && (e.sinif === "CalismaZamaniHatasi" || e.sinif === "DogrulamaHatasi");
}

// İç denetim akışı (Python: DonusIadesi, KirKontrolu, DevamKontrolu)
class DonusIadesi { constructor(deger) { this.deger = deger; } }
const KIR = { kir: true };
const DEVAM = { devam: true };

const TUR_ADLARI = {
  SozcukHatasi: "Sözcük Hatası",
  SozdizimHatasi: "Sözdizim Hatası",
  CalismaZamaniHatasi: "Çalışma Zamanı Hatası",
  DogrulamaHatasi: "Doğrulama Hatası",
  ZamanAsimiHatasi: "Zaman Aşımı",
};

function ansiSil(s) { return s.replace(/\x1b\[[0-9;]*m/g, ""); }

// hata.py: PetekHatasi.bicimlendir (web.py renk kodlarını siler)
function bicimlendir(h) {
  const tur = TUR_ADLARI[h.sinif] || h.sinif;
  let baslik = `🐝 [Petek ${tur}] ${h.dosya}`;
  if (h.satir !== null) {
    baslik += ` - Satır ${h.satir}`;
    if (h.sutun !== null && h.sutun > 0) baslik += `, Sütun ${h.sutun}`;
  }
  const c = [baslik, `  ${h.mesaj}`];
  if (h.kaynak && h.satir !== null) {
    const satirlar = pySplitlines(h.kaynak);
    if (0 < h.satir && h.satir <= satirlar.length) {
      const kod = satirlar[h.satir - 1];
      const no = `${h.satir} | `;
      c.push(`  ${no}${kod}`);
      if (h.sutun !== null && h.sutun > 0) c.push(`  ${" ".repeat(no.length + h.sutun - 1)}^`);
    }
  }
  if (h.ipucu) c.push(`  🍯 Petek İpucu: ${h.ipucu}`);
  return ansiSil(c.join("\n"));
}

// ===========================================================================
// 1. Python uyumlu metin yardımcıları
// ===========================================================================

const PY_BOSLUK = new Set([
  "\t", "\n", "\v", "\f", "\r", "\x1c", "\x1d", "\x1e", "\x1f", " ", "\x85", "\xa0",
  " ", " ", " ", " ", " ", " ", " ", " ",
  " ", " ", " ", " ", " ", " ", " ", " ", "　",
]);

function pyStrip(s) {
  let a = 0, b = s.length;
  while (a < b && PY_BOSLUK.has(s[a])) a++;
  while (b > a && PY_BOSLUK.has(s[b - 1])) b--;
  return s.slice(a, b);
}
function pyRstrip(s) {
  let b = s.length;
  while (b > 0 && PY_BOSLUK.has(s[b - 1])) b--;
  return s.slice(0, b);
}
function pyLstrip(s) {
  let a = 0;
  while (a < s.length && PY_BOSLUK.has(s[a])) a++;
  return s.slice(a);
}
function pyBosluklaBol(s) {   // str.split()
  const out = [];
  let cur = null;
  for (const c of s) {
    if (PY_BOSLUK.has(c)) { if (cur !== null) { out.push(cur); cur = null; } }
    else cur = (cur === null) ? c : cur + c;
  }
  if (cur !== null) out.push(cur);
  return out;
}
function pySplitlines(s) {
  const out = [];
  let i = 0, bas = 0;
  const n = s.length;
  while (i < n) {
    const c = s[i];
    if (c === "\n" || c === "\r" || c === "\v" || c === "\f" || c === "\x1c" || c === "\x1d" ||
        c === "\x1e" || c === "\x85" || c === " " || c === " ") {
      out.push(s.slice(bas, i));
      if (c === "\r" && s[i + 1] === "\n") i++;
      i++;
      bas = i;
    } else i++;
  }
  if (bas < n) out.push(s.slice(bas));
  return out;
}
function kp(s) { return Array.from(s); }                 // kod noktaları
function kpUzunluk(s) { let n = 0; for (const _ of s) n++; return n; }
// Uzun metinde s[i] ve dilim her erişimde kod noktalarını baştan çıkarmasın: son birkaç uzun metnin kod noktası
// dizisi (vekil çift yoksa kod noktası = UTF-16 birimi, metnin kendisi) en son kullanılan önde tutulur.
const KP_ONBELLEK = [];
function kpOnbellekli(s) {
  for (let j = 0; j < KP_ONBELLEK.length; j++) {
    const g = KP_ONBELLEK[j];
    if (g.s === s) { if (j > 0) { KP_ONBELLEK.splice(j, 1); KP_ONBELLEK.unshift(g); } return g.ogeler; }
  }
  const ogeler = /[\uD800-\uDFFF]/.test(s) ? Array.from(s) : s;
  if (s.length >= 64) { KP_ONBELLEK.unshift({ s, ogeler }); if (KP_ONBELLEK.length > 8) KP_ONBELLEK.pop(); }
  return ogeler;
}
function metinUzunlugu(s) {
  for (const g of KP_ONBELLEK) if (g.s === s) return g.ogeler.length;
  return kpUzunluk(s);
}

const HARF_RE = /^\p{L}$/u;
const HARF_RAKAM_RE = /^[\p{L}\p{N}]$/u;
function pyIsalpha(s) { return s.length > 0 && /^\p{L}+$/u.test(s); }
function pyBuyukHarfleBaslar(s) {   // Python s[:1].isupper()
  const c = [...s][0];
  return c !== undefined && c !== c.toLowerCase() && c === c.toUpperCase();
}

function turkceKucuk(s) {
  let r = "";
  for (const c of s) r += (c === "I") ? "ı" : (c === "İ") ? "i" : c.toLowerCase();
  return r;
}
function turkceBuyuk(s) {
  let r = "";
  for (const c of s) r += (c === "i") ? "İ" : (c === "ı") ? "I" : c.toUpperCase();
  return r;
}
const KATLA = { "ç": "c", "ğ": "g", "ı": "i", "ö": "o", "ş": "s", "ü": "u" };
function asciiKatla(s) {
  let r = "";
  for (const c of turkceKucuk(String(s))) r += KATLA[c] || c;
  return r;
}

// Python str.isprintable() karşılığı (repr kaçışları için)
const BASILAMAZ_RE = /[\p{Cc}\p{Cf}\p{Cs}\p{Co}\p{Cn}\p{Zl}\p{Zp}\p{Zs}]/u;
function pyMetinRepr(s) {
  const tirnak = (s.includes("'") && !s.includes('"')) ? '"' : "'";
  let r = tirnak;
  for (const c of s) {
    if (c === tirnak || c === "\\") r += "\\" + c;
    else if (c === "\t") r += "\\t";
    else if (c === "\n") r += "\\n";
    else if (c === "\r") r += "\\r";
    else if (c !== " " && BASILAMAZ_RE.test(c)) {
      const kod = c.codePointAt(0);
      if (kod < 0x100) r += "\\x" + kod.toString(16).padStart(2, "0");
      else if (kod < 0x10000) r += "\\u" + kod.toString(16).padStart(4, "0");
      else r += "\\U" + kod.toString(16).padStart(8, "0");
    } else r += c;
  }
  return r + tirnak;
}

// textwrap.dedent: yalnız boşluk/sekme girintili olağan durumlar; ötekiler reddedilir
function dedent(metin) {
  // Python 3.10–3.14 textwrap.dedent sürümleri yalnız boşluk/sekme girintisinde aynı davranır
  if (metin.includes("\r")) ret("Kaynakta CR (\\r) karakteri");
  const satirlar = metin.split("\n");
  for (const s of satirlar) {
    for (let i = 0; i < s.length && PY_BOSLUK.has(s[i]); i++) {
      if (s[i] !== " " && s[i] !== "\t") ret("Satır başında olağan dışı boşluk karakteri");
    }
  }
  const temiz = satirlar.map(s => /^[ \t]+$/.test(s) ? "" : s);
  let pay = null;
  for (const s of temiz) {
    const m = /^([ \t]*)[^ \t]/.exec(s);
    if (!m) continue;
    const g = m[1];
    if (pay === null) pay = g;
    else if (g.startsWith(pay)) { /* aynı */ }
    else if (pay.startsWith(g)) pay = g;
    else {
      let i = 0;
      while (i < pay.length && i < g.length && pay[i] === g[i]) i++;
      pay = pay.slice(0, i);
    }
  }
  if (!pay) return temiz.join("\n");
  return temiz.map(s => s.startsWith(pay) ? s.slice(pay.length) : s).join("\n");
}

// ===========================================================================
// 2. Ondalık sayılar (Python decimal, varsayılan bağlam: 28 basamak, ROUND_HALF_EVEN)
// ===========================================================================

const PREC = 28, EMAX = 999999, EMIN = -999999;
const ETINY = EMIN - PREC + 1, ETOP = EMAX - PREC + 1;
const ON_KUVVET = [1n];
function onK(n) {
  if (n < 0) throw new Error("negatif kuvvet");
  if (n > 20000) ret("Çok büyük ondalık basamak sayısı");
  while (ON_KUVVET.length <= n) ON_KUVVET.push(ON_KUVVET[ON_KUVVET.length - 1] * 10n);
  return ON_KUVVET[n];
}
function basamak(k) { return k === 0n ? 1 : (k < 0n ? (-k).toString().length : k.toString().length); }

class Ondalik {
  // değer = (-1)^isaret * k * 10^us
  constructor(isaret, k, us) { this.isaret = isaret; this.k = k; this.us = us; }
}

class Kesir {   // fractions.Fraction: sadeleşmiş, payda > 0 (yalnız kesirYap ile kurulur)
  constructor(p, q) { this.p = p; this.q = q; }
}
function ebob(a, b) { if (a < 0n) a = -a; if (b < 0n) b = -b; while (b !== 0n) [a, b] = [b, a % b]; return a; }
function kesirYap(p, q) {
  if (q < 0n) { p = -p; q = -q; }
  const g = ebob(p, q);
  return g > 1n ? new Kesir(p / g, q / g) : new Kesir(p, q);
}
function ondalikKesir(o) {   // Fraction(Decimal): ondalığın kesin değeri
  const k = o.isaret ? -o.k : o.k;
  return o.us >= 0 ? new Kesir(k * onK(o.us), 1n) : kesirYap(k, onK(-o.us));
}
function kesireCevir(v) {   // karşılaştırma ve eşitlik için kesin dönüşüm (mantık 0/1, tam, ondalık)
  if (v instanceof Kesir) return v;
  if (typeof v === "boolean") return new Kesir(v ? 1n : 0n, 1n);
  if (typeof v === "bigint") return new Kesir(v, 1n);
  return ondalikKesir(v);
}
function kesirSayisiMi(v) { return typeof v === "bigint" || typeof v === "boolean" || v instanceof Ondalik || v instanceof Kesir; }
function kesirKars(a, b) { const d = a.p * b.q - b.p * a.q; return d < 0n ? -1 : (d > 0n ? 1 : 0); }
function kesirOndalik(v) { return v instanceof Kesir ? islem(v.p, "/", v.q) : v; }   // calisma._kesir_ondalik
const KESIR_YOK = {};
function kesirIslem(sol, islec, sag) {   // calisma._kesir_islem
  if (islec === "==" || islec === "!=") return KESIR_YOK;
  if (!kesirSayisiMi(sol) || !kesirSayisiMi(sag)) return KESIR_YOK;
  if (islec === "<" || islec === "<=" || islec === ">" || islec === ">=") {
    const c = kesirKars(kesireCevir(sol), kesireCevir(sag));
    return islec === "<" ? c < 0 : islec === "<=" ? c <= 0 : islec === ">" ? c > 0 : c >= 0;
  }
  if (sol instanceof Ondalik || sag instanceof Ondalik) return islem(kesirOndalik(sol), islec, kesirOndalik(sag));
  const a = kesireCevir(sol), b = kesireCevir(sag);
  switch (islec) {
    case "+": return kesirYap(a.p * b.q + b.p * a.q, a.q * b.q);
    case "-": return kesirYap(a.p * b.q - b.p * a.q, a.q * b.q);
    case "*": return kesirYap(a.p * b.p, a.q * b.q);
    case "/":
      if (b.p === 0n) throw czh("Sıfıra bölme hatası: Bir sayı 0'a bölünemez.");
      return kesirYap(a.p * b.q, a.q * b.p);
    case "//":
      if (b.p === 0n) throw czh("Sıfıra bölme hatası.");
      return pyTamBol(a.p * b.q, a.q * b.p);
    case "%": {
      if (b.p === 0n) throw czh("Sıfıra göre mod alınamaz.");
      const t = pyTamBol(a.p * b.q, a.q * b.p);
      return kesirYap(a.p * b.q - t * b.p * a.q, a.q * b.q);
    }
    case "**":
      if (b.q === 1n) {
        const e = b.p;
        if (a.p === 0n && e < 0n) throw czh("Sıfırın negatif kuvveti alınamaz.");
        const buyuk = a.p < 0n ? -a.p : a.p;
        usSiniriniDenetle(buyuk > a.q ? buyuk : a.q, e < 0n ? -e : e);
        if (e > 100000n || e < -100000n) ret("Çok büyük kesir üssü");
        return e >= 0n ? kesirYap(a.p ** e, a.q ** e) : kesirYap(a.q ** -e, a.p ** -e);
      }
      return islem(kesirOndalik(a), "**", kesirOndalik(b));
  }
  return KESIR_YOK;
}
function ondalikMetinden(s) {
  let isaret = 0, usEk = 0;
  if (s[0] === "-" || s[0] === "+") { isaret = (s[0] === "-") ? 1 : 0; s = s.slice(1); }
  const eIdx = s.search(/[eE]/);
  if (eIdx >= 0) {
    const usStr = s.slice(eIdx + 1);
    if (!/^[+-]?[0-9]+$/.test(usStr)) ret("Geçersiz ondalık metni");
    const u = Number(usStr);
    if (!Number.isSafeInteger(u)) ret("Geçersiz ondalık üssü");
    usEk = u;
    s = s.slice(0, eIdx);
  }
  const nokta = s.indexOf(".");
  let tam = s, kesir = "";
  if (nokta >= 0) { tam = s.slice(0, nokta); kesir = s.slice(nokta + 1); }
  if (!/^[0-9]*$/.test(tam) || !/^[0-9]*$/.test(kesir) || (tam + kesir).length === 0) ret("Geçersiz ondalık metni");
  if ((tam + kesir).length > 4000) ret("Çok uzun ondalık sayı");
  return new Ondalik(isaret, BigInt(tam + kesir), -kesir.length + usEk);
}
function ondalikTamdan(n) { return new Ondalik(n < 0n ? 1 : 0, n < 0n ? -n : n, 0); }

function duzelt(o) {   // Decimal._fix (yalnız sonlu sayılar; uç durumlar reddedilir)
  if (o.k === 0n) {   // sıfırın üssü sessizce [ETINY, EMAX] aralığına kırpılır (Clamped tuzak değildir)
    if (o.us < ETINY) return new Ondalik(o.isaret, 0n, ETINY);
    if (o.us > EMAX) return new Ondalik(o.isaret, 0n, EMAX);
    return o;
  }
  const d = basamak(o.k);
  let usMin = d + o.us - PREC;
  if (usMin > ETOP) ret("Ondalık taşma");
  if (usMin < ETINY) ret("Ondalık alt taşma");
  if (o.us < usMin) {
    const atilan = usMin - o.us;
    const bolen = onK(atilan);
    let q = o.k / bolen;
    const r = o.k % bolen;
    const yarim = bolen / 2n;
    if (r > yarim || (r === yarim && (q % 2n === 1n))) q += 1n;
    if (basamak(q) > PREC) { q /= 10n; usMin += 1; }
    if (usMin > ETOP) ret("Ondalık taşma");
    return new Ondalik(o.isaret, q, usMin);
  }
  return o;
}

function ondalikTopla(a, b) {
  const us = Math.min(a.us, b.us);
  if (a.k === 0n && b.k === 0n) return duzelt(new Ondalik(Math.min(a.isaret, b.isaret), 0n, us));
  if (a.k === 0n || b.k === 0n) {   // Decimal.__add__: sıfırın üssü öteki sayıyı en çok PREC + 1 basamak kaydırır
    const o = a.k === 0n ? b : a;
    const usK = Math.max(us, o.us - PREC - 1);
    return duzelt(new Ondalik(o.isaret, o.k * onK(o.us - usK), usK));
  }
  if (Math.abs(a.us - b.us) > 2000) ret("Ondalık üs farkı çok büyük");
  const ka = (a.isaret ? -a.k : a.k) * onK(a.us - us);
  const kb = (b.isaret ? -b.k : b.k) * onK(b.us - us);
  const t = ka + kb;
  if (t === 0n) return duzelt(new Ondalik(0, 0n, us));
  return duzelt(new Ondalik(t < 0n ? 1 : 0, t < 0n ? -t : t, us));
}
function ondalikEksi(a) {   // Decimal.__neg__
  if (a.k === 0n) return duzelt(new Ondalik(0, 0n, a.us));
  return duzelt(new Ondalik(a.isaret ? 0 : 1, a.k, a.us));
}
function ondalikMutlak(a) {  // Decimal.__abs__
  if (a.k === 0n) return duzelt(new Ondalik(0, 0n, a.us));
  return duzelt(new Ondalik(0, a.k, a.us));
}
function ondalikCikar(a, b) {
  return ondalikTopla(a, new Ondalik(b.isaret ? 0 : 1, b.k, b.us));
}
function ondalikCarp(a, b) {
  return duzelt(new Ondalik(a.isaret ^ b.isaret, a.k * b.k, a.us + b.us));
}
function ondalikBol(a, b) {   // Decimal.__truediv__
  if (b.k === 0n) ret("Ondalık sıfıra bölme");
  const isaret = a.isaret ^ b.isaret;
  let us, q;
  if (a.k === 0n) { us = a.us - b.us; q = 0n; }
  else {
    const shift = basamak(b.k) - basamak(a.k) + PREC + 1;
    us = a.us - b.us - shift;
    let r;
    if (shift >= 0) { const p = a.k * onK(shift); q = p / b.k; r = p % b.k; }
    else { const p = b.k * onK(-shift); q = a.k / p; r = a.k % p; }
    if (r !== 0n) { if (q % 5n === 0n) q += 1n; }
    else {
      const ideal = a.us - b.us;
      while (us < ideal && q % 10n === 0n) { q /= 10n; us += 1; }
    }
  }
  return duzelt(new Ondalik(isaret, q, us));
}
function ondalikKarsilastir(a, b) {
  const sa = a.k === 0n ? 0 : (a.isaret ? -1 : 1);
  const sb = b.k === 0n ? 0 : (b.isaret ? -1 : 1);
  if (sa !== sb) return sa < sb ? -1 : 1;
  if (sa === 0) return 0;
  const adjA = basamak(a.k) + a.us, adjB = basamak(b.k) + b.us;
  if (adjA !== adjB) { const c = adjA < adjB ? -1 : 1; return sa > 0 ? c : -c; }
  const us = Math.min(a.us, b.us);
  const ka = a.k * onK(a.us - us), kb = b.k * onK(b.us - us);
  const c = ka < kb ? -1 : (ka > kb ? 1 : 0);
  return sa > 0 ? c : -c;
}
function ondalikTamMi(a) {
  if (a.k === 0n || a.us >= 0) return true;
  if (-a.us > basamak(a.k) + 5) return false;
  return a.k % onK(-a.us) === 0n;
}
function ondalikKesik(a) {    // int(Decimal): sıfıra doğru
  let v;
  if (a.us >= 0) v = a.k * onK(a.us);
  else if (-a.us > basamak(a.k)) v = 0n;
  else v = a.k / onK(-a.us);
  return a.isaret ? -v : v;
}
function ondalikTaban(a) {    // math.floor(Decimal)
  const t = ondalikKesik(a);
  if (a.isaret && !ondalikTamMi(a)) return t - 1n;
  return t;
}
function ondalikTavan(a) {
  const t = ondalikKesik(a);
  if (!a.isaret && !ondalikTamMi(a)) return t + 1n;
  return t;
}
function ondalikStr(a) {      // Decimal.__str__
  const isaret = a.isaret ? "-" : "";
  const int = a.k.toString();
  const solBasamak = a.us + int.length;
  let nokta;
  if (a.us <= 0 && solBasamak > -6) nokta = solBasamak;
  else nokta = 1;
  let tam, kesir;
  if (nokta <= 0) { tam = "0"; kesir = "." + "0".repeat(-nokta) + int; }
  else if (nokta >= int.length) { tam = int + "0".repeat(nokta - int.length); kesir = ""; }
  else { tam = int.slice(0, nokta); kesir = "." + int.slice(nokta); }
  let us = "";
  if (solBasamak !== nokta) {
    const e = solBasamak - nokta;
    us = "E" + (e >= 0 ? "+" : "-") + Math.abs(e);
  }
  return isaret + tam + kesir + us;
}
function ondalikKok(a) {      // Decimal.sqrt (birebir aktarım)
  if (a.k === 0n) return duzelt(new Ondalik(a.isaret, 0n, Math.floor(a.us / 2)));
  if (a.isaret) ret("Negatif sayının ondalık karekökü");
  const prec = PREC + 1;
  let e = a.us >> 1;
  let c, l;
  const uzun = basamak(a.k);
  if (a.us & 1) { c = a.k * 10n; l = (uzun >> 1) + 1; }
  else { c = a.k; l = (uzun + 1) >> 1; }
  const shift = prec - l;
  let exact;
  if (shift >= 0) { c *= onK(2 * shift); exact = true; }
  else { const b = onK(-2 * shift); const r = c % b; c = c / b; exact = (r === 0n); }
  e -= shift;
  let n = onK(prec);
  for (;;) {
    const q = c / n;
    if (n <= q) break;
    n = (n + q) >> 1n;
  }
  exact = exact && (n * n === c);
  if (exact) {
    if (shift >= 0) n = n / onK(shift);
    else n = n * onK(-shift);
    e += shift;
  } else if (n % 5n === 0n) n += 1n;
  return duzelt(new Ondalik(0, n, e));
}

// calisma.sayi_metinlestir: en çok 15 anlamlı basamak, ROUND_HALF_UP, sondaki sıfırlar atılır
function tamMetni(n) {
  return n.toString();   // tam sayılar sınırsız (Petek, Python'un 4300 basamak sınırını kaldırır)
}
function sayiMetni(v) {
  if (typeof v === "bigint") return tamMetni(v);
  if (v.k === 0n) return "0";
  let k = v.k, us = v.us;
  const d = basamak(k);
  if (d > 15) {
    const at = d - 15;
    const bol = onK(at);
    let q = k / bol;
    const r = k % bol;
    if (r * 2n >= bol) q += 1n;
    us += at;
    if (basamak(q) > 15) { q /= 10n; us += 1; }
    k = q;
  }
  if (basamak(k) + us - 1 > EMAX) ret("Ondalık taşma (yazdırma)");
  while (k % 10n === 0n) { k /= 10n; us += 1; }
  if (us > 100000 || us < -100000) ret("Yazdırılamayacak kadar uzun sayı");
  let s = k.toString();
  if (us >= 0) s = s + "0".repeat(us);
  else if (-us < s.length) { const n = s.length + us; s = s.slice(0, n) + "." + s.slice(n); }
  else s = "0." + "0".repeat(-us - s.length) + s;
  return (v.isaret ? "-" : "") + s;
}

// ===========================================================================
// 3. Değer türleri ve Python anlamında temel işlemler
// ===========================================================================

class Sozluk {
  constructor(modul) { this.m = new Map(); this.modul = !!modul; }
  // anahtar kodu -> [özgün anahtar, değer]
  al(anahtar) { const g = this.m.get(anahtarKodu(anahtar)); return g === undefined ? undefined : g[1]; }
  var(anahtar) { return this.m.has(anahtarKodu(anahtar)); }
  koy(anahtar, deger) {
    const kod = anahtarKodu(anahtar);
    const g = this.m.get(kod);
    if (g) g[1] = deger; else this.m.set(kod, [anahtar, deger]);
  }
  sil(anahtar) { const kod = anahtarKodu(anahtar); const g = this.m.get(kod); this.m.delete(kod); return g; }
  anahtarlar() { return Array.from(this.m.values(), g => g[0]); }
  degerler() { return Array.from(this.m.values(), g => g[1]); }
  get boyut() { return this.m.size; }
}

const KUME_ELEMAN_IPUCU = "Küme elemanları sayı, metin, mantık ya da boş gibi değişmez değerler olmalıdır.";
const KUME_ISLEM_IPUCU = "Kümelerde birleşim(A, B), kesişim(A, B) ve fark(A, B) kullanılır.";
class Kume {   // calisma.Kume: ekleme sıralı; elemanlar sözlük anahtarı eşitliğiyle (anahtarKodu) karşılaştırılır
  constructor() { this.m = new Map(); }
  kod(x, eylem) {
    try { return anahtarKodu(x); }
    catch (e) {
      if (e instanceof HashlenemezHata) {
        throw czh(eylem === "ekle" ? `Kümeye ${turAdi(x)} türünde eleman eklenemez.` : `Kümede ${turAdi(x)} türünde eleman aranamaz.`,
          { ipucu: KUME_ELEMAN_IPUCU });
      }
      throw e;
    }
  }
  ekle(x) { const k = this.kod(x, "ekle"); if (!this.m.has(k)) this.m.set(k, x); }
  varMi(x) { return this.m.has(this.kod(x, "ara")); }
  sil(x) { this.m.delete(anahtarKodu(x)); }
  ogeler() { return Array.from(this.m.values()); }
  get boyut() { return this.m.size; }
}
class HashlenemezHata { constructor(deger) { this.deger = deger; } }
const KIMLIK_NOLARI = new WeakMap();   // işlev, kalıp ve metotlar kimlikleriyle ayrılır (Python: object.__hash__)
let sonKimlikNo = 0;
function anahtarKodu(v) {
  if (v === null) return "N";
  if (v === true) return "S:1";
  if (v === false) return "S:0";
  if (typeof v === "bigint") return "S:" + v.toString();
  if (v instanceof Ondalik) {
    if (ondalikTamMi(v)) return "S:" + ondalikKesik(v).toString();
    let k = v.k, us = v.us;
    while (k % 10n === 0n) { k /= 10n; us += 1; }
    return "D:" + (v.isaret ? "-" : "") + k.toString() + "e" + us;
  }
  if (typeof v === "string") return "M:" + v;
  if (v instanceof Kesir) {   // Python: hash(Fraction(1, 2)) == hash(Decimal("0.5")): eşit sayılar aynı anahtar
    if (v.q === 1n) return "S:" + v.p.toString();
    let q = v.q, n2 = 0, n5 = 0;
    while (q % 2n === 0n) { q /= 2n; n2++; }
    while (q % 5n === 0n) { q /= 5n; n5++; }
    if (q !== 1n) return "K:" + v.p.toString() + "/" + v.q.toString();
    const n = Math.max(n2, n5);
    let k = v.p * (onK(n) / v.q), us = -n;
    const negatif = k < 0n;
    if (negatif) k = -k;
    while (k % 10n === 0n) { k /= 10n; us += 1; }
    return "D:" + (negatif ? "-" : "") + k.toString() + "e" + us;
  }
  if (Array.isArray(v) || v instanceof Sozluk || v instanceof Kume || v instanceof OrnekNesnesi) throw new HashlenemezHata(v);
  if (v instanceof KullaniciIslevi || v instanceof YerlesikIslev || v instanceof KalipNesnesi || v instanceof BagliMetot) {
    if (!KIMLIK_NOLARI.has(v)) KIMLIK_NOLARI.set(v, ++sonKimlikNo);
    return "F:" + KIMLIK_NOLARI.get(v);
  }
  ret("Bu tür sözlük anahtarı olarak çevrimdışı motorda desteklenmiyor");
}

class KullaniciIslevi {
  constructor(ad, parametreler, govde, kapanis, varsayilanlar, koken) {
    this.ad = ad; this.parametreler = parametreler; this.govde = govde;
    this.kapanis = kapanis; this.varsayilanlar = varsayilanlar || new Map();
    this.koken = koken || null;  // tanımlandığı kaynak {dosya, kaynak}: hata konumu o kaynağa göre (defter gözleri)
  }
}
class YerlesikIslev {
  constructor(anahtar, uygula, bilgi, imza) {
    this.anahtar = anahtar; this.uygula = uygula; this.bilgi = bilgi || null; this.imza = imza || null;
    this.adlar = new Set();  // işleve bağlı yerleşik adlar (Python: _petek_adlari; yerlesikOrtamiKur doldurur)
  }
}
class KalipNesnesi {
  constructor(ad, alanDeyimleri, metotlar, kapanis, koken, eklenenAlanlar) {
    this.ad = ad; this.eklenenAlanlar = eklenenAlanlar; this.alanDeyimleri = alanDeyimleri; this.metotlar = metotlar; this.kapanis = kapanis;
    this.koken = koken || null;
    this.deyimAlanlari = alanDeyimleri.map(deyimdenAlanAdi);
    this.alanAdlari = Array.from(new Set(this.deyimAlanlari.filter(Boolean)));
  }
}
function deyimdenAlanAdi(d) {
  if (d.tur === "AtamaDugumu") { if (d.hedef.tur === "DegiskenDugumu") return d.hedef.ad; }
  else if (d.tur === "DegiskenTanimDugumu") return d.ad;
  else if (d.tur === "IfadeDeyimiDugumu") { if (d.ifade.tur === "DegiskenDugumu") return d.ifade.ad; }
  else if (d.tur === "DegiskenDugumu") return d.ad;
  return null;
}
class OrnekNesnesi { constructor(kalip) { this.kalip = kalip; this.nitelikler = new Map(); } }
class BagliMetot { constructor(ornek, islev) { this.ornek = ornek; this.islev = islev; } }
class AriGorevi { constructor(ad) { this.ad = ad; this.sonuc = null; this.hata = null; } }
class PetekKuyrugu { constructor(kapasite) { this.q = []; this.kapasite = kapasite; } }

function tamMi(v) { return typeof v === "bigint"; }
function sayiMi(v) { return typeof v === "bigint" || v instanceof Ondalik || typeof v === "boolean"; }
function cagrilabilirMi(v) {
  return v instanceof KullaniciIslevi || v instanceof YerlesikIslev || v instanceof KalipNesnesi || v instanceof BagliMetot;
}
function od(v) {              // Decimal(v)
  if (v instanceof Ondalik) return v;
  if (typeof v === "boolean") return new Ondalik(0, v ? 1n : 0n, 0);
  return ondalikTamdan(v);
}
function turAdi(v) {          // calisma.turkce_tur_adi
  if (v === null) return "boş";
  if (typeof v === "boolean") return "mantık";
  if (typeof v === "bigint" || v instanceof Ondalik) return "sayı";
  if (v instanceof Kesir) return "kesir";
  if (typeof v === "string") return "metin";
  if (Array.isArray(v)) return "dizi";
  if (v instanceof Kume) return "küme";
  if (v instanceof Sozluk) return v.modul ? "modül" : "sözlük";
  if (v instanceof OrnekNesnesi) return `hücre<${v.kalip.ad}>`;
  if (v instanceof KalipNesnesi) return "kalıp";
  if (v instanceof AriGorevi) return "arı_görevi";
  if (v instanceof PetekKuyrugu) return "petek_kuyruğu";
  if (cagrilabilirMi(v)) return "işlev";
  ret("Bilinmeyen değer türü");
}
// Python type(x) kimliği ('<' karşılaştırmalarındaki tür denetimi için)
function pyTur(v) {
  if (v === null) return "NoneType";
  if (typeof v === "boolean") return "bool";
  if (typeof v === "bigint") return "int";
  if (v instanceof Ondalik) return "Decimal";
  if (v instanceof Kesir) return "Fraction";
  if (typeof v === "string") return "str";
  if (Array.isArray(v)) return "list";
  if (v instanceof Sozluk) return v.modul ? "ModulNesnesi" : "dict";
  if (v instanceof Kume) return "Kume";
  if (v instanceof OrnekNesnesi) return "OrnekNesnesi";
  if (v instanceof KalipNesnesi) return "KalipNesnesi";
  if (v instanceof KullaniciIslevi) return "KullaniciIslevi";
  if (v instanceof BagliMetot) return "BagliMetot";
  if (v instanceof AriGorevi) return "AriGorevi";
  if (v instanceof PetekKuyrugu) return "PetekKuyrugu";
  if (v instanceof YerlesikIslev) return "function";
  ret("Bilinmeyen değer türü");
}

function dogruMu(v) {
  if (v === null || v === false) return false;
  if (v === true) return true;
  if (typeof v === "bigint") return v !== 0n;
  if (v instanceof Ondalik) return v.k !== 0n;
  if (v instanceof Kesir) return v.p !== 0n;
  if (typeof v === "string") return v.length > 0;
  if (Array.isArray(v)) return v.length > 0;
  if (v instanceof Sozluk) return v.boyut > 0;
  if (v instanceof Kume) return v.boyut > 0;
  return true;
}

function sayiKarsilastir(a, b) {
  if (a instanceof Kesir || b instanceof Kesir) return kesirKars(kesireCevir(a), kesireCevir(b));
  if (typeof a === "boolean") a = a ? 1n : 0n;
  if (typeof b === "boolean") b = b ? 1n : 0n;
  if (typeof a === "bigint" && typeof b === "bigint") return a < b ? -1 : (a > b ? 1 : 0);
  return ondalikKarsilastir(od(a), od(b));
}

// Birbirini gösteren yapılar (graf, üst bağlantılı ağaç, kendini içeren dizi; calisma.py'deki aynı bölüm): hızlı özyinelemeli
// yol çok derine inince COK_DERIN atıp bırakır; en dıştaki çağrı işi yapisalEsit'le, yazdırmada DonguluYazici'yla baştan yapar.
const COK_DERIN = { ad: "çok derin yapı" };
function yapiMi(v) { return Array.isArray(v) || v instanceof Sozluk || v instanceof OrnekNesnesi; }
function ilkKezMi(gorulen, a, b) {
  let s = gorulen.get(a);
  if (s === undefined) gorulen.set(a, s = new Set());
  if (s.has(b)) return false;
  s.add(b);
  return true;
}
function yapiCiftleri(a, b) {   // aynı biçimdeki iki yapının karşılıklı öğeleri; biçimleri farklıysa null
  if (Array.isArray(a)) return Array.isArray(b) && a.length === b.length ? a.map((x, i) => [x, b[i]]) : null;
  const ciftler = [];
  if (a instanceof OrnekNesnesi) {
    if (!(b instanceof OrnekNesnesi) || a.kalip !== b.kalip || a.nitelikler.size !== b.nitelikler.size) return null;
    for (const [k, v] of a.nitelikler) {
      if (!b.nitelikler.has(k)) return null;
      ciftler.push([v, b.nitelikler.get(k)]);
    }
    return ciftler;
  }
  if (!(b instanceof Sozluk) || a.boyut !== b.boyut) return null;
  for (const [kod, [, v]] of a.m) {
    const g = b.m.get(kod);
    if (g === undefined) return null;
    ciftler.push([v, g[1]]);
  }
  return ciftler;
}
function yapisalEsit(sol, sag) {   // calisma.yapisal_esit: her çift bir kez karşılaştırılır
  const bekleyen = [[sol, sag]], gorulen = new Map();
  while (bekleyen.length) {
    const [a, b] = bekleyen.pop();
    if (a === b || !ilkKezMi(gorulen, a, b)) continue;
    const ciftler = yapiCiftleri(a, b);
    if (ciftler === null) return false;
    for (const [x, y] of ciftler) {
      if (yapiMi(x)) bekleyen.push([x, y]);
      else if (!pyEsit(x, y)) return false;
    }
  }
  return true;
}

let esitDerinlik = 0;
function pyEsit(a, b) {
  if (a === b) return true;
  if (a instanceof Kesir || b instanceof Kesir) {   // Python sayı eşitliği kesindir: kesir(1, 2) == 0.5
    return kesirSayisiMi(a) && kesirSayisiMi(b) && kesirKars(kesireCevir(a), kesireCevir(b)) === 0;
  }
  const an = sayiMi(a), bn = sayiMi(b);
  if (an || bn) return (an && bn) ? sayiKarsilastir(a, b) === 0 : false;
  if (typeof a === "string" || typeof b === "string" || a === null || b === null) return false;
  if (a instanceof Kume) {   // Kume.__eq__: sıradan bağımsız
    if (!(b instanceof Kume) || a.boyut !== b.boyut) return false;
    for (const k of a.m.keys()) if (!b.m.has(k)) return false;
    return true;
  }
  if (yapiMi(a)) {
    if (esitDerinlik >= 200) throw COK_DERIN;
    esitDerinlik++;
    try {
      if (Array.isArray(a)) {
        if (!Array.isArray(b) || a.length !== b.length) return false;
        for (let i = 0; i < a.length; i++) if (!(a[i] === b[i] || pyEsit(a[i], b[i]))) return false;
        return true;
      }
      if (a instanceof OrnekNesnesi) {
        if (!(b instanceof OrnekNesnesi) || a.kalip !== b.kalip || a.nitelikler.size !== b.nitelikler.size) return false;
        for (const [k, v] of a.nitelikler) {
          if (!b.nitelikler.has(k)) return false;
          const vb = b.nitelikler.get(k);
          if (!(v === vb || pyEsit(v, vb))) return false;
        }
        return true;
      }
      if (!(b instanceof Sozluk) || a.boyut !== b.boyut) return false;
      for (const [kod, [, v]] of a.m) {
        const g = b.m.get(kod);
        if (g === undefined || !(v === g[1] || pyEsit(v, g[1]))) return false;
      }
      return true;
    } catch (e) {
      if (e !== COK_DERIN || esitDerinlik > 1) throw e;
    } finally { esitDerinlik--; }
    return yapisalEsit(a, b);
  }
  return false;
}

// calisma.turkce_sira_anahtari (yalnız ASCII ve Türkçe harfler; ötekiler reddedilir)
const TURKCE_ALFABE = "abcçdefgğhıijklmnoöpqrsştuüvwxyz";
const ALFABE_SIRASI = new Map(Array.from(TURKCE_ALFABE, (h, i) => [h, i]));
const SAPKALI = { "â": "a", "î": "i", "û": "u" };
function siraAnahtari(s) {
  const birincil = [];
  let ascii = true;
  for (const c of s) if (c.codePointAt(0) > 127) { ascii = false; break; }
  if (ascii) {
    for (const c of s) {
      const h = (c === "I") ? "ı" : c.toLowerCase();
      if (ALFABE_SIRASI.has(h)) birincil.push([1, ALFABE_SIRASI.get(h)]);
      else birincil.push([0, h.codePointAt(0)]);
    }
  } else {
    for (let h of turkceKucuk(s)) {
      if (!/^[\x00-\x7fçğıöşüâîû]$/u.test(h)) ret("Türkçe/ASCII dışı harfli metinlerin sıralaması çevrimdışı motorda desteklenmiyor");
      h = SAPKALI[h] || h;
      if (ALFABE_SIRASI.has(h)) birincil.push([1, ALFABE_SIRASI.get(h)]);
      else birincil.push([HARF_RE.test(h) ? 2 : 0, h.codePointAt(0)]);
    }
  }
  return [birincil, s];
}
function kodNoktasiKarsilastir(a, b) {
  const x = kp(a), y = kp(b);
  const n = Math.min(x.length, y.length);
  for (let i = 0; i < n; i++) {
    const p = x[i].codePointAt(0), q = y[i].codePointAt(0);
    if (p !== q) return p < q ? -1 : 1;
  }
  return x.length < y.length ? -1 : (x.length > y.length ? 1 : 0);
}
function metinKarsilastir(a, b) {
  const ka = siraAnahtari(a), kb = siraAnahtari(b);
  const x = ka[0], y = kb[0];
  const n = Math.min(x.length, y.length);
  for (let i = 0; i < n; i++) {
    if (x[i][0] !== y[i][0]) return x[i][0] < y[i][0] ? -1 : 1;
    if (x[i][1] !== y[i][1]) return x[i][1] < y[i][1] ? -1 : 1;
  }
  if (x.length !== y.length) return x.length < y.length ? -1 : 1;
  return kodNoktasiKarsilastir(a, b);
}
// İki dizinin baştan ilk farklı öğe çifti (iç içe dizilerde en içteki), fark yoksa uzunlukları: calisma._ilk_fark. gorulen
// verilince her çift bir kez incelenir (kendini içeren diziler); verilmeyince çok derinde null döner.
function ilkFark(sol, sag, gorulen) {
  const yol = [[sol, sag, 0]];
  if (gorulen !== null) ilkKezMi(gorulen, sol, sag);
  while (yol.length) {
    const ust = yol[yol.length - 1], [a, b] = ust, n = Math.min(a.length, b.length);
    let ic = null;
    while (ic === null && ust[2] < n) {
      const x = a[ust[2]], y = b[ust[2]++];
      if (x === y) continue;
      if (Array.isArray(x) && Array.isArray(y)) {
        if (gorulen === null || ilkKezMi(gorulen, x, y)) ic = [x, y, 0];
      } else if (!pyEsit(x, y)) return [x, y];
    }
    if (ic !== null) {
      if (gorulen === null && yol.length > 200) return null;
      yol.push(ic);
    } else if (a.length !== b.length) return [BigInt(a.length), BigInt(b.length)];
    else yol.pop();
  }
  return [0n, 0n];
}
function diziKarsilastir(a, b) {   // -1, 0, 1; sıralanamayan öğelerde null
  const [x, y] = ilkFark(a, b, null) || ilkFark(a, b, new Map());
  if (typeof x === "string" && typeof y === "string") return metinKarsilastir(x, y);
  return (sayiMi(x) || x instanceof Kesir) && (sayiMi(y) || y instanceof Kesir) ? sayiKarsilastir(x, y) : null;
}

function tamsayiyaDonustur(v) {   // calisma.tamsayiya_donustur
  if (typeof v === "boolean") return null;
  if (typeof v === "bigint") return v;
  if (v instanceof Ondalik) return ondalikTamMi(v) ? ondalikKesik(v) : null;
  if (v instanceof Kesir) return v.q === 1n ? v.p : null;
  return null;
}

// ===========================================================================
// 4. Sözcük çözümleyici (belirtec.py: SozcukCozumleyici)
// ===========================================================================

const KACIS_SUSLU = { "{": "", "}": "" };

function karakterSinifi(ch) {   // "rakam" | "harf" | "diger"
  const c = ch.codePointAt(0);
  if (c >= 48 && c <= 57) return "rakam";
  if ((c >= 65 && c <= 90) || (c >= 97 && c <= 122)) return "harf";
  if (c < 128) return "diger";
  if (HARF_RAKAM_RE.test(ch)) {
    if (((c >= 0xC0 && c <= 0x24F) || c === 0xAA || c === 0xB5 || c === 0xBA) && HARF_RE.test(ch)) return "harf";
    ret(`'${ch}' karakteri çevrimdışı motorda desteklenmiyor`);
  }
  return "diger";
}
function rakamMi(ch) { return ch !== null && karakterSinifi(ch) === "rakam"; }
function harfMi(ch) { return ch !== null && karakterSinifi(ch) === "harf"; }
function harfRakamMi(ch) { return ch !== null && karakterSinifi(ch) !== "diger"; }

function B(tur, deger, satir, sutun) { return { tur, deger, satir, sutun }; }

class SozcukCozumleyici {
  constructor(kaynak, dosya) {
    this.kaynak = dedent(kaynak).normalize("NFC");
    this.dosya = dosya || "<kod>";
    this.k = kp(this.kaynak);
    this.n = this.k.length;
    this.i = 0;
    this.satir = 1;
    this.sutun = 1;
    this.belirtecler = [];
    this.yorumGirintisi = new Map();   // satır -> o satırın başındaki '/* ... */' yorumunun sütunu
  }
  mevcut() { return this.i < this.n ? this.k[this.i] : null; }
  sonraki(kac = 1) { const h = this.i + kac; return h < this.n ? this.k[h] : null; }
  ilerle() {
    const ch = this.mevcut();
    this.i += 1;
    if (ch === "\n") { this.satir += 1; this.sutun = 1; }
    else if (ch === "\t") this.sutun += 4 - ((this.sutun - 1) % 4);
    else this.sutun += 1;
    return ch;
  }
  hata(mesaj, satir, sutun, ipucu) {
    return new PHata("SozcukHatasi", mesaj, { satir, sutun, dosya: this.dosya, kaynak: this.kaynak, ipucu });
  }
  belirtecleriAl() {
    const ekle = (tur, deger, s, c) => this.belirtecler.push(B(tur, deger, s, c));
    while (this.mevcut() !== null) {
      const ch = this.mevcut();
      if (ch === " " || ch === "\t" || ch === "\r") { this.ilerle(); continue; }
      if (ch === "#") {
        while (this.mevcut() !== null && this.mevcut() !== "\n") this.ilerle();
        continue;
      }
      if (ch === "/" && this.sonraki() === "*") {
        const s = this.satir, c = this.sutun;
        this.ilerle(); this.ilerle();
        let kapandi = false;
        while (this.mevcut() !== null) {
          if (this.mevcut() === "*" && this.sonraki() === "/") { this.ilerle(); this.ilerle(); kapandi = true; break; }
          this.ilerle();
        }
        if (!kapandi) throw this.hata("Kapatılmamış çok satırlı yorum ('/*').", s, c, "Çok satırlı yorumu bitirmek için '*/' eklemeyi unutma.");
        if (!this.belirtecler.length || this.belirtecler[this.belirtecler.length - 1].satir !== s) {   // '    /* not */ yaz(1)': girinti yorumunkidir
          this.yorumGirintisi.set(this.satir, this.yorumGirintisi.get(s) || c);
        }
        continue;
      }
      if (ch === "\n") {
        const s = this.satir, c = this.sutun;
        this.ilerle();
        if (!this.belirtecler.length || this.belirtecler[this.belirtecler.length - 1].tur !== "YENI_SATIR" || this.belirtecler[this.belirtecler.length - 1].deger !== "\n") ekle("YENI_SATIR", "\n", s, c);
        continue;
      }
      const sinif = karakterSinifi(ch);
      if (sinif === "rakam") { this.sayiOku(); continue; }
      if (sinif === "harf" || ch === "_") { this.tanimlayiciOku(); continue; }
      if (ch === '"' || ch === "'") { this.metinOku(); continue; }
      const s = this.satir, c = this.sutun;
      if (ch === "." && this.sonraki() === ".") { this.ilerle(); this.ilerle(); ekle("NOKTA_NOKTA", "..", s, c); continue; }
      if (ch === ".") { this.ilerle(); ekle("NOKTA", ".", s, c); continue; }
      if (ch === "=") {
        this.ilerle();
        if (this.mevcut() === "=") { this.ilerle(); ekle("ESIT", "==", s, c); }
        else if (this.mevcut() === ">") { this.ilerle(); ekle("KISA_ISLEV", "=>", s, c); }
        else ekle("ATAMA", "=", s, c);
        continue;
      }
      if (ch === "!") {
        this.ilerle();
        if (this.mevcut() === "=") { this.ilerle(); ekle("ESIT_DEGIL", "!=", s, c); }
        else ekle("DEGIL", "!", s, c);
        continue;
      }
      if (ch === "<") {
        this.ilerle();
        if (this.mevcut() === "=") { this.ilerle(); ekle("KUCUK_ESIT", "<=", s, c); } else ekle("KUCUK", "<", s, c);
        continue;
      }
      if (ch === ">") {
        this.ilerle();
        if (this.mevcut() === "=") { this.ilerle(); ekle("BUYUK_ESIT", ">=", s, c); } else ekle("BUYUK", ">", s, c);
        continue;
      }
      if (ch === "+") {
        this.ilerle();
        if (this.mevcut() === "=") { this.ilerle(); ekle("ARTI_ATAMA", "+=", s, c); } else ekle("ARTI", "+", s, c);
        continue;
      }
      if (ch === "-") {
        this.ilerle();
        if (this.mevcut() === "=") { this.ilerle(); ekle("EKSI_ATAMA", "-=", s, c); }
        else if (this.mevcut() === ">") { this.ilerle(); ekle("OK", "->", s, c); }
        else ekle("EKSI", "-", s, c);
        continue;
      }
      if (ch === "|") {
        this.ilerle();
        if (this.mevcut() === ">") { this.ilerle(); ekle("BORU", "|>", s, c); } else ekle("BORU", "|", s, c);
        continue;
      }
      if (ch === "*") {
        this.ilerle();
        if (this.mevcut() === "*") {
          this.ilerle();
          if (this.mevcut() === "=") { this.ilerle(); ekle("US_ATAMA", "**=", s, c); } else ekle("US", "**", s, c);
        } else if (this.mevcut() === "=") { this.ilerle(); ekle("CARPI_ATAMA", "*=", s, c); } else ekle("CARPI", "*", s, c);
        continue;
      }
      if (ch === "/") {
        this.ilerle();
        if (this.mevcut() === "/") {
          this.ilerle();
          if (this.mevcut() === "=") { this.ilerle(); ekle("TAM_BOLU_ATAMA", "//=", s, c); } else ekle("TAM_BOLU", "//", s, c);
        } else if (this.mevcut() === "=") { this.ilerle(); ekle("BOLU_ATAMA", "/=", s, c); }
        else ekle("BOLU", "/", s, c);
        continue;
      }
      if (ch === "%") {
        this.ilerle();
        if (this.mevcut() === "=") { this.ilerle(); ekle("MOD_ATAMA", "%=", s, c); } else ekle("MOD", "%", s, c);
        continue;
      }
      if (ch === "^") {
        this.ilerle();
        throw this.hata("'^' işleci kullanılmıyor; üs almak için Python'daki gibi '**' yaz.", s, c,
          "Örnek: 2 ** 3 sonucu 8'dir. Bit düzeyinde özel veya için bit_özel_veya(a, b) kullan.");
      }
      const NOKTALAMA = { "(": "SOL_PARANTEZ", ")": "SAG_PARANTEZ", "[": "SOL_KOSELI", "]": "SAG_KOSELI",
        "{": "SOL_SUSLU", "}": "SAG_SUSLU", ",": "VIRGUL", ":": "IKI_NOKTA", ";": "YENI_SATIR" };
      if (NOKTALAMA[ch]) { this.ilerle(); ekle(NOKTALAMA[ch], ch, s, c); continue; }
      this.ilerle();
      if (VERI.gorunmez_karakterler.includes(ch)) {
        throw this.hata(`Görünmeyen bir karakter var: U+${ch.codePointAt(0).toString(16).toUpperCase().padStart(4, "0")}`, s, c,
          "Başka bir yerden yapıştırılan kodda olur: bu karakteri sil, gerekiyorsa yerine klavyeden boşluk yaz.");
      }
      throw this.hata(`Tanınmayan karakter: '${ch}'`, s, c, sahip(VERI.karakter_ipuclari, ch) ? VERI.karakter_ipuclari[ch]
        : "Bu karakter Petek dilinde geçerli bir sembol değildir; bir metnin parçasıysa tırnak içine al.");
    }
    ekle("DOSYA_SONU", null, this.satir, this.sutun);
    return this.girintileriIsle(this.belirtecler);
  }
  girintileriIsle(ham) {
    const sonuc = [];
    const yigin = [0];
    let parantez = 0;
    let satirBasi = true;
    let i = 0;
    while (i < ham.length) {
      const b = ham[i];
      if (b.tur === "YENI_SATIR") {
        if (parantez === 0) {
          sonuc.push(b);
          if (b.deger !== ";") satirBasi = true;
        }
        i++; continue;
      }
      if (b.tur === "DOSYA_SONU") {
        while (yigin.length > 1) { yigin.pop(); sonuc.push(B("CIKINTI", null, b.satir, b.sutun)); }
        sonuc.push(b);
        break;
      }
      if (satirBasi && parantez === 0) {
        const mevcut = (this.yorumGirintisi.get(b.satir) || b.sutun) - 1;
        const onceki = yigin[yigin.length - 1];
        if (mevcut > onceki) { yigin.push(mevcut); sonuc.push(B("GIRINTI", null, b.satir, b.sutun)); }
        else if (mevcut < onceki) {
          while (yigin.length > 1 && yigin[yigin.length - 1] > mevcut) { yigin.pop(); sonuc.push(B("CIKINTI", null, b.satir, b.sutun)); }
          if (yigin[yigin.length - 1] !== mevcut) {
            throw this.hata(`Hatalı girinti seviyesi (${mevcut} boşluk). Önceki girinti seviyeleriyle eşleşmiyor.`, b.satir, b.sutun,
              "Petek dilinde girintiler blok yapısını belirler. Her blok için tutarlı sayıda boşluk (örneğin 4 boşluk) kullan.");
          }
        }
        satirBasi = false;
      }
      // Parantez derinliği (girinti yukarıda, satırın ilk belirteci açan parantez olsa da hesaplanır)
      if (b.tur === "SOL_PARANTEZ" || b.tur === "SOL_KOSELI" || b.tur === "SOL_SUSLU") parantez += 1;
      else if (b.tur === "SAG_PARANTEZ" || b.tur === "SAG_KOSELI" || b.tur === "SAG_SUSLU") parantez = Math.max(0, parantez - 1);
      sonuc.push(b);
      i++;
    }
    return sonuc;
  }
  sayiOku() {
    const s = this.satir, c = this.sutun;
    let metin = "";
    let ondalikli = false;
    while (this.mevcut() !== null) {
      const ch = this.mevcut();
      if (rakamMi(ch)) metin += this.ilerle();
      else if (ch === "_" && metin !== "" && rakamMi(metin[metin.length - 1])) {   // rakam ayracı (belirtec._sayi_oku)
        if (this.sonraki() === null || !rakamMi(this.sonraki())) {
          throw this.hata("Sayıda '_' yalnızca iki rakam arasında kullanılabilir.", this.satir, this.sutun,
            "Basamakları gruplamak için: 1_000_000 ya da 3.141_592");
        }
        this.ilerle();
      }
      else if (ch === "." && !ondalikli && this.sonraki() !== null && rakamMi(this.sonraki())) { ondalikli = true; metin += this.ilerle(); }
      else break;
    }
    const chS = this.mevcut();
    if (!ondalikli && metin === "0" && chS !== null && "xXbBoO".includes(chS)) {
      const snr = this.sonraki();
      if (snr !== null && (harfRakamMi(snr) || snr === "_")) {
        const tabanHarf = this.ilerle();
        let ek = "";
        while (this.mevcut() !== null && (harfRakamMi(this.mevcut()) || this.mevcut() === "_")) ek += this.ilerle();
        const th = tabanHarf.toLowerCase();
        const tabanAdi = th === "x" ? "onaltılık" : (th === "b" ? "ikili" : "sekizli");
        const des = th === "x" ? /^[0-9a-fA-F]+$/ : (th === "b" ? /^[01]+$/ : /^[0-7]+$/);
        const ham = `0${tabanHarf}${ek}`;
        const temiz = ek.replace(/_/g, "");
        const ipucu = (temiz && des.test(temiz))
          ? `Onluk tabanda yaz: ${BigInt("0" + th + temiz).toString()}`
          : "Petek'te sayılar onluk tabanda yazılır (ör. 255).";
        throw this.hata(`Petek'te ${tabanAdi} sayı sabiti ('${ham}') desteklenmiyor.`, s, c, ipucu);
      }
    }
    if (chS === "e" || chS === "E") {
      let p = this.i + 1;
      if (p < this.n && (this.k[p] === "+" || this.k[p] === "-")) p += 1;
      if (p < this.n && rakamMi(this.k[p])) {
        ondalikli = true;
        metin += this.ilerle();
        if (this.mevcut() === "+" || this.mevcut() === "-") metin += this.ilerle();
        let usRakam = "";
        while (this.mevcut() !== null) {
          const uch = this.mevcut();
          if (rakamMi(uch)) usRakam += this.ilerle();
          else if (uch === "_" && usRakam !== "" && rakamMi(usRakam[usRakam.length - 1])) {
            if (this.sonraki() === null || !rakamMi(this.sonraki())) {
              throw this.hata("Sayıda '_' yalnızca iki rakam arasında kullanılabilir.", this.satir, this.sutun,
                "Basamakları gruplamak için: 1_000_000 ya da 3.141_592");
            }
            this.ilerle();
          } else break;
        }
        metin += usRakam;
      }
    }
    if (!ondalikli && this.mevcut() === "'") {
      const ekBas = this.i + 1;
      let ekBit = ekBas;
      while (ekBit < this.n && (harfRakamMi(this.k[ekBit]) || this.k[ekBit] === "_")) ekBit++;
      const ekAdayi = this.k.slice(ekBas, ekBit).join("");
      if (["şer", "er", "şar", "ar", "ser", "sar"].includes(turkceKucuk(ekAdayi))) {
        for (let j = 0; j < 1 + kpUzunluk(ekAdayi); j++) this.ilerle();
        this.belirtecler.push(B("TANIMLAYICI", `${metin}'${ekAdayi}`, s, c));
        return;
      }
    }
    this.belirtecler.push(B("SAYI", ondalikli ? ondalikMetinden(metin) : BigInt(metin), s, c));
  }
  tanimlayiciOku() {
    const s = this.satir, c = this.sutun;
    let metin = "";
    while (this.mevcut() !== null) {
      const ch = this.mevcut();
      if (harfRakamMi(ch) || ch === "_") metin += this.ilerle(); else break;
    }
    const kucuk = turkceKucuk(metin);
    const tur = VERI.anahtar_kelimeler[kucuk];
    this.belirtecler.push(B(tur || "TANIMLAYICI", metin, s, c));
  }
  metinOku() {
    const s = this.satir, c = this.sutun;
    const tirnak = this.ilerle();
    const ucluMu = this.mevcut() === tirnak && this.sonraki() === tirnak;
    if (ucluMu) { this.ilerle(); this.ilerle(); }
    const uclu = tirnak.repeat(3);
    let metin = "";
    let kacis = false;
    const KACIS = { n: "\n", t: "\t", r: "\r", "\\": "\\", '"': '"', "'": "'" };
    for (;;) {
      const ch = this.mevcut();
      if (ch === null) {
        if (ucluMu) {
          throw this.hata(`Kapatılmamış çok satırlı metin ifadesi (${uclu} bekleniyordu).`, s, c,
            `Çok satırlı metni açtığın ${uclu} işareti ile kapatmayı unuttun mu?`);
        }
        throw this.hata(`Kapatılmamış metin ifadesi (${tirnak} bekleniyordu).`, s, c,
          `Metin satırını açtığın ${tirnak} işareti ile kapatmayı unuttun mu?`);
      }
      if (kacis) {
        if (ucluMu && ch === "\n") this.ilerle();
        else if (ucluMu && ch === "\r") { this.ilerle(); if (this.mevcut() === "\n") this.ilerle(); }
        else if (ch in KACIS_SUSLU) { metin += KACIS_SUSLU[ch]; this.ilerle(); }
        else { metin += (Object.prototype.hasOwnProperty.call(KACIS, ch) ? KACIS[ch] : ch); this.ilerle(); }
        kacis = false;
      } else if (ch === "\\") { kacis = true; this.ilerle(); }
      else if (ucluMu && ch === tirnak && this.sonraki(1) === tirnak && this.sonraki(2) === tirnak) {
        this.ilerle(); this.ilerle(); this.ilerle(); break;
      } else if (!ucluMu && ch === tirnak) { this.ilerle(); break; }
      else if (ucluMu && ch === "\r") { this.ilerle(); if (this.mevcut() === "\n") this.ilerle(); metin += "\n"; }
      else metin += this.ilerle();
    }
    const bel = B("METIN", metin, s, c);
    bel.bitisSutun = this.sutun - 1;   // kapanış tırnağının sütunu (belirtec.py: bitis_sutun)
    if (ucluMu) bel.ucluTirnak = true;
    this.belirtecler.push(bel);
  }
}

// ===========================================================================
// 5. Sözdizim çözümleyici (ayristirici.py: SozdizimCozumleyici)
// ===========================================================================

function strDeger(v) {         // Python str(deger) (belirteç değerleri için)
  if (v === null || v === undefined) return "None";
  if (typeof v === "bigint") return v.toString();
  if (v instanceof Ondalik) return ondalikStr(v);
  return String(v);
}

const D = {
  Sayi: (deger, satir, sutun) => ({ tur: "SayiDugumu", deger, satir, sutun }),
  Metin: (deger, satir, sutun) => ({ tur: "MetinDugumu", deger, satir, sutun }),
  Mantik: (deger, satir, sutun) => ({ tur: "MantikDugumu", deger, satir, sutun }),
  Bos: (satir, sutun) => ({ tur: "BosDugumu", satir, sutun }),
  Liste: (elemanlar, satir, sutun) => ({ tur: "ListeDugumu", elemanlar, satir, sutun }),
  ListeUretici: (ifade, [degisken_adi, degisken_adi2], koleksiyon, kosul, satir, sutun, kume = false) =>
    ({ tur: "ListeUreticiDugumu", ifade, degisken_adi, koleksiyon, kosul, satir, sutun, kume, degisken_adi2 }),
  SozlukUretici: (anahtar, deger, [degisken_adi, degisken_adi2], koleksiyon, kosul, satir, sutun) =>
    ({ tur: "SozlukUreticiDugumu", anahtar, deger, degisken_adi, koleksiyon, kosul, satir, sutun, degisken_adi2 }),
  Yoksa: (sol, sag, satir, sutun, eski_yoksa, ornek_kod) =>
    ({ tur: "YoksaDugumu", sol, sag, eski_yoksa: !!eski_yoksa, ornek_kod: ornek_kod || "", satir, sutun }),
  Olmazsa: (sol, kip, sag, hata_adi, satir, sutun) =>
    ({ tur: "OlmazsaDugumu", sol, kip, sag: sag !== undefined ? sag : null, hata_adi: hata_adi !== undefined ? hata_adi : null, satir, sutun }),
  KosulIfadesi: (dallar, varsayilan, satir, sutun) => ({ tur: "KosulIfadesiDugumu", dallar, varsayilan, satir, sutun }),
  Sozluk: (ciftler, satir, sutun) => ({ tur: "SozlukDugumu", ciftler, satir, sutun }),
  Kume: (elemanlar, satir, sutun) => ({ tur: "KumeDugumu", elemanlar, satir, sutun }),
  Degisken: (ad, satir, sutun) => ({ tur: "DegiskenDugumu", ad, satir, sutun }),
  IkiTerimli: (sol, islec, sag, satir, sutun) => ({ tur: "IkiTerimliIslemDugumu", sol, islec, sag, satir, sutun }),
  TekTerimli: (islec, ifade, satir, sutun) => ({ tur: "TekTerimliIslemDugumu", islec, ifade, satir, sutun }),
  Cagri: (hedef, argumanlar, satir, sutun) =>
    ({ tur: "IslevCagrisiDugumu", hedef, argumanlar, tur_argumanlari: [], satir, sutun }),
  EngelliCagri: (cagri, kosul, ek, satir, sutun) =>
    ({ tur: "EngelliCagriDugumu", cagri, kosul, ek, satir, sutun }),
  AkisCagri: (cagri, ek, satir, sutun) =>
    ({ tur: "AkisCagriDugumu", cagri, ek, satir, sutun }),
  ZincirCagri: (cagri, isleyici, ek, satir, sutun) =>
    ({ tur: "ZincirCagriDugumu", cagri, isleyici, ek, satir, sutun }),
  AdliArguman: (ad, deger, satir, sutun) => ({ tur: "AdliArgumanDugumu", ad, deger, satir, sutun }),
  Indeks: (hedef, indeks, satir, sutun) => ({ tur: "IndeksErisimDugumu", hedef, indeks, uzaklik_mi: false, satir, sutun }),
  Dilim: (hedef, baslangic, bitis, adim, satir, sutun) => ({ tur: "DilimDugumu", hedef, baslangic, bitis, adim, satir, sutun }),
  Atama: (hedef, deger, islec, satir, sutun) => ({ tur: "AtamaDugumu", hedef, deger, islec, satir, sutun }),
  DegiskenTanim: (ad, deger, sabit, satir, sutun) =>
    ({ tur: "DegiskenTanimDugumu", ad, deger, sabit, tur_: null, acik: false, satir, sutun }),
  Eger: (kosul, govde, degilse_egerler, degilse_govde, satir, sutun) =>
    ({ tur: "EgerDugumu", kosul, govde, degilse_egerler: degilse_egerler || [], degilse_govde: degilse_govde || [], satir, sutun }),
  Iken: (kosul, govde, satir, sutun) => ({ tur: "IkenDugumu", kosul, govde, satir, sutun }),
  KezTekrarla: (adet, govde, satir, sutun) => ({ tur: "KezTekrarlaDugumu", adet, govde, satir, sutun }),
  OlanaKadar: (kosul, govde, satir, sutun) => ({ tur: "OlanaKadarDugumu", kosul, govde, satir, sutun }),
  SurekliTekrarla: (govde, satir, sutun) => ({ tur: "SurekliTekrarlaDugumu", govde, satir, sutun }),
  Icin: (degisken_adi, baslangic, bitis, adim, govde, satir, sutun) =>
    ({ tur: "IcinDugumu", degisken_adi, baslangic, bitis, adim, govde, satir, sutun }),
  BicimliMetin: (parcalar, satir, sutun) => ({ tur: "BicimliMetinDugumu", parcalar, satir, sutun }),
  Icinde: (eleman, koleksiyon, degil, satir, sutun) => ({ tur: "IcindeDugumu", eleman, koleksiyon, degil: !!degil, satir, sutun }),
  Secim: (hedef, durumlar, varsayilan, satir, sutun) => ({ tur: "SecimDugumu", hedef, durumlar, varsayilan: varsayilan || [], satir, sutun }),
  SecimIfadesi: (hedef, durumlar, varsayilan, satir, sutun) => ({ tur: "SecimIfadesiDugumu", hedef, durumlar, varsayilan, satir, sutun }),
  AralikDeseni: (baslangic, bitis, satir, sutun) => ({ tur: "AralikDeseniDugumu", baslangic, bitis, satir, sutun }),
  CokluDesen: (desenler, satir, sutun) => ({ tur: "CokluDesenDugumu", desenler, satir, sutun }),
  CokluAtama: (hedefler, degerler, degisken_tanimi, sabit, satir, sutun) =>
    ({ tur: "CokluAtamaDugumu", hedefler, degerler, degisken_tanimi: !!degisken_tanimi, sabit: !!sabit, satir, sutun }),
  Kullan: (hedef, takma_ad, satir, sutun) => ({ tur: "KullanDugumu", hedef, takma_ad, satir, sutun }),
  Dene: (dene_govde, hata_degiskeni, yakala_govde, satir, sutun, hata_satir = null, hata_sutun = null) =>
    ({ tur: "DeneDugumu", dene_govde, hata_degiskeni, yakala_govde, satir, sutun, hata_satir, hata_sutun }),
  Suresince: (kaynak, ad, govde, satir, sutun) => ({ tur: "SuresinceDugumu", kaynak, ad, govde, satir, sutun }),
  Nitelik: (hedef, nitelik, satir, sutun) => ({ tur: "NitelikErisimDugumu", hedef, nitelik, satir, sutun }),
  KalipTanim: (ad, alanlar, metotlar, satir, sutun, eklenen_alanlar) =>
    ({ tur: "KalipTanimDugumu", ad, alanlar, metotlar, eklenen_alanlar, sikisik: false, acik: false, tur_parametreleri: [], satir, sutun }),
  AriGorev: (cagri, satir, sutun) => ({ tur: "AriGorevDugumu", cagri, satir, sutun }),
  Her: (degisken_adi, dizi_ifadesi, govde, degisken_adi2, satir, sutun) =>
    ({ tur: "HerDugumu", degisken_adi, degisken_adi2: degisken_adi2 === undefined ? null : degisken_adi2, dizi_ifadesi, govde, satir, sutun }),
  IslevTanim: (ad, parametreler, govde, varsayilanlar, satir, sutun) =>
    ({ tur: "IslevTanimDugumu", ad, parametreler, govde, varsayilanlar: varsayilanlar || {}, donus_turu: null,
       parametre_turleri: {}, parametre_degisir: {}, acik: false, tur_parametreleri: [], satir, sutun }),
  KisaIslev: (parametreler, govde, varsayilanlar, satir, sutun) =>
    ({ tur: "KisaIslevDugumu", parametreler, govde, varsayilanlar: varsayilanlar || {}, satir, sutun }),
  Dondur: (deger, satir, sutun) => ({ tur: "DondurDugumu", deger, satir, sutun }),
  Sozlesme: (kosul, mesaj, satir, sutun) => ({ tur: "SozlesmeDugumu", kosul, mesaj, satir, sutun }),
  Kir: (satir, sutun) => ({ tur: "KirDugumu", satir, sutun }),
  Devam: (satir, sutun) => ({ tur: "DevamDugumu", satir, sutun }),
  IfadeDeyimi: (ifade, satir, sutun) => ({ tur: "IfadeDeyimiDugumu", ifade, satir, sutun }),
  Program: (deyimler) => ({ tur: "ProgramDugumu", deyimler, satir: 0, sutun: 0 }),
};

const tekAralikliListeMi = (d) => {     // ayristirici.tek_aralikli_liste_mi: '[1 .. 5]'
  if (d.tur !== "ListeDugumu" || d.elemanlar.length !== 1) return false;
  const o = d.elemanlar[0];
  return o.tur === "IslevCagrisiDugumu" && o.hedef.tur === "DegiskenDugumu" && o.hedef.ad === "aralık" &&
    o.satir === o.hedef.satir && o.sutun === o.hedef.sutun;
};
const ACICILAR = ["SOL_PARANTEZ", "SOL_KOSELI", "SOL_SUSLU"];
const KAPATICILAR = ["SAG_PARANTEZ", "SAG_KOSELI", "SAG_SUSLU"];
const UYELIK_SONU = ["ISE", "DEGIL", "DEGILSE", "IKEN", "VE", "VEYA", ...KAPATICILAR, "VIRGUL", "IKI_NOKTA", "YENI_SATIR", "CIKINTI", "DOSYA_SONU"];
const KURUCU_ADLARI = ["kur", "başlat", "baslat"];   // ayristirici.KURUCU_ADLARI: sırayla aranır, kalıpta yalnız biri olur
const ATAMA_ISLECLERI = ["ATAMA", "ARTI_ATAMA", "EKSI_ATAMA", "CARPI_ATAMA", "BOLU_ATAMA", "TAM_BOLU_ATAMA", "MOD_ATAMA", "US_ATAMA"];
const BUYUK_ESIT_IPUCU = "'Büyük ya da eşit' `>=` ile yazılır; `=>` kısa işlev içindir: x => x * 2";
const SATIR_BITIRENLER = ["YENI_SATIR", "CIKINTI", "DOSYA_SONU"];
const ACAN_AYRAC = { SAG_PARANTEZ: "(", SAG_KOSELI: "[", SAG_SUSLU: "{" };
const AKIS_EKLER = ["ıp", "ip", "up", "üp", "yıp", "yip", "yup", "yüp"];
const ZINCIR_EKLER = ["ınca", "ince", "unca", "ünce", "yınca", "yince", "yunca", "yünce", "inca", "yinca", "yunca"];
const TUM_CAGRI_SONU_EKLER = ["ma", "me", ...AKIS_EKLER, ...ZINCIR_EKLER];
const KOSULDA_ESIT_IPUCU = "Karşılaştırmak için `==` yaz; tek `=` bir değişkene değer vermek içindir.";
const SOZLESME_IPUCU = "`olmalı` sözcüğünden önce koşul, sonra istersen hata iletisi yazılır: x == 5 olmalı \"x beş değil\"";
const RAKAM_ULESTIRME_RE = /^([0-9]+)'(?:şer|er|şar|ar|ser|sar)$/u;

// --- Eski '..' dilimi ve çok boyutlu erişim ipuçları (ayristirici.py ile birebir) ---
const ESKI_DILIM_ILETISI = "Dilim artık Python'daki gibi ':' ile yazılır; bitiş hariçtir.";
const ESKI_DILIM_GENEL_IPUCU = "Eski '[a .. b]' yerine '[a:b + 1]' yaz (bitiş hariç); adım için '[a:b:k]', ters çevirmek için '[::-1]'.";
const DURUM_IPUCU = 'Durum `ise` ya da `:` ile yazılır: 1 ise yaz("bir")';
const COK_BOYUT_IPUCU = "Çok boyutlu (iç içe) listede her boyut ayrı köşeli parantezle yazılır: m[1][2] (önce satır, sonra sütun).";
function tamSayiMetniMi(m) { return /^-?\d+$/.test(m); }
function tekTerimMi(m) {
  let derinlik = 0, tirnak = null;
  for (const ch of m) {
    if (tirnak) { if (ch === tirnak) tirnak = null; }
    else if (ch === '"' || ch === "'") tirnak = ch;
    else if ("([{".includes(ch)) derinlik += 1;
    else if (")]}".includes(ch)) derinlik -= 1;
    else if (/\s/.test(ch) && derinlik === 0) return false;
  }
  return true;
}
function birKaydir(m, fark) {
  const r = /^([\s\S]*\S)\s*([-+])\s*(\d+)$/.exec(m);
  if (r && tekTerimMi(r[1])) {
    const n = Number(r[3]) * (r[2] === "+" ? 1 : -1) + fark;
    if (n === 0) return r[1];
    return `${r[1]} ${n > 0 ? "+" : "-"} ${Math.abs(n)}`;
  }
  return `${m} ${fark > 0 ? "+" : "-"} 1`;
}
function eskiDilimOnerisi(bas, bit, adim) {
  let yon = 1;
  if (adim !== null) {
    if (!tamSayiMetniMi(adim)) return null;
    yon = BigInt(adim) < 0n ? -1 : 1;
  }
  let yeniBit;
  if (bit === "") yeniBit = "";
  else if (tamSayiMetniMi(bit)) {
    const n = BigInt(bit);
    if (yon > 0) yeniBit = n === -1n ? "" : String(n + 1n);
    else yeniBit = n === 0n ? "" : String(n - 1n);
  } else yeniBit = birKaydir(bit, yon > 0 ? 1 : -1);
  let yeni = `[${bas}:${yeniBit}`;
  if (adim !== null) yeni += `:${adim}`;
  return yeni + "]";
}
const IP_EKI_UNLULERI = { a: "ı", "ı": "ı", o: "u", u: "u", e: "i", i: "i", "ö": "ü", "ü": "ü",
  A: "ı", I: "ı", O: "u", U: "u", E: "i", "İ": "i", "Ö": "ü", "Ü": "ü" };
// Çağrı sonu '-ıp' ekinin adın son ünlüsüne uyan biçimi (ayristirici.ip_eki_onerisi ile birebir): ekle -> yip, kur -> up
function ipEkiOnerisi(ad) {
  const h = kp(ad);
  const unluMu = (c) => Object.prototype.hasOwnProperty.call(IP_EKI_UNLULERI, c);
  for (let i = h.length - 1; i >= 0; i--) {
    if (unluMu(h[i])) return (unluMu(h[h.length - 1]) ? "y" : "") + IP_EKI_UNLULERI[h[i]] + "p";
  }
  return null;
}

function susluBitisi(h, i) {   // ayristirici._suslu_bitisi (h: kod noktaları dizisi)
  let derinlik = 1, tirnak = null, kacis = false;
  for (let j = i + 1; j < h.length; j++) {
    const c = h[j];
    if (tirnak) {
      if (kacis) kacis = false;
      else if (c === "\\") kacis = true;
      else if (c === tirnak) tirnak = null;
    } else if (c === '"' || c === "'") tirnak = c;
    else if (c === "{") derinlik += 1;
    else if (c === "}") { derinlik -= 1; if (derinlik === 0) return j; }
  }
  return null;
}
function essizAyraclar(metin) {   // ayristirici._essiz_ayraclar
  const h = kp(metin);
  let acik = null, kapali = null, i = 0;
  while (i < h.length) {
    const c = h[i];
    if ((c === "{" || c === "}") && h[i + 1] === c) { i += 2; continue; }
    if (c === "{") {
      const bitis = susluBitisi(h, i);
      if (bitis !== null) { i = bitis + 1; continue; }
      acik = h.slice(i + 1).join("");
    } else if (c === "}" && kapali === null) kapali = h.slice(0, i).join("");
    i += 1;
  }
  return [acik, kapali];
}
const IC_TIRNAK_ILETISI = "Metnin içindeki {...} bölümünde metnin kendi tırnağı kullanılamaz.";
const IC_TIRNAK_IPUCU = "Aynı tırnak metni orada bitirir. İçeride öteki tırnağı kullan: \"{kişi['ad']}\"";
function icTirnaklaBolunmusMu(bel, i) {   // ayristirici.ic_tirnakla_bolunmus_mu
  const b = bel[i];
  if (b.tur !== "METIN" || !b.deger.includes("{") || b.ucluTirnak) return false;
  const acik = essizAyraclar(b.deger)[0];
  if (acik === null || !/^\s*[\p{L}\p{N}_(\[-]/u.test(acik)) return false;
  for (let j = i + 1; j < bel.length; j++) {
    const s = bel[j];
    if (s.satir !== b.satir || s.tur === "YENI_SATIR") return false;
    if (s.tur === "METIN" && s.deger.includes("}") && !s.ucluTirnak && essizAyraclar(s.deger)[1] !== null) return true;
  }
  return false;
}
function degilseyiAyir(belirtecler) {   // ayristirici.degilseyi_ayir: 'x == 5 değilse' = 'x == 5 değil ise'
  const ayrilacak = [];
  belirtecler.forEach((b, i) => {
    if (b.tur !== "DEGILSE" || i === 0 || b.satir !== belirtecler[i - 1].satir || turkceKucuk(strDeger(b.deger)) === "yoksa") return;
    let derinlik = 0, j = i - 1;
    for (; j >= 0; j--) {
      const tur = belirtecler[j].tur;
      if (KAPATICILAR.includes(tur)) derinlik += 1;
      else if (ACICILAR.includes(tur)) derinlik -= 1;
      if (derinlik < 0 || (derinlik === 0 && ["ISE", "IKI_NOKTA", "DEGILSE", "EGER", "YENI_SATIR", "GIRINTI", "CIKINTI"].includes(tur))) break;
    }
    if (j < i - 1 && (j < 0 || !["ISE", "IKI_NOKTA"].includes(belirtecler[j].tur))) ayrilacak.push(i);
  });
  if (!ayrilacak.length) return belirtecler;
  const yeni = belirtecler.slice();
  for (const i of ayrilacak.reverse()) {
    const b = yeni[i];
    yeni.splice(i, 1, { ...b, tur: "DEGIL", deger: "değil" }, { ...b, tur: "ISE", deger: "ise", sutun: b.sutun + 5 });
  }
  return yeni;
}
class SozdizimCozumleyici {
  constructor(belirtecler, dosya, kaynak) {
    this.b = degilseyiAyir(belirtecler);
    this.dosya = dosya || "<kod>";
    this.kaynak = kaynak ? kaynak.normalize("NFC") : "";
    this.i = 0;
    this.donguDerinligi = 0;
    this.eklenenAlanlar = [];   // ayrıştırılan kalıbın metotlarında 'bu.ad = …' ile atanan adlar
    this.islevDerinligi = 0;
    this.parantezDerinligi = 0;
    this.koleksiyonDerinligi = null;   // 'içinde'den önceki koleksiyon okunurken bulunulan parantez derinliği
    this.aralikEngeli = false;
    this.kosulEngeli = false;
    this.yoksaEngeli = false;
    this.bicimliMetinIci = false;  // "{...}" içindeki ifade için açılan alt çözümleyici mi?
    this.SERT = VERI.sert_kelimeler_kume;
    this.YUMUSAK = VERI.yumusak_kelimeler_kume;
  }
  belirtecGosterimi(b, cumleBasi) {   // ayristirici._belirtec_gosterimi
    let ad;
    if (b.tur === "DOSYA_SONU") ad = this.bicimliMetinIci ? "ifadenin sonu" : "dosya sonu";
    else if (b.tur === "YENI_SATIR" && b.deger !== ";") ad = "satır sonu";
    else if (b.tur === "GIRINTI" || b.tur === "CIKINTI") ad = "girinti";
    else return `'${strDeger(b.deger)}'`;
    return cumleBasi ? { "dosya sonu": "Dosya sonu", "ifadenin sonu": "İfadenin sonu", "satır sonu": "Satır sonu", "girinti": "Girinti" }[ad] : ad;
  }
  // --- temel gezinme ---
  mevcut() { return this.i < this.b.length ? this.b[this.i] : this.b[this.b.length - 1]; }
  onceki() { return this.i > 0 ? this.b[this.i - 1] : this.b[0]; }
  sonraki(kac = 1) { const h = this.i + kac; return h < this.b.length ? this.b[h] : this.b[this.b.length - 1]; }
  es(...turler) { return turler.includes(this.mevcut().tur); }
  ilerle() { const b = this.mevcut(); if (this.i < this.b.length - 1) this.i += 1; return b; }
  hata(mesaj, b, ipucu) {
    return new PHata("SozdizimHatasi", mesaj, { satir: b.satir, sutun: b.sutun, dosya: this.dosya, kaynak: this.kaynak, ipucu });
  }
  tuket(tur, mesaj, ipucu) {
    if (this.es(tur)) return this.ilerle();
    throw this.hata(mesaj, this.mevcut(), ipucu);
  }
  kapanisTuket(tur, mesaj, acan, ipucu) {   // ayristirici._kapanis_tuket
    if (this.es(tur)) return this.ilerle();
    const b = this.mevcut();
    if (b.tur === "DOSYA_SONU" || sahip(ACAN_AYRAC, b.tur) || b.satir !== this.onceki().satir) {
      ipucu = this.bicimliMetinIci ? null : `${acan.satir}. satırda açılan '${acan.deger}' kapatılmamış.`;
    } else ipucu = this.yanYanaIpucu(ipucu);
    return this.tuket(tur, mesaj, ipucu);
  }
  deyimSonunuDogrula() {   // ayristirici._deyim_sonunu_dogrula: her deyim kendi satırında ya da ';' ile ayrılmış
    if (this.es(...SATIR_BITIRENLER) || SATIR_BITIRENLER.includes(this.onceki().tur)) return;
    throw this.satirSuruyorHatasi("Her deyim kendi satırına yazılır ya da ';' ile ayrılır; arada bir işleç ya da virgül de unutulmuş olabilir.", false);
  }
  baslikSonunuDogrula(ipucu) {
    if (!(this.es(...SATIR_BITIRENLER, "GIRINTI", "SON") || this.onceki().satir !== this.mevcut().satir)) throw this.satirSuruyorHatasi(ipucu, true);
  }
  satirSuruyorHatasi(ipucu, baslik) {   // ayristirici._satir_suruyor_hatasi
    const b = this.mevcut(), s = this.sonraki(1);
    let ozel;
    if (sahip(ACAN_AYRAC, b.tur)) ozel = `Bu '${b.deger}' fazladan: karşılığı olan bir '${ACAN_AYRAC[b.tur]}' yok.`;
    else if (b.tur === "VIRGUL") ozel = this.ondalikVirgulIpucu(b) || "Birden çok değer köşeli parantezle liste olarak yazılır: [1, 2]";
    else if (baslik && b.tur === "SOL_SUSLU") ozel = "Bloklar süslü parantezle değil, alt satırdan başlayan girintiyle (4 boşluk) yazılır.";
    else if (baslik && ATAMA_ISLECLERI.includes(s.tur)) ozel = null;   // 'her x içinde l y = x': gövde aynı satırda
    else ozel = this.yanYanaIpucu(null);
    const gosterim = b.tur === "METIN" ? "bir metin" : this.belirtecGosterimi(b);
    return this.hata(`Satırın burada bitmesi bekleniyordu, ama ${gosterim} geldi.`, b, ozel || ipucu);
  }
  girintiHatasi(onceki, govdeBitti) {   // ayristirici._girinti_hatasi
    const ifade = onceki !== null && onceki.tur === "IfadeDeyimiDugumu" ? onceki.ifade : null;
    let ipucu = "Satırı öncekiyle aynı hizaya getir; girinti yalnızca blok başlatan satırdan (eğer, her, iken, işlev, kalıp ...) sonra artar.";
    if (govdeBitti || (onceki !== null && ["EgerDugumu", "IslevTanimDugumu"].includes(onceki.tur))) {
      ipucu = "Önceki satırın gövdesi kendi satırında bitti. Birden çok satırlık bloğun ilk deyimi de alt satıra yazılır.";
    } else if (ifade !== null && (ifade.tur === "IcindeDugumu" ||
        (ifade.tur === "IkiTerimliIslemDugumu" && ["==", "!=", "<", "<=", ">", ">=", "ve", "veya"].includes(ifade.islec)))) {
      ipucu = "Önceki satır bir koşulsa sonuna `ise` yaz: x > 3 ise";
    }
    return this.hata("Beklenmeyen girinti: bu satır öncekinden daha içeride, ama yeni bir blok başlamadı.", this.mevcut(), ipucu);
  }
  ondalikVirgulIpucu(b) {
    const o = this.onceki(), s = this.sonraki(1);
    if (o.satir === b.satir && s.satir === b.satir && o.tur === "SAYI" && s.tur === "SAYI" && s.sutun === b.sutun + 1) {
      return `Ondalık sayılarda virgül yerine nokta kullanılır: ${strDeger(o.deger)}.${strDeger(s.deger)}`;
    }
    return null;
  }
  adBelirteciMi(b) { return b.tur !== "METIN" && b.tur !== "SAYI" && this.adMi(b); }
  soldakiTerim(sag) {   // ayristirici._soldaki_terim: sag'ın solunda biten terimin ('bu.ad', 'l[0]') ilk indeksi ve metni
    let i = sag - 1;
    while (i >= 0) {
      if (sahip(ACAN_AYRAC, this.b[i].tur)) {
        let derinlik = 0;
        while (i >= 0) {
          const t = this.b[i].tur;
          derinlik += (sahip(ACAN_AYRAC, t) ? 1 : 0) - (["SOL_PARANTEZ", "SOL_KOSELI", "SOL_SUSLU"].includes(t) ? 1 : 0);
          if (derinlik === 0) break;
          i -= 1;
        }
        if (i > 0 && (this.adBelirteciMi(this.b[i - 1]) || sahip(ACAN_AYRAC, this.b[i - 1].tur))) { i -= 1; continue; }   // 'l[0]', 'f(2)'
      } else if (i > 1 && this.b[i - 1].tur === "NOKTA") { i -= 2; continue; }
      else if (!(this.adBelirteciMi(this.b[i]) || this.b[i].tur === "SAYI" || this.b[i].tur === "METIN")) return [null, null];
      break;
    }
    if (i < 0) return [null, null];
    const bas = this.b[i], son = this.b[sag];
    let metin = this.kaynakArasi(bas, son);
    if (!metin || this.kaynak.split("\n")[bas.satir - 1].includes("\t")) metin = this.adBelirteciMi(this.b[sag - 1]) ? strDeger(this.b[sag - 1].deger) : "x";
    return [i, metin];
  }
  islevAdiMi(ad) {   // ayristirici._islev_adi_mi: yerleşik ya da bu dosyada tanımlanan işlev adı
    return yerlesikIslevMi(ad) || this.b.some((x, i) => x.tur === "ISLEV" && i + 1 < this.b.length && this.b[i + 1].deger === ad);
  }
  yanYanaIpucu(ayracIpucu) {   // ayristirici._yan_yana_ipucu: biten değerin ardından aynı satırda gelen belirtecin ipucu
    const o = this.onceki(), b = this.mevcut(), s = this.sonraki(1);
    if (b.tur === "KISA_ISLEV") return BUYUK_ESIT_IPUCU;
    if (this.herMi()) return "Küme kurucu köşeli parantezle yazılır: [x * 10 her x için sayılar içinde]";
    if (b.tur === "EGER") return VERI.ara_sozcuk_ipuclari["if"];
    const islevMi = x => this.islevAdiMi(x);
    const doldur = (sablon, x, y) => sablon.replace(/\{0\}/g, () => x).replace(/\{1\}/g, () => y);
    const bAd = this.adBelirteciMi(b);
    const sayi = o.tur === "SAYI" && bAd ? this.kaynakArasi(o, b) : null;
    if (sayi && b.sutun === o.sutun + kpUzunluk(sayi)) return `Çarpma için araya '*' yaz: ${sayi} * ${strDeger(b.deger)}`;   // '2x'
    const degerMi = ["SAYI", "METIN", "DOGRU", "YANLIS", "BOS"].includes(b.tur);
    const goster = b.tur === "METIN" ? '"..."' : strDeger(b.deger);
    const [bas, terim] = this.soldakiTerim(this.i);
    const ad = bas !== null && this.adBelirteciMi(o) ? strDeger(o.deger) : null;   // noktalıysa son parçası
    const kucuk = ad !== null ? turkceKucuk(ad) : null;
    const noktali = ad !== null && this.i > 1 && this.b[this.i - 2].tur === "NOKTA";
    const deyimBasi = ad !== null && (bas === 0 ||
      [...SATIR_BITIRENLER, "GIRINTI", "ISE", "DEGILSE", "IKI_NOKTA", "DEGISKEN", "SABIT"].includes(this.b[bas - 1].tur));
    // 'öğrenci sayısı = 5', 'let x = 5'
    if (bAd && deyimBasi && !noktali && ATAMA_ISLECLERI.includes(s.tur)) {
      if (sahip(VERI.bas_sozcuk_ipuclari, kucuk)) return doldur(VERI.bas_sozcuk_ipuclari[kucuk], ad, strDeger(b.deger));
      if (VERI.tur_sozcukleri.includes(kucuk)) {
        return `Adlarda boşluk olmaz: tek bir adsa \`${ad}_${strDeger(b.deger)} ${s.deger} ...\` yaz; \`${ad}\` türüyse önüne yazılmaz, \`${strDeger(b.deger)} ${s.deger} ...\` yeter.`;
      }
      return `Adlarda boşluk olmaz; sözcükleri '_' ile birleştir: ${ad}_${strDeger(b.deger)} ${s.deger} ...`;
    }
    // 'x: tam = 5'
    if (b.tur === "IKI_NOKTA" && deyimBasi && !noktali && this.adBelirteciMi(s)) {
      return `Türüyle tanımlamak için başına \`değişken\` yaz: değişken ${ad}: ${strDeger(s.deger)} = ...`;
    }
    // 'case 1: yaz(1)'
    const onceki = b.tur === "IKI_NOKTA" && bas ? this.b[bas - 1] : null;
    if (onceki !== null && this.adBelirteciMi(onceki) && ["case", "when"].includes(turkceKucuk(strDeger(onceki.deger)))) return DURUM_IPUCU;
    // 'a and b', 'x eşittir 5', 'a ya da b'
    const sozcuk = bAd ? turkceKucuk(strDeger(b.deger)) : null;
    if (sozcuk === "olmalı" || sozcuk === "olmali") return SOZLESME_IPUCU;   // 'x = 5 olmalı'
    if (sozcuk !== null && sahip(VERI.ara_sozcuk_ipuclari, sozcuk) && (sozcuk !== "ya" || turkceKucuk(strDeger(s.deger)) === "da")) {
      return doldur(VERI.ara_sozcuk_ipuclari[sozcuk], strDeger(b.deger), "");
    }
    // 'vur() ma(yaş < 18)', 'vur()MA(...)'
    if (o.tur === "SAG_PARANTEZ" && TUM_CAGRI_SONU_EKLER.includes(sozcuk)) {
      const kuyruk = sozcuk === "ma" || sozcuk === "me" ? "(koşul)" : ZINCIR_EKLER.includes(sozcuk) ? "(...)" : "";
      return `Çağrı eki, çağrının ')' işaretine bitişik ve küçük harfle yazılır: vur()${sozcuk}${kuyruk}`;
    }
    // 'x değil 5'
    if (o.tur === "DEGIL" && (degerMi || bAd)) {
      const sol = this.soldakiTerim(this.i - 1)[1];
      if (islevMi(sol)) return `İşlev çağrısı parantezle yazılır: ${sol}(değil ${goster})`;   // 'yaz değil doğru'
      return `'Eşit değil' \`!=\` ile yazılır: ${sol || "x"} != ${goster}`;
    }
    // 'd boş ise', 'd boş değil', 'x 5 iken'
    const islec = s.tur === "DEGIL" ? "!=" : "==";
    const karsilastirma = `Karşılaştırma \`${islec}\` ile yazılır: ${terim || "x"} ${islec} ${goster}`;
    if (degerMi && ["DEGIL", "ISE", "IKEN", "VE", "VEYA", "OLANA"].includes(s.tur)) return karsilastirma;
    if (ad !== null && (degerMi || bAd || b.tur === "SOL_SUSLU")) {
      if (b.tur === "METIN" && ["f", "r", "b", "u", "fr", "rf"].includes(kucuk) && b.sutun === o.sutun + kp(ad).length) {
        return `Metnin önüne '${ad}' yazılmaz: {ad} gibi yer tutucular her metinde çalışır.`;
      }
      if (sahip(VERI.bas_sozcuk_ipuclari, kucuk) && !noktali) return doldur(VERI.bas_sozcuk_ipuclari[kucuk], ad, goster);
      if (bAd && (kucuk === "yeni" || kucuk === "new")) return ozelAdIpucu(ad, false);
      // 'yaz "a"', 'l.ekle 5', 'print x'; satır başında olmayan 'liste yaz(1)' ise ayrı bir deyimin başıdır
      if (deyimBasi || !(bAd && s.tur === "SOL_PARANTEZ")) {
        const tek = SATIR_BITIRENLER.includes(s.tur) ? `(${goster})` : "(...)";
        const k2 = asciiKatla(kucuk);
        const turkce = sahip(VERI.ingilizce_sozluk, kucuk) ? VERI.ingilizce_sozluk[kucuk]
          : sahip(VERI.ingilizce_cagrilar, k2) ? VERI.ingilizce_cagrilar[k2] : null;
        if (turkce !== null) {
          const ingIpucu = `Petek'te \`${ad}\` yerine \`${turkce}\` kullanılır`;
          if (!yerlesikIslevMi(turkce)) return ingIpucu + ".";
          return `${ingIpucu}; işlev çağrısı parantezle yazılır: ${terim.slice(0, terim.length - ad.length)}${turkce}${tek}`;
        }
        if (noktali || islevMi(ad)) return `İşlev çağrısı parantezle yazılır: ${terim}${tek}`;
      }
    }
    // 'x çift_mi', '"Merhaba" yaz'
    if (bAd && s.tur !== "SOL_PARANTEZ" && islevMi(b.deger)) return `İşlev çağrısı parantezle yazılır: ${b.deger}(${terim || "..."})`;
    if (["BOS", "DOGRU", "YANLIS"].includes(b.tur)) return karsilastirma;
    if (ad !== null && !noktali && bAd && s.tur !== "SOL_PARANTEZ") {
      const tekAd = `tek bir adsa sözcükleri '_' ile birleştir: ${ad}_${strDeger(b.deger)}`;
      if (ayracIpucu) return `${ayracIpucu} İkisi ${tekAd}`;
      return `Adlarda boşluk olmaz; ikisi ${tekAd}. Bir işlevi çağırıyorsan parantez kullan: ${ad}(${strDeger(b.deger)})`;
    }
    if (ayracIpucu) return ayracIpucu;
    if (ad !== null && degerMi) {
      if (deyimBasi) return `Değer vermek için \`${terim} = ${goster}\`, işlev çağırmak için \`${terim}(${goster})\` yaz.`;
      return `Arada bir işleç eksik; bir işlevi çağırıyorsan parantez kullan: ${terim}(${goster})`;
    }
    if (o.tur === "METIN" && b.tur === "METIN") return "Metinleri birleştirmek için araya `+` koy.";
    return null;
  }
  beklenmeyenIpucu(b) {   // ayristirici._beklenmeyen_ipucu
    const o = this.onceki(), i = this.i;
    const bitisik = i > 0 && o.satir === b.satir && b.sutun === o.sutun + kp(strDeger(o.deger)).length;
    if (b.tur === "VIRGUL") return this.ondalikVirgulIpucu(b);
    if (b.tur === "BUYUK" && o.tur === "KUCUK" && bitisik) return "'Eşit değil' `!=` ile yazılır.";   // x <> 3
    if (b.tur === "ATAMA" && (o.tur === "ESIT" || o.tur === "ESIT_DEGIL") && bitisik) return `Karşılaştırma \`${o.deger}\` ile yazılır.`;   // x === 3
    if (b.tur === "BORU" && o.tur === "BORU" && b.deger === "|" && o.deger === "|" && bitisik) return "Koşullar `veya` ile birleştirilir: a veya b";
    if (b.tur === "TAM_BOLU" && (i === 0 || SATIR_BITIRENLER.includes(o.tur) || o.tur === "GIRINTI")) return "Açıklama `#` ile yazılır: # açıklama";
    if (SATIR_BITIRENLER.includes(b.tur) && o.tur === "ISE") return "Koşul yazıyorsan karşılaştırmada `=` değil `==` kullan: x == 5 ise";   // x = 5 ise
    if (SATIR_BITIRENLER.includes(b.tur) && i >= 2 && (o.tur === "ARTI" || o.tur === "EKSI")) {   // x++
      const oo = this.b[i - 2];
      if (oo.tur === o.tur && oo.satir === o.satir && o.sutun === oo.sutun + 1) {
        return `Bir ${o.tur === "ARTI" ? "artırmak" : "azaltmak"} için \`${this.soldakiTerim(i - 2)[1] || "x"} ${o.deger}= 1\` yaz.`;
      }
    }
    return null;
  }
  yeniSatirlariAtla() { while (this.es("YENI_SATIR")) this.ilerle(); }
  turAt(idx) { return idx < this.b.length ? this.b[idx].tur : "DOSYA_SONU"; }
  kelime(b) { return turkceKucuk(strDeger(b.deger)); }

  ifadeKosulsuz() {
    const eski = this.kosulEngeli; this.kosulEngeli = true;
    try { return this.ifade(); } finally { this.kosulEngeli = eski; }
  }
  ifadeYoksasiz() {
    const eski = this.yoksaEngeli; this.yoksaEngeli = true;
    try { return this.ifade(); } finally { this.yoksaEngeli = eski; }
  }
  yumusakAdCagrisiMi() {        // döngü.ekle(4), seç.f(), döngü[0].ekle(4): kelime yapı değil, değişken adı
    const b = this.mevcut(), s = this.sonraki(1).tur;
    if (!this.YUMUSAK.has(turkceKucuk(strDeger(b.deger)))) return false;
    return s === "NOKTA" || (s === "SOL_KOSELI" && ["DONGU", "HER", "HUCRE"].includes(b.tur));
  }
  satirdaIseVarMi(deyimBaglami) {
    if (deyimBaglami && !this.yumusakAdCagrisiMi()) {
      if (this.es("DEGISKEN", "SABIT", "DONDUR", "KIR", "DEVAM", "IKEN", "ICIN", "DONGU", "HER", "SEC", "DENE", "KULLAN", "KALIP", "HUCRE")) return false;
      if (this.islevTanimiMi()) return false;
      if (this.es("SUREKLI") && this.sonraki(1).tur === "TEKRARLA") return false;
      if (this.atamaHedefiMi() || this.cokluAtamaHedefiMi()) return false;
      if (this.hataDondurMu()) return false;
      if (this.sikisikKalipMi()) return false;
      if (this.acikTanimMi()) return false;
    }
    let idx = this.i, derinlik = 0;
    while (idx < this.b.length) {
      const b = this.b[idx];
      if (b.tur === "YENI_SATIR" || b.tur === "CIKINTI" || b.tur === "DOSYA_SONU") break;
      if (ACICILAR.includes(b.tur)) derinlik += 1;
      else if (KAPATICILAR.includes(b.tur)) { derinlik -= 1; if (derinlik < 0) break; }
      else if (derinlik === 0 && b.tur === "ISE") return true;
      idx += 1;
    }
    return false;
  }
  cokSatirliKosulBasliyorMu() {
    if (!this.es("YENI_SATIR")) return false;
    let idx = this.i;
    while (idx < this.b.length && this.b[idx].tur === "YENI_SATIR") idx += 1;
    return idx < this.b.length && this.b[idx].tur === "GIRINTI";
  }
  secimIfadesiTuru() {      // ayristirici._secim_ifadesi_turu
    const n = this.b.length;
    if (this.i >= n) return null;
    if (this.es("SEC")) {
      let idx = this.i + 1, derinlik = 0, hedefVar = false;
      while (idx < n) {
        const b = this.b[idx];
        if (["YENI_SATIR", "CIKINTI", "DOSYA_SONU"].includes(b.tur) && derinlik === 0) break;
        if (ACICILAR.includes(b.tur)) { derinlik += 1; hedefVar = true; }
        else if (KAPATICILAR.includes(b.tur)) { derinlik -= 1; if (derinlik < 0) return null; }
        else if (derinlik === 0) {
          if (b.tur === "IKI_NOKTA") { idx += 1; break; }
          hedefVar = true;
        }
        idx += 1;
      }
      if (hedefVar && derinlik === 0 && idx < n && this.b[idx].tur === "YENI_SATIR") {
        while (idx < n && this.b[idx].tur === "YENI_SATIR") idx += 1;
        if (idx < n && ["GIRINTI", "SON"].includes(this.b[idx].tur)) return "sec";
      }
      return null;
    }
    const islecTurleri = ["ARTI", "EKSI", "CARPI", "BOLU", "TAM_BOLU", "MOD", "US", "ESIT", "ESIT_DEGIL", "KUCUK", "KUCUK_ESIT",
      "BUYUK", "BUYUK_ESIT", "VE", "VEYA", "DEGIL", "BOSSA", "OK", "BORU", "VIRGUL", "ATAMA", "ISE", "IKI_NOKTA"];
    let idx = this.i, derinlik = 0;
    while (idx < n) {
      const b = this.b[idx];
      if (["YENI_SATIR", "CIKINTI", "DOSYA_SONU"].includes(b.tur) && derinlik === 0) break;
      if (ACICILAR.includes(b.tur)) derinlik += 1;
      else if (KAPATICILAR.includes(b.tur)) { derinlik -= 1; if (derinlik < 0) return null; }
      else if (derinlik === 0 && b.tur === "GORE" && idx > this.i) {
        const onceki = this.b[idx - 1];
        if (onceki.tur === "DEGERINE") {
          if (idx - 1 > this.i && !islecTurleri.includes(this.b[idx - 2].tur)) return "gore";
        } else if (!islecTurleri.includes(onceki.tur)) {
          let s = idx + 1;
          if (s < n && this.b[s].tur === "IKI_NOKTA") s += 1;
          if (s < n && this.b[s].tur === "YENI_SATIR") {
            while (s < n && this.b[s].tur === "YENI_SATIR") s += 1;
            if (s < n && ["GIRINTI", "SON"].includes(this.b[s].tur)) return "gore";
          }
        }
      }
      idx += 1;
    }
    return null;
  }
  degerIfadesi() {
    if (this.cokSatirliKosulBasliyorMu()) return this.cokSatirliKosulIfadesi();
    const secimTuru = this.secimIfadesiTuru();
    if (secimTuru === "sec") {
      const bS = this.ilerle();
      const hedef = this.ifadeKosulsuz();
      return this.secimIfadesi(hedef, bS.satir, bS.sutun);
    }
    if (secimTuru === "gore") {
      const hedef = this.ifadeKosulsuz();
      if (this.es("DEGERINE")) this.ilerle();
      this.tuket("GORE", "'değerine' kelimesinden sonra 'göre' bekleniyordu.");
      return this.secimIfadesi(hedef, hedef.satir, hedef.sutun);
    }
    return this.ifade();
  }
  cokSatirliKosulIfadesi() {
    this.yeniSatirlariAtla();
    const bG = this.tuket("GIRINTI", "Çok satırlı şart ifadesi için girintili dallar bekleniyordu.");
    const basSatir = bG.satir, basSutun = bG.sutun;
    const dallar = [];
    let varsayilan = null;
    this.yeniSatirlariAtla();
    while (!this.es("CIKINTI", "DOSYA_SONU")) {
      if (varsayilan !== null) {
        throw this.hata("Çok satırlı şart ifadesinde 'yoksa'/'değilse' dalından sonra başka dal gelemez.", this.mevcut());
      }
      if (this.es("DEGILSE")) {
        this.ilerle();
        if (this.es("EGER") || this.satirdaIseVarMi(false)) {
          if (this.es("EGER")) this.ilerle();
          const k = this.ifadeKosulsuz();
          this.tuket("ISE", "Çok satırlı şart ifadesinde her koşuldan sonra 'ise' bekleniyordu.");
          if (this.es("IKI_NOKTA", "OK")) this.ilerle();
          const v = this.ifadeYoksasiz();
          dallar.push([k, v]);
        } else {
          if (this.es("IKI_NOKTA", "OK")) this.ilerle();
          varsayilan = this.ifade();
        }
      } else {
        if (this.es("EGER")) this.ilerle();
        const k = this.ifadeKosulsuz();
        this.tuket("ISE", "Çok satırlı şart ifadesinde her koşuldan sonra 'ise' bekleniyordu.");
        if (this.es("IKI_NOKTA", "OK")) this.ilerle();
        const v = this.ifadeYoksasiz();
        dallar.push([k, v]);
      }
      if (!this.es("YENI_SATIR", "CIKINTI", "DOSYA_SONU")) {
        const m = this.mevcut();
        throw this.hata(`Çok satırlı şart ifadesi dalından sonra yeni satır bekleniyordu, '${strDeger(m.deger)}' bulundu.`, m);
      }
      this.yeniSatirlariAtla();
    }
    if (this.es("CIKINTI")) this.ilerle();
    if (!dallar.length || varsayilan === null) {
      throw new PHata("SozdizimHatasi", "Çok satırlı şart ifadesinde en az bir 'koşul ise değer' dalı ve sonunda 'yoksa'/'değilse' dalı bulunmalıdır.",
        { satir: basSatir, sutun: basSutun, dosya: this.dosya, kaynak: this.kaynak, ipucu: 'Örnek:\n    puan >= 85 ise "Pekiyi"\n    yoksa "Diğer"' });
    }
    return D.KosulIfadesi(dallar, varsayilan, basSatir, basSutun);
  }
  parcaliIslevGovdesiMi() {
    if (!this.es("GIRINTI")) return false;
    const yasak = ["DONDUR", "KIR", "DEVAM", "DEGISKEN", "SABIT", "KULLAN", "IKEN", "DENE", "SEC", "KALIP", "HUCRE", "ISLEV", ...ATAMA_ISLECLERI];
    let idx = this.i + 1;
    const n = this.b.length;
    let derinlik = 0;
    const satirlar = [];
    let ilkTur = null, sonTur = null, iseVar = false;
    while (idx < n) {
      const b = this.b[idx];
      if (b.tur === "CIKINTI" || b.tur === "DOSYA_SONU") break;
      if (b.tur === "GIRINTI") return false;
      if (b.tur === "YENI_SATIR" && derinlik === 0) {
        if (ilkTur !== null) {
          if (sonTur === "IKI_NOKTA") return false;
          satirlar.push([ilkTur, sonTur, iseVar]);
          ilkTur = null; sonTur = null; iseVar = false;
        }
        idx += 1;
        continue;
      }
      if (b.tur !== "YENI_SATIR") { if (ilkTur === null) ilkTur = b.tur; sonTur = b.tur; }
      if (ACICILAR.includes(b.tur)) derinlik += 1;
      else if (KAPATICILAR.includes(b.tur)) { derinlik -= 1; if (derinlik < 0) return false; }
      else if (derinlik === 0) {
        if (yasak.includes(b.tur)) return false;
        if (b.tur === "TANIMLAYICI" && asciiKatla(turkceKucuk(strDeger(b.deger))) === "olmali") return false;
        if (b.tur === "ISE") iseVar = true;
      }
      idx += 1;
    }
    if (ilkTur !== null) {
      if (sonTur === "IKI_NOKTA") return false;
      satirlar.push([ilkTur, sonTur, iseVar]);
    }
    if (derinlik !== 0 || satirlar.length < 2) return false;
    for (const s of satirlar.slice(0, -1)) if (!s[2]) return false;
    const son = satirlar[satirlar.length - 1];
    if (son[0] !== "DEGILSE" || son[2]) return false;
    return true;
  }
  ayristir() {
    try { return this.programiAyristir(); }
    catch (e) {
      if (e instanceof PHata && e.sinif === "SozdizimHatasi") {
        const satirlar = [e.satir, this.onceki().satir];
        if (this.b.some((b, i) => satirlar.includes(b.satir) && icTirnaklaBolunmusMu(this.b, i))) e.ipucu = IC_TIRNAK_IPUCU;
      }
      throw e;
    }
  }
  icTirnagiReddet(b) {   // ayristirici._ic_tirnagi_reddet
    const s = this.sonraki(1), s2 = this.sonraki(2);
    const bitisik = s.satir === b.satir && s.sutun === b.bitisSutun + 1 && s2.tur === "METIN" && s2.sutun === s.sutun + kp(strDeger(s.deger)).length;
    if ((bitisik || s.tur === "TANIMLAYICI" || s.tur === "SAYI" || s.tur === "METIN") && icTirnaklaBolunmusMu(this.b, this.i)) {
      throw this.hata(IC_TIRNAK_ILETISI, { satir: b.satir, sutun: b.bitisSutun }, IC_TIRNAK_IPUCU);
    }
  }
  programiAyristir() {
    this.sonBelirteciniReddet();
    const deyimler = [];
    this.yeniSatirlariAtla();
    while (!this.es("DOSYA_SONU")) {
      if (this.es("GIRINTI", "CIKINTI")) {
        if (deyimler.length && this.es("GIRINTI")) throw this.girintiHatasi(deyimler[deyimler.length - 1]);   // programın tümü içeriden başlayabilir
        this.ilerle();
        continue;
      }
      if (this.orneklerBasiMi()) {
        deyimler.push(this.orneklerBlogu(deyimler.length ? deyimler[deyimler.length - 1] : null));
        this.yeniSatirlariAtla();
        continue;
      }
      const d = this.deyim();
      if (d) deyimler.push(d);
      this.deyimSonunuDogrula();
      this.yeniSatirlariAtla();
    }
    return D.Program(deyimler);
  }
  orneklerBasiMi() {   // ayristirici._ornekler_basi_mi
    const b = this.mevcut();
    if (b.tur !== "TANIMLAYICI" || asciiKatla(turkceKucuk(strDeger(b.deger))) !== "ornekler") return false;
    const s1 = this.sonraki(1);
    if (s1.tur === "IKI_NOKTA") { const s2 = this.sonraki(2); return s2.tur === "YENI_SATIR" && s2.deger !== ";"; }
    return s1.tur === "YENI_SATIR" && s1.deger !== ";" && this.sonraki(2).tur === "GIRINTI";
  }
  orneklerBlogu(onceki) {   // ayristirici._ornekler_blogu
    const b = this.ilerle();
    if (this.es("IKI_NOKTA")) this.ilerle();
    if (!onceki || onceki.tur !== "IslevTanimDugumu") {
      throw this.hata("`örnekler` bloğu bir işlev tanımından hemen sonra gelmeli.", b,
        "Örnek: 'işlev kare(x) = x * x' satırının altına 'örnekler:' yaz, girintili satırlara 'kare(3) == 9' gibi beklentiler ekle.");
    }
    const ifadeler = [];
    for (const d of this.blok([], true)) {
      if (d.tur !== "IfadeDeyimiDugumu") {
        throw this.hata("`örnekler` bloğuna yalnızca sınanacak ifadeler yazılır (ör. kare(3) == 9).", d,
          "Atama ya da döngü gibi deyimleri işlevin içine ya da bir sınav işlevine (işlev test_...) taşı.");
      }
      ifadeler.push(d.ifade);
    }
    return { tur: "OrneklerDugumu", islev_adi: onceki.ad, ifadeler, satir: b.satir, sutun: b.sutun };
  }
  sonHatasi(b) {
    return this.hata("'son' artık kullanılmıyor: bloklar Python'daki gibi yalnız girintiyle biter.", b,
      "Bu 'son' kelimesini sil; bloğun bittiğini girintiyi geri alarak göster. Boş bir blok gerekiyorsa içine yalnızca 'boş' yaz.");
  }
  sonBelirteciniReddet() {
    // 'son' blok kapatıcısı kaldırıldı (2026-11-27): satırda tek başına 'son' açık hata (yorumlayıcıyla birebir);
    // yumuşak anahtar kelime olarak değişken adı olabilir ('son = 5', 'x.son')
    const basi = ["YENI_SATIR", "GIRINTI", "CIKINTI"], sonu = ["YENI_SATIR", "CIKINTI", "DOSYA_SONU"];
    for (let i = 0; i < this.b.length; i++) {
      if (this.b[i].tur !== "SON") continue;
      const basta = i === 0 || basi.includes(this.b[i - 1].tur);
      const sonda = i + 1 >= this.b.length || sonu.includes(this.b[i + 1].tur);
      if (basta && sonda) throw this.sonHatasi(this.b[i]);
    }
  }
  // --- bağlamsal/sert anahtar kelime yardımcıları ---
  adMi(b) {
    if (b === undefined) b = this.mevcut();
    const k = this.kelime(b);
    if (this.SERT.has(k)) return false;
    if (this.YUMUSAK.has(k)) return true;
    return b.tur === "TANIMLAYICI";
  }
  sertKelimeMi(b) {
    if (b === undefined) b = this.mevcut();
    return this.SERT.has(this.kelime(b));
  }
  sertKelimeHatasi(b) {
    const d = strDeger(b.deger);
    throw new PHata("SozdizimHatasi", `\`${d}\` Petek'in özel bir kelimesi, ad olarak kullanılamaz. Başka bir ad seç (ör. \`${d}_\`).`,
      { satir: b.satir, sutun: b.sutun, dosya: this.dosya, kaynak: this.kaynak });
  }
  basibosDalHatasi(b) {     // ayristirici._basibos_dal_hatasi
    const d = strDeger(b.deger);
    let sahip = "bir koşula";
    let ipucu = `\`${d}\`, bağlı olduğu koşulun bloğundan hemen sonra ve o koşulla aynı hizada yazılır; arada başka deyim olmaz.`;
    if (b.tur === "ISE") ipucu = `Koşul ile \`${d}\` aynı satırda yazılır: x > 3 ${d}`;
    else if (b.tur === "YAKALA") {
      sahip = "bir `dene` bloğuna";
      ipucu = `\`${d}\`, \`dene\` bloğundan hemen sonra ve onunla aynı hizada yazılır; arada başka deyim olmaz.`;
    }
    throw this.hata(`\`${d}\` burada ${sahip} bağlı değil.`, b, ipucu);
  }
  adTuket(mesaj, ipucu) {
    const b = this.mevcut();
    if (this.sertKelimeMi(b)) this.sertKelimeHatasi(b);
    if (this.adMi(b)) return this.ilerle();
    if (mesaj === undefined || mesaj === null) mesaj = `${this.belirtecGosterimi(b, true)} yerine bir ad bekleniyordu.`;
    throw this.hata(mesaj, b, ipucu);
  }
  tekAtamaHedefiTara(bas) {     // ayristirici._tek_atama_hedefi_tara: geçersizse -1
    const n = this.b.length;
    if (bas >= n) return -1;
    const b0 = this.b[bas];
    if (!(this.adMi(b0) || this.SERT.has(this.kelime(b0)))) return -1;
    let idx = bas + 1;
    while (idx < n) {
      const b = this.b[idx];
      if (b.tur === "YENI_SATIR" || b.tur === "CIKINTI" || b.tur === "DOSYA_SONU") break;
      if (b.tur === "NOKTA") {
        idx += 1;
        if (idx >= n) return -1;
        const bs = this.b[idx];
        if (!(this.adMi(bs) || this.SERT.has(this.kelime(bs)))) return -1;
        idx += 1;
      } else if (b.tur === "SOL_KOSELI") {
        let derinlik = 0;
        while (idx < n) {
          const c = this.b[idx];
          if (ACICILAR.includes(c.tur)) derinlik += 1;
          else if (KAPATICILAR.includes(c.tur)) { derinlik -= 1; if (derinlik === 0) { idx += 1; break; } }
          else if (c.tur === "YENI_SATIR" || c.tur === "DOSYA_SONU") return -1;
          idx += 1;
        }
        if (derinlik !== 0) return -1;
      } else break;
    }
    return idx;
  }
  atamaHedefiMi(bas) {
    if (bas === undefined) bas = this.i;
    const idx = this.tekAtamaHedefiTara(bas);
    if (idx < 0 || idx >= this.b.length) return false;
    return ATAMA_ISLECLERI.includes(this.b[idx].tur);
  }
  cokluAtamaHedefiMi(bas) {     // a, b = ... | d[1], d[2] = ...
    if (bas === undefined) bas = this.i;
    const n = this.b.length;
    let idx = this.tekAtamaHedefiTara(bas);
    if (idx < 0 || idx >= n || this.b[idx].tur !== "VIRGUL") return false;
    let hedefSayisi = 1;
    while (idx < n && this.b[idx].tur === "VIRGUL") {
      idx = this.tekAtamaHedefiTara(idx + 1);
      if (idx < 0) return false;
      hedefSayisi += 1;
    }
    if (hedefSayisi < 2 || idx >= n) return false;
    return ATAMA_ISLECLERI.includes(this.b[idx].tur);
  }
  cokluAtamaDegerleriOku(hedefSayisi, esitB) {
    const ilk = this.degerIfadesi();
    if (!this.es("VIRGUL")) return [ilk];
    const degerler = [ilk];
    while (this.es("VIRGUL")) { this.ilerle(); degerler.push(this.ifade()); }
    if (degerler.length !== hedefSayisi) {
      throw this.hata(`Çoklu atamada sol tarafta ${hedefSayisi} hedef, sağ tarafta ${degerler.length} değer var.`, esitB,
        "Her hedef için bir değer yaz veya sağ tarafa tek bir liste/metin ver.");
    }
    return degerler;
  }
  eklenenAlanNotEt(h) {   // ayristirici._eklenen_alan_not_et
    if (h.tur === "NitelikErisimDugumu" && h.hedef.tur === "DegiskenDugumu" && (h.hedef.ad === "bu" || h.hedef.ad === "kendisi")
      && !this.eklenenAlanlar.includes(h.nitelik)) this.eklenenAlanlar.push(h.nitelik);
  }
  cokluAtamaDeyimi() {
    const hedefler = [];
    for (;;) {
      const bH = this.mevcut();
      if (this.sertKelimeMi(bH)) this.sertKelimeHatasi(bH);
      const hedef = this.cagriVeIndeks();
      if (!["DegiskenDugumu", "IndeksErisimDugumu", "NitelikErisimDugumu"].includes(hedef.tur)) {
        throw this.hata("Geçersiz atama hedefi.", bH,
          "Yalnızca bir değişkene, nesne özelliğine veya dizi/sözlük elemanına atama yapabilirsin.");
      }
      hedefler.push(hedef);
      if (this.es("VIRGUL")) { this.ilerle(); continue; }
      break;
    }
    const islecB = this.ilerle();
    if (islecB.tur !== "ATAMA") {
      throw this.hata("Çoklu atamada yalnızca '=' kullanılabilir.", islecB, "Bileşik atamaları ayrı satırlarda yaz: a += 1; b += 2");
    }
    const degerler = this.cokluAtamaDegerleriOku(hedefler.length, islecB);
    for (const h of hedefler) this.eklenenAlanNotEt(h);
    return D.CokluAtama(hedefler, degerler, false, false, islecB.satir, islecB.sutun);
  }
  islevBasligiMi(idx) {
    const n = this.b.length;
    if (idx >= n || this.b[idx].tur !== "ISLEV") return false;
    if (idx + 2 >= n) return false;
    const adB = this.b[idx + 1];
    if (!(this.adMi(adB) || this.SERT.has(this.kelime(adB)))) return false;
    const s = this.b[idx + 2];
    if (s.tur === "SOL_PARANTEZ") return true;
    if (s.tur === "SOL_KOSELI") {
      let j = idx + 3, derinlik = 1;
      while (j < n && derinlik > 0) {
        const t = this.b[j].tur;
        if (t === "SOL_KOSELI") derinlik += 1;
        else if (t === "SAG_KOSELI") derinlik -= 1;
        else if (t === "YENI_SATIR" || t === "DOSYA_SONU") return false;
        j += 1;
      }
      return derinlik === 0 && j < n && this.b[j].tur === "SOL_PARANTEZ";
    }
    return false;
  }
  islevTanimiMi() { return this.islevBasligiMi(this.i); }
  ulestirmeDegeriAl(b) {
    if (b === undefined) b = this.mevcut();
    if (b.tur !== "TANIMLAYICI") return null;
    const k = this.kelime(b);
    if (Object.prototype.hasOwnProperty.call(VERI.ulestirme, k)) return BigInt(VERI.ulestirme[k]);
    const m = RAKAM_ULESTIRME_RE.exec(k);
    if (m) return BigInt(m[1]);
    return null;
  }
  adimVeyaUlestirmeTuket(okuyucu) {
    if (!okuyucu) okuyucu = () => this.ifade();
    if (this.es("ADIM")) { this.ilerle(); return okuyucu(); }
    const b = this.mevcut();
    const u = this.ulestirmeDegeriAl(b);
    if (u !== null) { this.ilerle(); return D.Sayi(u, b.satir, b.sutun); }
    return null;
  }
  satirdaAralikDongusuVarMi() {
    if (this.parantezDerinligi > 0) return false;
    let idx = this.i + 1, derinlik = 0;
    while (idx < this.b.length) {
      const b = this.b[idx];
      if (b.tur === "YENI_SATIR" || b.tur === "DOSYA_SONU" || b.tur === "CIKINTI") break;
      if (ACICILAR.includes(b.tur)) derinlik += 1;
      else if (KAPATICILAR.includes(b.tur)) { derinlik -= 1; if (derinlik < 0) break; }
      else if (derinlik === 0) {
        if (b.tur === "ICINDEN" || b.tur === "ICINDE") return false;
        if (b.tur === "ARASI" || b.tur === "HER" || b.tur === "ICIN") return true;
        if (b.tur === "TANIMLAYICI" && this.kelime(b) === "her") return true;
      }
      idx += 1;
    }
    return false;
  }
  // --- deyimler ---
  deyim() {
    this.yeniSatirlariAtla();
    if (this.es("DOSYA_SONU")) return null;
    let b = this.mevcut();
    if (this.orneklerBasiMi()) {
      throw this.hata("`örnekler` bloğu yalnızca en dış düzeydeki bir işlev tanımından sonra yazılabilir.", b,
        "'örnekler:' satırını girintisiz yaz ve işlev tanımının hemen altına koy.");
    }
    if (this.cokluAtamaHedefiMi()) return this.cokluAtamaDeyimi();
    if (this.atamaHedefiMi()) {
      if (this.sertKelimeMi(b)) this.sertKelimeHatasi(b);
      return this.atamaVeyaIfade();
    }
    if (this.yumusakAdCagrisiMi()) return this.atamaVeyaIfade();
    if (b.tur === "TANIMLAYICI") {
      const k = turkceKucuk(b.deger);
      if (Object.prototype.hasOwnProperty.call(VERI.ingilizce_anahtar, k)) {
        const satirBasi = this.i === 0 || this.onceki().satir !== b.satir ||
          ["GIRINTI", "CIKINTI", "YENI_SATIR"].includes(this.onceki().tur);
        if (satirBasi && this.sonraki(1).tur !== "ATAMA") {
          throw new PHata("SozdizimHatasi", `Petek'te \`${b.deger}\` yerine ${VERI.ingilizce_anahtar[k]} yazılır.`,
            { satir: b.satir, sutun: b.sutun, dosya: this.dosya, kaynak: this.kaynak });
        }
      }
    }
    if (this.acikTanimMi()) ret("'açık' dışa aktarım (sistem kipi)");
    if (this.es("DEGISKEN", "SABIT")) return this.degiskenTanimi();
    if (this.es("EGER")) return this.egerDeyimi();
    if (this.es("IKEN")) return this.ikenDeyimi();
    if (this.es("SUREKLI") && this.sonraki(1).tur === "TEKRARLA") return this.surekliTekrarlaDeyimi();
    if (this.es("ICIN", "DONGU")) { if (!this.atamaHedefiMi()) return this.icinDeyimi(); }
    if (this.es("HER") || (this.es("TANIMLAYICI") && this.kelime(this.mevcut()) === "her")) {
      if (!this.atamaHedefiMi()) return this.herDeyimi();
    }
    if (this.es("ISLEV")) {
      if (this.islevTanimiMi()) return this.islevTanimi();
      if (this.sertKelimeMi(b)) this.sertKelimeHatasi(b);
      return this.atamaVeyaIfade();
    }
    if (this.hataDondurMu()) ret("'hata döndür' (sistem kipi)");
    if (this.es("DONDUR")) { if (!this.atamaHedefiMi()) return this.dondurDeyimi(); }
    if (this.es("KIR")) {
      b = this.ilerle();
      if (this.donguDerinligi <= 0) throw this.hata("`kır` yalnızca bir döngünün içinde kullanılabilir.", b);
      return D.Kir(b.satir, b.sutun);
    }
    if (this.es("DEVAM")) {
      b = this.ilerle();
      if (this.donguDerinligi <= 0) throw this.hata("`devam` yalnızca bir döngünün içinde kullanılabilir.", b);
      return D.Devam(b.satir, b.sutun);
    }
    if (this.es("SEC")) {
      if (!this.atamaHedefiMi()) { this.ilerle(); const h = this.ifade(); return this.secimDeyimi(h); }
    }
    if (this.es("DENE")) return this.deneDeyimi();
    if (this.es("KULLAN")) return this.kullanDeyimi();
    if (this.sikisikKalipMi()) ret("'sıkışık kalıp' (sistem kipi)");
    if (this.es("KALIP", "HUCRE")) { if (!this.atamaHedefiMi()) return this.kalipTanimi(); }
    if (this.es("ARI") && this.sonrakiAriCagrisiMi()) return this.ariDeyimi();
    if (this.es("DEGILSE", "ISE", "YAKALA")) this.basibosDalHatasi(b);
    return this.atamaVeyaIfade();
  }
  satirdaDondururVarMi() {
    let idx = this.i, derinlik = 0;
    while (idx < this.b.length) {
      const b = this.b[idx];
      if (["YENI_SATIR", "DOSYA_SONU", "GIRINTI", "CIKINTI"].includes(b.tur) && derinlik === 0) break;
      if (ACICILAR.includes(b.tur)) derinlik += 1;
      else if (KAPATICILAR.includes(b.tur)) derinlik -= 1;
      else if (derinlik === 0 && asciiKatla(turkceKucuk(strDeger(b.deger))) === "dondurur") return true;
      idx += 1;
    }
    return false;
  }
  turIfadesi() {   // ayristirici._tur_ifadesi: tür bildirimi programın çalışmasını etkilemez, yalnız yazımı denetlenir
    const b = this.mevcut(), k = asciiKatla(this.kelime(b));
    if (k === "belki" || k === "kesit") { this.ilerle(); this.turIfadesi(); return; }
    if (b.tur === "SAYI") {
      if (strDeger(b.deger).includes(".")) throw this.hata(`Sabit dizi boyutu tamsayı olmalıdır, '${strDeger(b.deger)}' geçersiz.`, b);
      this.ilerle(); this.turIfadesi(); return;
    }
    if (!(this.adMi(b) || b.tur === "TANIMLAYICI")) {
      throw this.hata(`Geçerli bir tür adı bekleniyordu, ancak ${this.belirtecGosterimi(b)} bulundu.`, b,
        "Örnek türler: tam32, metin, tam32 dizisi, sözlük[metin, tam32]");
    }
    this.ilerle();
    while (this.es("NOKTA")) { this.ilerle(); this.adTuket("Tür adında '.' sonrasında bir kalıp/tür adı bekleniyordu.", "Örnek: m.Vektor"); }
    if (this.es("SOL_KOSELI")) {
      this.ilerle();
      while (!this.es("SAG_KOSELI")) {
        this.turIfadesi();
        if (!this.es("VIRGUL")) break;
        this.ilerle();
      }
      this.tuket("SAG_KOSELI", "Tür parametre listesini kapatmak için ']' bekleniyordu.");
    }
    while (asciiKatla(this.kelime(this.mevcut())) === "dizisi") this.ilerle();
  }
  degiskenTanimi() {
    const bT = this.ilerle();
    const sabit = bT.tur === "SABIT";
    const adB = this.adTuket(`'${strDeger(bT.deger)}' ifadesinden sonra bir değişken adı bekleniyordu.`, "Örnek: değişken sayı = 10");
    if (this.es("VIRGUL")) {    // değişken a, b = 1, 2 | sabit a, b = liste
      const hedefler = [D.Degisken(adB.deger, adB.satir, adB.sutun)];
      while (this.es("VIRGUL")) {
        this.ilerle();
        const s = this.adTuket("Virgülden sonra bir değişken adı bekleniyordu.", "Örnek: değişken a, b = 1, 2");
        hedefler.push(D.Degisken(s.deger, s.satir, s.sutun));
      }
      if (!this.es("ATAMA")) {
        throw this.hata("Çoklu değişken tanımında '=' ile başlangıç değeri verilmelidir.", this.mevcut(),
          "Örnek: değişken a, b = 1, 2 veya değişken ilk, ikinci = liste");
      }
      const esitB = this.ilerle();
      const degerler = this.cokluAtamaDegerleriOku(hedefler.length, esitB);
      return D.CokluAtama(hedefler, degerler, true, sabit, bT.satir, bT.sutun);
    }
    if (this.es("IKI_NOKTA")) { this.ilerle(); this.turIfadesi(); }
    let deger = null;
    if (this.es("ATAMA")) { this.ilerle(); deger = this.degerIfadesi(); }
    else if (sabit) {
      throw new PHata("SozdizimHatasi", `'${adB.deger}' sabiti için başlangıç değeri atanmalıdır.`,
        { satir: adB.satir, sutun: adB.sutun, dosya: this.dosya, kaynak: this.kaynak,
          ipucu: "Sabitler boş bırakılamaz. Örnek: sabit PI: gerçek64 = 3.14" });
    }
    return D.DegiskenTanim(adB.deger, deger, sabit, bT.satir, bT.sutun);
  }
  egerGovdeOku(bitiriciler, tekSatirIzni) {
    if (tekSatirIzni === undefined) tekSatirIzni = true;
    if (!tekSatirIzni || this.es("YENI_SATIR", "GIRINTI", "CIKINTI", "DOSYA_SONU")) {
      this.baslikSonunuDogrula("Koşuldan sonra `ise` yazılır: eğer x > 3 ise yaz(x)");
      this.yeniSatirlariAtla();
      return [this.blok(bitiriciler), true];
    }
    const eski = this.yoksaEngeli;
    if (bitiriciler.includes("DEGILSE")) this.yoksaEngeli = true;
    let tek;
    try { tek = this.deyim(); } finally { this.yoksaEngeli = eski; }
    return [tek !== null ? [tek] : [], false];
  }
  kosuluDogrula(kosul) {   // ayristirici._kosulu_dogrula: 'x => 3' her zaman doğru sayılan bir kısa işlevdir
    if (this.es("ATAMA")) {
      const bA = this.ilerle();
      throw this.hata("Koşulda '=' kullanılamaz.", bA, this.es("KUCUK") ? "'Küçük ya da eşit' `<=` ile yazılır." : KOSULDA_ESIT_IPUCU);
    }
    if (kosul !== null && kosul.tur === "KisaIslevDugumu") throw this.hata("Koşulda '=>' kullanılamaz.", kosul, BUYUK_ESIT_IPUCU);
  }
  egerDevamAyristir(kosul, basSatir, basSutun) {
    this.kosuluDogrula(kosul);
    let ayirici = false;
    if (this.es("ISE")) { this.ilerle(); ayirici = true; }
    if (this.es("IKI_NOKTA")) { this.ilerle(); ayirici = true; }
    let [govde, blokAcildi] = this.egerGovdeOku(["DEGILSE"], ayirici);
    const degilseEgerler = [];
    let degilseGovde = [];
    for (;;) {
      if (!this.es("DEGILSE")) {
        let bak = this.i;
        while (bak < this.b.length && this.b[bak].tur === "YENI_SATIR") bak += 1;
        if (bak < this.b.length && this.b[bak].tur === "DEGILSE") this.yeniSatirlariAtla();
        else break;
      }
      this.ilerle();
      if (this.es("EGER")) {
        this.ilerle();
        const dK = this.ifadeKosulsuz();
        this.kosuluDogrula(dK);
        let dAy = false;
        if (this.es("ISE")) { this.ilerle(); dAy = true; }
        if (this.es("IKI_NOKTA")) { this.ilerle(); dAy = true; }
        const [dG, dalBlok] = this.egerGovdeOku(["DEGILSE"], dAy);
        blokAcildi = blokAcildi || dalBlok;
        degilseEgerler.push([dK, dG]);
      } else if (this.es("IKI_NOKTA", "YENI_SATIR", "GIRINTI", "CIKINTI", "DOSYA_SONU")) {
        if (this.es("IKI_NOKTA")) this.ilerle();
        const [g, dalBlok] = this.egerGovdeOku([]);
        degilseGovde = g;
        blokAcildi = blokAcildi || dalBlok;
        break;
      } else if (this.satirdaIseVarMi(true)) {
        const dK = this.ifadeKosulsuz();
        this.kosuluDogrula(dK);
        if (this.es("ISE")) this.ilerle();
        if (this.es("IKI_NOKTA")) this.ilerle();
        const [dG, dalBlok] = this.egerGovdeOku(["DEGILSE"]);
        blokAcildi = blokAcildi || dalBlok;
        degilseEgerler.push([dK, dG]);
      } else {
        const [g, dalBlok] = this.egerGovdeOku([]);
        degilseGovde = g;
        blokAcildi = blokAcildi || dalBlok;
        break;
      }
    }
    if (blokAcildi) {
      this.yeniSatirlariAtla();
    }
    return D.Eger(kosul, govde, degilseEgerler, degilseGovde, basSatir, basSutun);
  }
  egerDeyimi() {
    const bE = this.ilerle();
    const kosul = this.ifadeKosulsuz();
    return this.egerDevamAyristir(kosul, bE.satir, bE.sutun);
  }
  dongu(bitirici) {   // ortak döngü gövdesi (girintiyle biter)
    this.yeniSatirlariAtla();
    this.donguDerinligi += 1;
    let govde;
    try { govde = this.blok([]); } finally { this.donguDerinligi -= 1; }
    this.yeniSatirlariAtla();
    void bitirici;
    return govde;
  }
  ikenDeyimi() {
    const bI = this.ilerle();
    const kosul = this.ifade();
    this.kosuluDogrula(kosul);
    if (this.es("YAP")) this.ilerle();
    if (this.es("IKI_NOKTA")) this.ilerle();
    const govde = this.dongu();
    return D.Iken(kosul, govde, bI.satir, bI.sutun);
  }
  surekliTekrarlaDeyimi() {
    const bS = this.ilerle();
    this.tuket("TEKRARLA", "'sürekli' kelimesinden sonra 'tekrarla' bekleniyordu.", "Örnek: sürekli tekrarla:");
    if (this.es("IKI_NOKTA")) this.ilerle();
    const govde = this.dongu();
    return D.SurekliTekrarla(govde, bS.satir, bS.sutun);
  }
  icinDeyimi() {
    const bI = this.ilerle();
    const degB = this.adTuket("'için' döngüsünde döngü değişkeni adı bekleniyordu.", "Örnek: için i = 1 .. 10 yap");
    this.tuket("ATAMA", `'${degB.deger}' değişkeninden sonra '=' bekleniyordu.`, "Örnek: için i = 1 .. 10");
    let eski = this.aralikEngeli; this.aralikEngeli = true;
    let baslangic;
    try { baslangic = this.ifade(); } finally { this.aralikEngeli = eski; }
    this.tuket("NOKTA_NOKTA", "Aralık belirtmek için '..' bekleniyordu.", "Örnek: 1 .. 10");
    eski = this.aralikEngeli; this.aralikEngeli = true;
    let bitis;
    try { bitis = this.ifade(); } finally { this.aralikEngeli = eski; }
    const adim = this.adimVeyaUlestirmeTuket();
    if (this.es("YAP")) this.ilerle();
    if (this.es("IKI_NOKTA")) this.ilerle();
    const govde = this.dongu();
    return D.Icin(degB.deger, baslangic, bitis, adim, govde, bI.satir, bI.sutun);
  }
  // Liste döngüsünün değişkeni: ad ya da öğeyi çözen '(x, y)' (ayristirici._dongu_degiskeni ile birebir).
  donguDegiskeni(mesaj, ipucu) {
    if (!this.es("SOL_PARANTEZ")) { const b = this.adTuket(mesaj, ipucu); return { ad: b.deger, gosterim: b.deger, cozme: null }; }
    const b = this.ilerle();
    const ornek = "Örnek: her (x, y) içinde noktalar";
    const hedefler = [];
    for (;;) {
      const a = this.adTuket("Döngüde çözülen öğenin parçası için bir değişken adı bekleniyordu.", ornek);
      hedefler.push(D.Degisken(a.deger, a.satir, a.sutun));
      if (!this.es("VIRGUL")) break;
      this.ilerle();
    }
    this.tuket("SAG_PARANTEZ", "Döngüde çözülen adların listesini kapatmak için ')' bekleniyordu.", ornek);
    if (hedefler.length === 1) {
      throw this.hata("Döngüde parantez içinde en az iki ad olmalıdır.", b,
        `Öğeyi çözmeyeceksen parantezsiz yaz: her ${hedefler[0].ad} içinde … (örnek: her (x, y) içinde noktalar)`);
    }
    const gizli = `_öğe_${b.satir}_${b.sutun}`;
    const cozme = D.CokluAtama(hedefler, [D.Degisken(gizli, b.satir, b.sutun)], false, false, b.satir, b.sutun);
    return { ad: gizli, gosterim: `(${hedefler.map(h => h.ad).join(", ")})`, cozme };
  }
  ucuncuAdDenetle(adlar) {   // ayristirici._ucuncu_ad_denetle: 'her x, y, z içinde l'
    const b = this.mevcut();
    if (b.tur !== "VIRGUL") return;
    let yapi = "Küme kurucuda", ipucu = "Öğenin parçaları için öğeye ad verip indeksle: [p[0] + p[1] her p için noktalar]";
    if (adlar) {
      for (let i = this.i; this.turAt(i) === "VIRGUL" && this.adMi(this.b[i + 1]); i += 2) adlar.push(this.b[i + 1].deger);
      const yazim = adlar.some(a => a.startsWith("(")) ? "(x, y) içinde noktalar" : `(${adlar.join(", ")})`;
      yapi = "Döngüde"; ipucu = `Öğenin parçalarına ad vermek için parantez kullan: her ${yazim}`;
    }
    throw this.hata(`${yapi} virgülle en çok iki ad yazılır: sıra ve öğe (sözlükte anahtar ve değer).`, b, ipucu);
  }
  herDeyimi() {
    const bH = this.ilerle();
    const deg = this.donguDegiskeni("'her' kelimesinden sonra bir döngü değişkeni adı bekleniyordu.", "Örnek: her eleman içinde meyveler yap");
    let deg2 = null;
    if (this.es("VIRGUL")) {
      this.ilerle();
      deg2 = this.donguDegiskeni("Virgülden sonra ikinci döngü değişkeni adı bekleniyordu.", "Örnek: her anahtar, değer içinde kovan yap");
      this.ucuncuAdDenetle([deg.gosterim, deg2.gosterim]);
    }
    if (this.es("ICINDE", "ICINDEN")) this.ilerle();
    else this.tuket("ICINDE", `'${(deg2 || deg).gosterim}' sonrasında 'içinde' kelimesi bekleniyordu.`, "Örnek: her eleman içinde dizi");
    const diziIfadesi = this.ifade();
    if (this.es("YAP")) this.ilerle();
    if (this.es("IKI_NOKTA")) this.ilerle();
    const govde = [deg, deg2].filter(d => d && d.cozme).map(d => d.cozme).concat(this.dongu());
    return D.Her(deg.ad, diziIfadesi, govde, deg2 ? deg2.ad : null, bH.satir, bH.sutun);
  }
  islevTanimi() {
    const bI = this.ilerle();
    const adB = this.adTuket(`'${strDeger(bI.deger)}' kelimesinden sonra işlev adı bekleniyordu.`, `Örnek: ${strDeger(bI.deger)} topla(a, b)`);
    if (this.es("SOL_KOSELI")) throw this.egitimdeGenelTanimHatasi(bI, adB, "işlev");
    const bP = this.tuket("SOL_PARANTEZ", `İşlev adından ('${adB.deger}') sonra '(' bekleniyordu.`);
    const parametreler = [];
    const varsayilanlar = {};
    let varsayilanBasladi = false;
    if (!this.es("SAG_PARANTEZ")) {
      for (;;) {
        this.degiskenArgumanReddet();
        const p = this.parametreAdi(parametreler);
        const pAdi = p.deger;
        if (this.es("IKI_NOKTA")) {
          this.ilerle();
          if (asciiKatla(this.kelime(this.mevcut())) === "degisir" &&
              !["VIRGUL", "SAG_PARANTEZ", "ATAMA", "YENI_SATIR", "DOSYA_SONU"].includes(this.sonraki(1).tur)) {
            ret("'değişir' parametresi (sistem kipi)");
          }
          this.turIfadesi();
        }
        if (this.es("ATAMA")) { this.ilerle(); varsayilanlar[pAdi] = this.ifade(); varsayilanBasladi = true; }
        else if (varsayilanBasladi) {
          throw new PHata("SozdizimHatasi", `Varsayılan değeri olan parametrelerden sonra varsayılan değeri olmayan parametre ('${pAdi}') gelemez.`,
            { satir: p.satir, sutun: p.sutun, dosya: this.dosya, kaynak: this.kaynak,
              ipucu: "Varsayılan değeri olan parametreleri parametre listesinin sonuna yazmalısın." });
        }
        parametreler.push(pAdi);
        if (this.es("VIRGUL")) { this.ilerle(); if (this.es("SAG_PARANTEZ")) break; }
        else break;
      }
    }
    this.kapanisTuket("SAG_PARANTEZ", "Parametre listesini kapatmak için ')' bekleniyordu.", bP, "Parametrelerin arasına ',' konur.");
    if (this.es("OK")) {
      const bOk = this.ilerle();
      throw this.hata("Petek'te dönüş türü '->' ile belirtilmez.", bOk,
        "Dönüş türü için '... tam32 döndürür:' biçimini kullanmalısın (ö. işlev topla(a: tam32) tam32 döndürür:).".replace("(ö.", "(ör."));
    }
    if (this.satirdaDondururVarMi()) {
      this.turIfadesi();
      if (asciiKatla(this.kelime(this.mevcut())) !== "dondurur") {
        throw this.hata("Dönüş türünden sonra 'döndürür' kelimesi bekleniyordu.", this.mevcut(),
          "Örnek: işlev topla(a: tam32, b: tam32) tam32 döndürür:");
      }
      this.ilerle();
    }
    if (this.es("ATAMA")) {
      const bA = this.ilerle();
      const eskiD = this.donguDerinligi; this.donguDerinligi = 0;
      let deger;
      try { deger = this.degerIfadesi(); } finally { this.donguDerinligi = eskiD; }
      return D.IslevTanim(adB.deger, parametreler, [D.Dondur(deger, bA.satir, bA.sutun)], varsayilanlar, bI.satir, bI.sutun);
    }
    if (this.es("IKI_NOKTA")) this.ilerle();
    this.yeniSatirlariAtla();
    const eskiD = this.donguDerinligi; this.donguDerinligi = 0;
    this.islevDerinligi += 1;
    let govde;
    try {
      if (this.es("GIRINTI") && this.parcaliIslevGovdesiMi()) {
        const k = this.cokSatirliKosulIfadesi();
        govde = [D.Dondur(k, k.satir, k.sutun)];
      } else govde = this.blok([]);
    } finally { this.donguDerinligi = eskiD; this.islevDerinligi -= 1; }
    this.yeniSatirlariAtla();
    return D.IslevTanim(adB.deger, parametreler, govde, varsayilanlar, bI.satir, bI.sutun);
  }
  hataDondurMu() {
    const b = this.mevcut(), s = this.sonraki(1);
    return b.tur === "TANIMLAYICI" && asciiKatla(turkceKucuk(strDeger(b.deger))) === "hata" &&
      s.tur === "DONDUR" && asciiKatla(turkceKucuk(strDeger(s.deger))) === "dondur" && s.satir === b.satir;
  }
  dondurDeyimi() {
    const bD = this.ilerle();
    if (this.islevDerinligi <= 0) {   // ayristirici.py: _islev_disi_dondur_hatasi
      throw this.hata(`\`${strDeger(bD.deger)}\` yalnızca bir işlevin içinde kullanılabilir.`, bD,
        "Değer döndürmek için önce bir işlev tanımla; örnek: işlev kare(x) = x * x");
    }
    let deger = null;
    if (this.cokSatirliKosulBasliyorMu()) deger = this.cokSatirliKosulIfadesi();
    else if (!this.es("YENI_SATIR", "CIKINTI", "DOSYA_SONU") && !(this.yoksaEngeli && this.es("DEGILSE"))) deger = this.degerIfadesi();
    return D.Dondur(deger, bD.satir, bD.sutun);
  }
  blok(bitiriciler, ornekler) {
    bitiriciler = bitiriciler || [];
    this.yeniSatirlariAtla();
    let girintili = false;
    if (this.es("GIRINTI")) { this.ilerle(); girintili = true; }
    else if (!bitiriciler.some(t => this.es(t))) {
      if (this.es("SON")) throw this.sonHatasi(this.mevcut());   // 'işlev f() son' gibi eski tek satırlık boş blok
      this.baslikSonunuDogrula("Bloğun içi alt satırdan başlar ve girintiyle (4 boşluk) yazılır.");
      throw this.hata("Bloğun başlangıcında girintili bir satır bekleniyordu.", this.mevcut(),
        "Petek dilinde blok içi kodlar girinti (4 boşluk) ile yazılmalıdır.");
    }
    const deyimler = [];
    while (!this.es("DOSYA_SONU")) {
      if (girintili && this.es("CIKINTI")) break;
      if (!girintili && bitiriciler.some(t => this.es(t))) break;
      if (deyimler.length && this.es("GIRINTI")) throw this.girintiHatasi(ornekler ? null : deyimler[deyimler.length - 1]);
      const d = this.deyim();
      if (d) deyimler.push(d);
      this.deyimSonunuDogrula();
      this.yeniSatirlariAtla();
    }
    if (girintili && this.es("CIKINTI")) this.ilerle();
    this.yeniSatirlariAtla();
    return deyimler;
  }
  satirdaHerOncesiAdimVarMi() {
    // Aynı satırda, parantez dışında, 'her'den önce 'adım' var mı ('arası 2 adım her i için')?
    let derinlik = 0;
    for (let j = this.i; j < this.b.length; j++) {
      const t = this.b[j].tur;
      if (["YENI_SATIR", "DOSYA_SONU", "GIRINTI", "CIKINTI"].includes(t)) return false;
      if (["SOL_PARANTEZ", "SOL_KOSELI", "SOL_SUSLU"].includes(t)) derinlik++;
      else if (["SAG_PARANTEZ", "SAG_KOSELI", "SAG_SUSLU"].includes(t)) derinlik--;
      else if (derinlik === 0) {
        if (t === "ADIM") return true;
        if (t === "HER" || t === "ICIN" || this.kelime(this.b[j]) === "her") return false;
      }
    }
    return false;
  }
  aralikDongusuDeyimi(baslangic) {
    this.ilerle();   // '..'
    const eski = this.aralikEngeli; this.aralikEngeli = true;
    let bitis;
    try { bitis = this.ifade(); } finally { this.aralikEngeli = eski; }
    // Asıl biçim (2026-11-27): 2 .. 10 arası 2 adım her çift için; eski yerler de kabul edilir
    let adim = this.adimVeyaUlestirmeTuket();
    let arasiVar = false;
    if (this.es("ARASI")) { this.ilerle(); arasiVar = true; }
    if (adim === null) adim = this.adimVeyaUlestirmeTuket();
    if (adim === null && arasiVar && this.satirdaHerOncesiAdimVarMi()) {
      adim = this.ifade();
      this.tuket("ADIM", "Adım değerinden sonra 'adım' kelimesi bekleniyordu.", "Örnek: 2 .. 10 arası 2 adım her çift için");
    }
    if (this.es("HER") || this.kelime(this.mevcut()) === "her") this.ilerle();
    else {
      const m = arasiVar ? `${this.belirtecGosterimi(this.mevcut(), true)} yerine 'her' kelimesi bekleniyordu.`
        : "Aralık döngüsünde 'arası' veya 'her' kelimesi bekleniyordu.";
      throw this.hata(m, this.mevcut(), "Örnek: 1 .. 5 arası her i için: (adımlı: 2 .. 10 arası 2 adım her çift için:)");
    }
    const degB = this.adTuket("'her' kelimesinden sonra döngü değişkeni adı bekleniyordu.", "Örnek: 1 .. 5 arası her i için yap");
    this.tuket("ICIN", `'${degB.deger}' değişkeninden sonra 'için' kelimesi bekleniyordu.`, "Örnek: 1 .. 5 arası her i için yap");
    if (adim === null) adim = this.adimVeyaUlestirmeTuket();
    if (this.es("YAP")) this.ilerle();
    if (this.es("IKI_NOKTA")) this.ilerle();
    const govde = this.dongu();
    return D.Icin(degB.deger, baslangic, bitis, adim, govde, baslangic.satir, baslangic.sutun);
  }
  diziDongusuDeyimi(diziIfadesi) {
    this.ilerle();   // 'içinden' / 'içinde'
    if (this.es("HER") || this.kelime(this.mevcut()) === "her") this.ilerle();
    else throw this.hata(`${this.belirtecGosterimi(this.mevcut(), true)} yerine 'her' kelimesi bekleniyordu.`, this.mevcut(), "Örnek: dizi içinden her eleman için yap");
    const deg = this.donguDegiskeni("'her' kelimesinden sonra döngü değişkeni adı bekleniyordu.", "Örnek: dizi içinden her eleman için yap");
    let deg2 = null;
    if (this.es("VIRGUL")) {
      this.ilerle();
      deg2 = this.donguDegiskeni("Virgülden sonra ikinci döngü değişkeni adı bekleniyordu.", "Örnek: kovan içinden her anahtar, değer için");
      this.ucuncuAdDenetle([deg.gosterim, deg2.gosterim]);
    }
    this.tuket("ICIN", `'${(deg2 || deg).gosterim}' değişkeninden sonra 'için' kelimesi bekleniyordu.`, "Örnek: dizi içinden her eleman için yap");
    if (this.es("YAP")) this.ilerle();
    if (this.es("IKI_NOKTA")) this.ilerle();
    const govde = [deg, deg2].filter(d => d && d.cozme).map(d => d.cozme).concat(this.dongu());
    return D.Her(deg.ad, diziIfadesi, govde, deg2 ? deg2.ad : null, diziIfadesi.satir, diziIfadesi.sutun);
  }
  kezTekrarlaDeyimi(adet) {
    this.ilerle();   // 'kez'
    this.tuket("TEKRARLA", "'kez' kelimesinden sonra 'tekrarla' bekleniyordu.", "Örnek: 4 kez tekrarla:");
    if (this.es("IKI_NOKTA")) this.ilerle();
    const govde = this.dongu();
    return D.KezTekrarla(adet, govde, adet.satir, adet.sutun);
  }
  olanaKadarDeyimi(kosul) {
    this.kosuluDogrula(kosul);
    this.ilerle();   // 'olana'
    this.tuket("KADAR", "'olana' kelimesinden sonra 'kadar' bekleniyordu.", "Örnek: x == 5 olana kadar tekrarla:");
    this.tuket("TEKRARLA", "'kadar' kelimesinden sonra 'tekrarla' bekleniyordu.", "Örnek: x == 5 olana kadar tekrarla:");
    if (this.es("IKI_NOKTA")) this.ilerle();
    const govde = this.dongu();
    return D.OlanaKadar(kosul, govde, kosul.satir, kosul.sutun);
  }
  sonradanIkenDeyimi(kosul) {
    this.kosuluDogrula(kosul);
    this.ilerle();   // 'iken'
    if (this.es("YAP")) this.ilerle();
    if (this.es("IKI_NOKTA")) this.ilerle();
    const govde = this.dongu();
    return D.Iken(kosul, govde, kosul.satir, kosul.sutun);
  }
  atamaVeyaIfade() {
    const sol = this.ifadeKosulsuz();
    if (this.es("NOKTA_NOKTA")) return this.aralikDongusuDeyimi(sol);
    if (this.es("ICINDEN", "ICINDE")) return this.diziDongusuDeyimi(sol);
    if (this.es("KEZ")) return this.kezTekrarlaDeyimi(sol);
    if (this.es("OLANA")) return this.olanaKadarDeyimi(sol);
    if (this.es("IKEN")) return this.sonradanIkenDeyimi(sol);
    if (this.es("DEGERINE")) {
      this.ilerle();
      if (this.es("GORE")) { this.ilerle(); return this.secimDeyimi(sol); }
    } else if (this.es("GORE")) { this.ilerle(); return this.secimDeyimi(sol); }
    if (this.es("ISE")) return this.egerDevamAyristir(sol, sol.satir, sol.sutun);
    const m = this.mevcut();
    if (m.tur === "TANIMLAYICI" && asciiKatla(turkceKucuk(strDeger(m.deger))) === "suresince" && this.onceki().satir === m.satir) {
      return this.suresinceDeyimi(sol);
    }
    if (this.es(...ATAMA_ISLECLERI)) {
      const islecB = this.ilerle();
      if (!["DegiskenDugumu", "IndeksErisimDugumu", "NitelikErisimDugumu"].includes(sol.tur)) {
        throw this.hata("Geçersiz atama hedefi.", islecB,
          "Yalnızca bir değişkene, nesne özelliğine veya dizi/sözlük elemanına atama yapabilirsin.");
      }
      const sag = this.degerIfadesi();
      if (islecB.tur === "ATAMA") this.eklenenAlanNotEt(sol);
      return D.Atama(sol, sag, islecB.deger, islecB.satir, islecB.sutun);
    }
    const m2 = this.mevcut();
    if (m2.tur === "TANIMLAYICI" && asciiKatla(turkceKucuk(strDeger(m2.deger))) === "olmali" && this.onceki().satir === m2.satir) {   // ayristirici: 'koşul olmalı ["ileti"]'
      this.kosuluDogrula(sol);
      const bO = this.ilerle();
      let mesaj = null;
      if (!this.es("YENI_SATIR", "CIKINTI", "DOSYA_SONU") && this.mevcut().satir === bO.satir && !(this.yoksaEngeli && this.es("DEGILSE"))) {
        const bM = this.mevcut();
        mesaj = this.ifade();
        if (["SayiDugumu", "MantikDugumu", "BosDugumu"].includes(mesaj.tur)) {
          throw this.hata("`olmalı` sözcüğünden sonra hata iletisi (bir metin) yazılır.", bM, SOZLESME_IPUCU);
        }
      }
      return D.Sozlesme(sol, mesaj, bO.satir, bO.sutun);
    }
    return D.IfadeDeyimi(sol, sol.satir, sol.sutun);
  }
  secimDeyimi(hedef) {
    if (this.es("IKI_NOKTA")) this.ilerle();
    this.yeniSatirlariAtla();
    let girintili = false;
    if (this.es("GIRINTI")) { this.ilerle(); girintili = true; }
    if (!girintili && this.es("SON")) throw this.sonHatasi(this.mevcut());
    if (!girintili && !this.es("DOSYA_SONU")) {
      throw this.hata("'değerine göre' durumları girintili yazılmalı.", this.mevcut(), "Bloklar girintiyle biter; durumları 4 boşluk içeride yaz (örnek: x değerine göre / 4 boşluk içeride: 1 ise yaz(\"bir\")).");
    }
    const durumlar = [];
    let varsayilan = [];
    while (!this.es("DOSYA_SONU")) {
      this.yeniSatirlariAtla();
      if (girintili && this.es("CIKINTI")) break;
      if (this.es("GIRINTI")) throw this.girintiHatasi(null, true);
      this.durumBasiniDogrula();
      if (this.es("DEGILSE")) {
        this.ilerle();
        if (this.es("OK", "IKI_NOKTA")) this.ilerle();
        if (!this.es("YENI_SATIR")) { const t = this.deyim(); varsayilan = t ? [t] : []; this.deyimSonunuDogrula(); }
        else varsayilan = this.blok([]);
        this.yeniSatirlariAtla();
        continue;
      }
      if (this.es("DURUM")) this.ilerle();
      const dd = this.secimDeseniOku();
      if (this.es("ISE")) this.ilerle();
      if (this.es("OK", "IKI_NOKTA")) this.ilerle();
      let dg;
      if (!this.es("YENI_SATIR")) { const t = this.deyim(); dg = t ? [t] : []; this.deyimSonunuDogrula(); }
      else dg = this.blok([]);
      durumlar.push([dd, dg]);
      this.yeniSatirlariAtla();
    }
    if (girintili && this.es("CIKINTI")) this.ilerle();
    this.yeniSatirlariAtla();
    return D.Secim(hedef, durumlar, varsayilan, hedef.satir, hedef.sutun);
  }
  durumBasiniDogrula() {   // ayristirici._durum_basini_dogrula: '1 ise f(); g()'
    const o = this.onceki(), b = this.mevcut();
    if (o.tur !== "YENI_SATIR" || o.deger !== ";" || b.tur === "DEGILSE" || SATIR_BITIRENLER.includes(b.tur)) return;
    let i = this.i;
    for (; !SATIR_BITIRENLER.includes(this.b[i].tur); i++) if (["ISE", "OK", "IKI_NOKTA"].includes(this.b[i].tur)) return;
    if (this.b[Math.min(i + 1, this.b.length - 1)].tur !== "GIRINTI") {
      throw this.hata("Tek satırlık durumda yalnızca bir deyim olabilir.", b,
        "Birden çok deyimi durumun altındaki satırlara, girintiyle (4 boşluk içeride) yaz.");
    }
  }
  secimTekDesenOku() {      // tek değer ya da 'bas .. bit' kapalı aralık
    const eA = this.aralikEngeli, eK = this.kosulEngeli;
    this.aralikEngeli = true; this.kosulEngeli = true;
    try {
      const sol = this.ifade();
      if (this.es("NOKTA_NOKTA")) {
        const bNN = this.ilerle();
        const bitis = this.ifade();
        if (this.es("ADIM") || this.ulestirmeDegeriAl() !== null) {
          throw this.hata("Seçim aralığında adım belirtilemez; yalnızca 'başlangıç .. bitiş' yazılır.", this.mevcut(),
            'Örnek: 85 .. 100 ise "Pekiyi"');
        }
        return D.AralikDeseni(sol, bitis, bNN.satir, bNN.sutun);
      }
      return sol;
    } finally { this.aralikEngeli = eA; this.kosulEngeli = eK; }
  }
  durumOkunuDogrula() {   // ayristirici._durum_okunu_dogrula: '1 -> yaz(1)', '1 => yaz(1)'
    let i = this.i, oncekiDeger = false;
    for (; !["OK", "KISA_ISLEV"].includes(this.b[i].tur); i++) {
      const b = this.b[i];
      const degerMi = ["SAYI", "METIN", "DOGRU", "YANLIS", "BOS"].includes(b.tur) || this.adBelirteciMi(b);
      if ((degerMi === oncekiDeger && b.tur !== "EKSI") || !(degerMi || ["VIRGUL", "NOKTA_NOKTA", "NOKTA", "EKSI"].includes(b.tur))) return;
      oncekiDeger = degerMi;
    }
    const ok = this.b[i];
    for (let derinlik = 0; !SATIR_BITIRENLER.includes(this.b[i].tur); i++) {
      const tur = this.b[i].tur;
      derinlik += (["SOL_PARANTEZ", "SOL_KOSELI", "SOL_SUSLU"].includes(tur) ? 1 : 0) - (sahip(ACAN_AYRAC, tur) ? 1 : 0);
      if (derinlik === 0 && ["ISE", "IKI_NOKTA"].includes(tur)) return;
    }
    if (this.b[Math.min(i + 1, this.b.length - 1)].tur !== "GIRINTI") throw this.hata(`Durumdan sonra '${ok.deger}' kullanılamaz.`, ok, DURUM_IPUCU);
  }
  secimDeseniOku() {        // tekil ya da virgüllü çoklu desen ('1, 2', '1 .. 5, 10')
    this.durumOkunuDogrula();
    const ilk = this.secimTekDesenOku();
    if (!this.es("VIRGUL")) return ilk;
    const desenler = [ilk];
    while (this.es("VIRGUL")) { this.ilerle(); desenler.push(this.secimTekDesenOku()); }
    return D.CokluDesen(desenler, ilk.satir, ilk.sutun);
  }
  secimIfadesi(hedef, basSatir, basSutun) {
    const ornek = 'Örnek:\n    sonuç = puan değerine göre:\n        85 .. 100 ise "Pekiyi"\n        değilse "Diğer"';
    if (this.es("IKI_NOKTA")) this.ilerle();
    this.yeniSatirlariAtla();
    if (this.es("SON")) throw this.sonHatasi(this.mevcut());
    this.tuket("GIRINTI", "Değer üreten seçim ifadesinin durumları girintili yazılmalı.", ornek);
    const durumlar = [];
    let varsayilan = null;
    this.yeniSatirlariAtla();
    while (!this.es("CIKINTI", "DOSYA_SONU")) {
      if (varsayilan !== null) {
        throw this.hata("Değer üreten seçim ifadesinde 'değilse'/'yoksa' dalından sonra başka dal gelemez.", this.mevcut());
      }
      if (this.es("DEGILSE")) {
        this.ilerle();
        if (this.es("IKI_NOKTA")) this.ilerle();
        varsayilan = this.degerIfadesi();
      } else {
        if (this.es("DURUM")) this.ilerle();
        const desen = this.secimDeseniOku();
        let ayirici = false;
        if (this.es("ISE")) { this.ilerle(); ayirici = true; }
        if (this.es("IKI_NOKTA")) { this.ilerle(); ayirici = true; }
        if (!ayirici) {
          throw this.hata("Değer üreten seçim ifadesinde her durumdan sonra 'ise' veya ':' bekleniyordu.", this.mevcut(),
            'Örnek: 85 .. 100 ise "Pekiyi"');
        }
        durumlar.push([desen, this.degerIfadesi()]);
      }
      if (this.onceki().tur !== "CIKINTI" && !this.es("YENI_SATIR", "CIKINTI", "DOSYA_SONU")) {
        const m = this.mevcut();
        throw this.hata(`Seçim ifadesi dalından sonra yeni satır bekleniyordu, '${strDeger(m.deger)}' bulundu.`, m);
      }
      this.yeniSatirlariAtla();
      if (this.es("GIRINTI")) throw this.girintiHatasi(null);
    }
    if (this.es("CIKINTI")) this.ilerle();
    if (!durumlar.length || varsayilan === null) {
      throw this.hata("Değer üreten seçim ifadesinde en az bir durum ve sonunda 'değilse'/'yoksa' dalı bulunmalıdır.",
        { satir: basSatir, sutun: basSutun }, ornek);
    }
    return D.SecimIfadesi(hedef, durumlar, varsayilan, basSatir, basSutun);
  }
  deneDeyimi() {
    const bD = this.ilerle();
    if (this.es("IKI_NOKTA")) this.ilerle();
    this.yeniSatirlariAtla();
    const deneGovde = this.blok(["YAKALA", "AKSILIK"]);
    this.yeniSatirlariAtla();
    let hataDegiskeni = "hata", hataSatir = null, hataSutun = null;
    if (this.es("AKSILIK")) { this.ilerle(); if (this.es("OLURSA")) this.ilerle(); }
    else if (this.es("YAKALA")) this.ilerle();
    else {
      throw this.hata("`dene` bloğundan sonra `yakala` bekleniyordu.", bD,
        "Hata olunca çalışacak bloğu `dene` bloğundan hemen sonra ve onunla aynı hizada yaz: yakala hata");
    }
    if (!this.es("IKI_NOKTA", "YENI_SATIR", "DOSYA_SONU")) {
      if (this.sertKelimeMi()) this.sertKelimeHatasi(this.mevcut());
      else if (this.adMi()) { const bH = this.ilerle(); hataDegiskeni = bH.deger; hataSatir = bH.satir; hataSutun = bH.sutun; }
    }
    if (this.es("IKI_NOKTA")) this.ilerle();
    this.yeniSatirlariAtla();
    const yakalaGovde = this.blok([]);
    this.yeniSatirlariAtla();
    return D.Dene(deneGovde, hataDegiskeni, yakalaGovde, bD.satir, bD.sutun, hataSatir, hataSutun);
  }
  suresinceDeyimi(kaynak) {   // ayristirici._suresince_deyimi: '<kaynak> süresince <ad>' bloğu
    const bS = this.ilerle();
    const bA = this.adTuket("'süresince' ardından kaynak için bir değişken adı bekleniyordu.", "Örnek: Bölge() süresince b:");
    if (this.es("IKI_NOKTA")) this.ilerle();
    this.yeniSatirlariAtla();
    const govde = this.blok([]);
    this.yeniSatirlariAtla();
    return D.Suresince(kaynak, bA.deger, govde, bS.satir, bS.sutun);
  }
  kullanDeyimi() {
    const bK = this.ilerle();
    const s1 = this.sonraki(1);
    const s2 = this.sonraki(2);
    let yalnAd = false;
    if (this.adMi()) {
      if (["YENI_SATIR", "DOSYA_SONU", "OLARAK"].includes(s1.tur)) {
        yalnAd = true;
      } else if (s1.satir === bK.satir && s2.satir === bK.satir && s2.tur === "OLARAK" &&
                 (this.adMi(s1) || this.sertKelimeMi(s1))) {
        yalnAd = true;
      }
    }
    let hedef;
    if (yalnAd) {
      const bA = this.ilerle();
      hedef = D.Metin(bA.deger, bA.satir, bA.sutun);
    } else if (this.es("METIN") && s1.satir === bK.satir && s2.satir === bK.satir && s2.tur === "OLARAK") {
      hedef = this.atom();
    } else {
      hedef = this.ifade();
    }
    let takma = null;
    if (this.es("OLARAK")) {
      this.ilerle();
      takma = this.adTuket("`'olarak'` ardından geçerli bir ad alanı adı bekleniyordu.").deger;
    } else if (this.mevcut().satir === bK.satir && this.sonraki(1).satir === bK.satir && this.sonraki(1).tur === "OLARAK") {
      takma = this.adTuket("`'olarak'` öncesinde geçerli bir ad alanı adı bekleniyordu.").deger;
      this.ilerle();
    }
    return D.Kullan(hedef, takma, bK.satir, bK.sutun);
  }
  acikTanimMi() {
    const b = this.mevcut();
    if (b.tur !== "TANIMLAYICI") return false;
    if (asciiKatla(turkceKucuk(strDeger(b.deger))) !== "acik") return false;
    const s = this.sonraki(1);
    if (s.satir !== b.satir) return false;
    if (["DEGISKEN", "SABIT", "KALIP", "HUCRE"].includes(s.tur)) return true;
    if (s.tur === "ISLEV") return this.islevBasligiMi(this.i + 1);
    if (s.tur === "TANIMLAYICI" && asciiKatla(turkceKucuk(strDeger(s.deger))) === "sikisik") {
      const s2 = this.sonraki(2);
      return (s2.tur === "KALIP" || s2.tur === "HUCRE") && s2.satir === b.satir;
    }
    return false;
  }
  sikisikKalipMi() {
    const b = this.mevcut();
    if (b.tur !== "TANIMLAYICI") return false;
    if (asciiKatla(turkceKucuk(strDeger(b.deger))) !== "sikisik") return false;
    const s = this.sonraki(1);
    return (s.tur === "KALIP" || s.tur === "HUCRE") && s.satir === b.satir;
  }
  kalipParanteziHatasi(bK, adB) {   // ayristirici._kalip_parantezi_hatasi
    const bAc = this.mevcut();
    const baslik = `${strDeger(bK.deger)} ${strDeger(adB.deger)}`;
    const parcalar = [];
    let j = 1;
    while (this.sonraki(j).tur === "TANIMLAYICI") {
      parcalar.push(strDeger(this.sonraki(j).deger));
      j += 1;
      if (this.sonraki(j).tur !== "NOKTA") break;
      j += 1;
    }
    const son = parcalar[parcalar.length - 1];
    if (parcalar.length && pyBuyukHarfleBaslar(son) && ["SAG_PARANTEZ", "VIRGUL"].includes(this.sonraki(j).tur)) {
      const ust = parcalar.join(".");
      return this.hata("Petek'te kalıtım yok: bir kalıp başka bir kalıptan türetilemez.", bAc,
        `Parantezi kaldır: '${baslik}:'. ${ust} gerekiyorsa onu bir alan olarak ekle: ${turkceKucuk(son)} = ${ust}()`);
    }
    let ipucu = `Parantezi kaldır: '${baslik}:'. Alanları kalıbın içinde, her birini ayrı satırda varsayılan değeriyle yaz`;
    ipucu += (parcalar.length && !pyBuyukHarfleBaslar(parcalar[0])) ? `: ${parcalar[0]} = boş` : ".";
    return this.hata("Kalıp adından sonra parantez gelmez; alanlar kalıbın içinde yazılır.", bAc, ipucu);
  }
  // Eğitim kipinde 'kalıp Kutu[T]:' / 'işlev kimlik[T](x):' (başvuru: _egitimde_genel_tanim_hatasi)
  egitimdeGenelTanimHatasi(bAnahtar, adB, tanim) {
    const ornek = tanim === "kalıp" ? `${strDeger(bAnahtar.deger)} ${adB.deger}:` : `${strDeger(bAnahtar.deger)} ${adB.deger}(...)`;
    const ek = tanim === "kalıp" ? "alanlar her türden değeri tutabilir." : "parametreler her türden değeri alabilir.";
    return this.hata(`Tür parametreli (genel) ${tanim} yalnız sistem kipinde yazılır.`, this.mevcut(),
      `Köşeli ayraçları kaldır: '${ornek}'. Eğitim kipinde tür yazılmaz; ${ek}`);
  }
  kalipTanimi() {
    const bK = this.ilerle();
    const adB = this.adTuket(`'${strDeger(bK.deger)}' kelimesinden sonra bir kalıp/hücre adı bekleniyordu.`, "Örnek: kalıp Kovan");
    if (this.es("SOL_KOSELI")) throw this.egitimdeGenelTanimHatasi(bK, adB, "kalıp");
    if (this.es("SOL_PARANTEZ")) throw this.kalipParanteziHatasi(bK, adB);
    if (this.es("IKI_NOKTA")) this.ilerle();
    this.yeniSatirlariAtla();
    let girintili = false;
    if (this.es("GIRINTI")) { this.ilerle(); girintili = true; }
    if (!girintili && this.es("SON")) throw this.sonHatasi(this.mevcut());
    if (!girintili && !this.es("DOSYA_SONU")) {
      throw this.hata("Kalıbın alanları ve metotları girintili yazılmalı.", this.mevcut(), "Bloklar girintiyle biter; alanları ve metotları 4 boşluk içeride yaz.");
    }
    const alanlar = [], metotlar = [];
    const eskiD = this.donguDerinligi; this.donguDerinligi = 0;
    const eskiEklenen = this.eklenenAlanlar, eklenen = []; this.eklenenAlanlar = eklenen;
    try {
      while (!this.es("DOSYA_SONU")) {
        this.yeniSatirlariAtla();
        if (girintili && this.es("CIKINTI")) break;
        if (this.es("GIRINTI")) throw this.girintiHatasi(null);
        const bA = this.mevcut();
        if ((this.adMi(bA) || bA.tur === "TANIMLAYICI") && this.turAt(this.i + 1) === "IKI_NOKTA") {
          this.ilerle(); this.ilerle();   // ad ':'
          this.turIfadesi();
          let deger = null;
          if (this.es("ATAMA")) { this.ilerle(); deger = this.degerIfadesi(); }
          alanlar.push(D.DegiskenTanim(bA.deger, deger, false, bA.satir, bA.sutun));
        } else if (this.atamaHedefiMi()) {
          if (this.sertKelimeMi(bA)) this.sertKelimeHatasi(bA);
          alanlar.push(this.atamaVeyaIfade());
        } else if (this.islevTanimiMi()) {
          const m = this.islevTanimi();
          this.ikinciKurucuDenetle(metotlar, m);
          metotlar.push(m);
        } else if (this.es("DEGISKEN", "SABIT")) alanlar.push(this.degiskenTanimi());
        else if (this.es("KIR")) {
          const b = this.ilerle();
          throw this.hata("`kır` yalnızca bir döngünün içinde kullanılabilir.", b);
        } else if (this.es("DEVAM")) {
          const b = this.ilerle();
          throw this.hata("`devam` yalnızca bir döngünün içinde kullanılabilir.", b);
        } else {
          const d = this.atamaVeyaIfade();
          if (d) alanlar.push(d);
        }
        this.deyimSonunuDogrula();
        this.yeniSatirlariAtla();
      }
    } finally { this.donguDerinligi = eskiD; this.eklenenAlanlar = eskiEklenen; }
    if (girintili && this.es("CIKINTI")) this.ilerle();
    this.yeniSatirlariAtla();
    return D.KalipTanim(adB.deger, alanlar, metotlar, bK.satir, bK.sutun, eklenen);
  }
  ikinciKurucuDenetle(metotlar, m) {   // Python _ikinci_kurucu_denetle: bir kalıbın tek kurucusu olur
    if (!KURUCU_ADLARI.includes(m.ad)) return;
    for (const o of metotlar) {
      if (KURUCU_ADLARI.includes(o.ad) && o.ad !== m.ad) {
        throw this.hata(`Bir kalıbın tek kurucusu olur: '${o.ad}' ve '${m.ad}' birlikte tanımlanamaz.`, m,
          `Kurucuyu tek metotta topla: '${m.ad}' metodunun işini '${o.ad}' içine taşı ya da ona başka bir ad ver.`);
      }
    }
  }
  sonrakiAriCagrisiMi() {
    if (this.i + 1 < this.b.length) {
      const s = this.b[this.i + 1];
      if (s.tur === "BASLAT") return true;
      if (this.adMi(s) || s.tur === "ISLEV") {
        if (this.i + 2 < this.b.length) return this.b[this.i + 2].tur === "SOL_PARANTEZ";
      }
    }
    return false;
  }
  ariDeyimi() {
    const bA = this.ilerle();
    if (this.es("BASLAT")) this.ilerle();
    let cagri = this.ifade();
    let ic = cagri.tur === "EngelliCagriDugumu" ? cagri.cagri : cagri;
    if (ic.tur !== "IslevCagrisiDugumu") cagri = ic = D.Cagri(ic, [], ic.satir, ic.sutun);   // 'arı başlat f', 'arı başlat f()' demektir
    const h = ic.hedef;
    if (h.tur === "NitelikErisimDugumu" && h.nitelik === "bekle" && h.hedef.tur === "IslevCagrisiDugumu") {
      const ad = h.hedef.hedef.ad || h.hedef.hedef.nitelik || "işlev";
      throw this.hata(`Buradaki '.bekle()' arıyı değil, '${ad}(...)' çağrısının sonucunu bekler.`, h,
        `Arının sonucu için arıyı parantez içinde başlat: (arı başlat ${ad}(...)).bekle()`);
    }
    return D.AriGorev(cagri, bA.satir, bA.sutun);
  }
  satirdaBelirtecVarMi(aranan) {
    let idx = this.i, derinlik = 0;
    const kesici = ["YENI_SATIR", "DOSYA_SONU", "ISE", "IKI_NOKTA", "VE", "VEYA", "VIRGUL", "ESIT", "ESIT_DEGIL",
      "KUCUK", "KUCUK_ESIT", "BUYUK", "BUYUK_ESIT", "HER", "ICIN", "EGER",
      ...ATAMA_ISLECLERI]; // atama hedefi ('x = "a" s içinde') sağdaki 'içinde'nin öğesi sanılmasın
    while (idx < this.b.length) {
      const b = this.b[idx];
      if (b.tur === "DOSYA_SONU") break;
      if (ACICILAR.includes(b.tur)) derinlik += 1;
      else if (KAPATICILAR.includes(b.tur)) { derinlik -= 1; if (derinlik < 0) break; }
      else if (derinlik === 0) {
        if (kesici.includes(b.tur)) break;
        if (b.tur === aranan) {
          if (aranan === "ICINDE" && idx + 1 < this.b.length) {
            const s = this.b[idx + 1];
            if (s.tur === "HER" || (s.tur === "TANIMLAYICI" && this.kelime(s) === "her")) break;
          }
          return true;
        }
      }
      idx += 1;
    }
    return false;
  }
  // --- ifadeler ---
  ifade() {
    if (this.kisaIslevMi()) return this.kisaIslev();
    return this.kosulIfadesi();
  }
  kisaIslevMi() {
    if (this.adMi()) return this.turAt(this.i + 1) === "KISA_ISLEV";
    if (!this.es("SOL_PARANTEZ")) return false;
    let derinlik = 0, idx = this.i;
    while (idx < this.b.length) {
      const t = this.b[idx].tur;
      if (t === "SOL_PARANTEZ") derinlik += 1;
      else if (t === "SAG_PARANTEZ") { derinlik -= 1; if (derinlik === 0) return this.turAt(idx + 1) === "KISA_ISLEV"; }
      else if (t === "YENI_SATIR" || t === "DOSYA_SONU") return false;
      idx += 1;
    }
    return false;
  }
  parametreAdi(parametreler) {     // ayristirici._parametre_adi
    const p = this.adTuket("Parametre adı bekleniyordu.");
    if (parametreler.includes(p.deger)) {
      throw this.hata(`'${p.deger}' parametresi iki kez yazılmış.`, p, "Her parametreye ayrı bir ad ver.");
    }
    return p;
  }
  kisaIslev() {
    const ilk = this.mevcut();
    const parametreler = [];
    const varsayilanlar = {};
    let varsayilanBasladi = false;
    if (this.adMi()) parametreler.push(this.ilerle().deger);
    else {
      this.ilerle();
      while (!this.es("SAG_PARANTEZ")) {
        this.degiskenArgumanReddet();
        const p = this.parametreAdi(parametreler);
        const pAdi = p.deger;
        if (this.es("ATAMA")) { this.ilerle(); varsayilanlar[pAdi] = this.ifade(); varsayilanBasladi = true; }
        else if (varsayilanBasladi) {
          throw new PHata("SozdizimHatasi", `Varsayılan değeri olan parametrelerden sonra varsayılan değeri olmayan parametre ('${pAdi}') gelemez.`,
            { satir: p.satir, sutun: p.sutun, dosya: this.dosya, kaynak: this.kaynak,
              ipucu: "Varsayılan değeri olan parametreleri parametre listesinin sonuna yazmalısın." });
        }
        parametreler.push(pAdi);
        if (this.es("VIRGUL")) this.ilerle();
      }
      this.ilerle();
    }
    this.ilerle();   // '=>'
    const govde = this.ifade();
    return D.KisaIslev(parametreler, govde, varsayilanlar, ilk.satir, ilk.sutun);
  }
  kosulIfadesi() {
    const sol = this.boruHatti();
    if (!this.kosulEngeli && this.es("ISE") && this.onceki().satir === this.mevcut().satir) {
      const bIse = this.ilerle();
      const dogru = this.ifadeYoksasiz();
      if (!this.es("DEGILSE")) {
        throw this.hata("Değer üreten 'ise' ifadesinde 'yoksa' veya 'değilse' dalı bekleniyordu.", this.mevcut(),
          'Örnek: yaş >= 18 ise "Yetişkin" yoksa "Çocuk"');
      }
      this.ilerle();
      if (this.es("EGER")) this.ilerle();
      const yanlis = this.ifade();
      if (yanlis.tur === "KosulIfadesiDugumu") {
        return D.KosulIfadesi([[sol, dogru], ...yanlis.dallar], yanlis.varsayilan, bIse.satir, bIse.sutun);
      }
      return D.KosulIfadesi([[sol, dogru]], yanlis, bIse.satir, bIse.sutun);
    }
    return sol;
  }
  boruArgumanlariYerlestir(solDugum, argumanlar) {
    let sayi = 0;
    const yeni = [];
    for (const arg of argumanlar) {
      if (arg.tur === "DegiskenDugumu" && arg.ad === "_") {
        sayi += 1;
        if (sayi > 1) {
          throw this.hata("Boru hattı adımında en fazla bir '_' yer tutucusu kullanılabilir.", arg,
            "Değeri birden fazla kez kullanmak için kısa işlev yaz: x -> (v => topla(v, v))");
        }
        yeni.push(solDugum);
      } else if (arg.tur === "AdliArgumanDugumu" && arg.deger.tur === "DegiskenDugumu" && arg.deger.ad === "_") {
        sayi += 1;
        if (sayi > 1) {
          throw this.hata("Boru hattı adımında en fazla bir '_' yer tutucusu kullanılabilir.", arg.deger,
            "Değeri birden fazla kez kullanmak için kısa işlev yaz: x -> (v => topla(v, v))");
        }
        yeni.push(D.AdliArguman(arg.ad, solDugum, arg.satir, arg.sutun));
      } else {
        yeni.push(arg);
      }
    }
    return sayi === 0 ? [solDugum, ...argumanlar] : yeni;
  }
  boruHatti() {
    let dugum = this.yoksaIfadesi();
    while (this.es("OK", "BORU")) {
      const islecB = this.ilerle();
      const sag = this.yoksaIfadesi();
      if (sag.tur === "IslevCagrisiDugumu") {
        dugum = D.Cagri(sag.hedef, this.boruArgumanlariYerlestir(dugum, sag.argumanlar), islecB.satir, islecB.sutun);
        dugum.tur_argumanlari = sag.tur_argumanlari;
      } else if (sag.tur === "EngelliCagriDugumu" && sag.cagri.tur === "IslevCagrisiDugumu") {
        const yeniCagri = D.Cagri(sag.cagri.hedef, this.boruArgumanlariYerlestir(dugum, sag.cagri.argumanlar), islecB.satir, islecB.sutun);
        yeniCagri.tur_argumanlari = sag.cagri.tur_argumanlari;
        dugum = D.EngelliCagri(yeniCagri, sag.kosul, sag.ek, sag.satir, sag.sutun);
      } else if (sag.tur === "AkisCagriDugumu" && sag.cagri.tur === "IslevCagrisiDugumu") {
        const yeniCagri = D.Cagri(sag.cagri.hedef, this.boruArgumanlariYerlestir(dugum, sag.cagri.argumanlar), islecB.satir, islecB.sutun);
        yeniCagri.tur_argumanlari = sag.cagri.tur_argumanlari;
        dugum = D.AkisCagri(yeniCagri, sag.ek, sag.satir, sag.sutun);
      } else if (sag.tur === "ZincirCagriDugumu" && sag.cagri.tur === "IslevCagrisiDugumu") {
        const yeniCagri = D.Cagri(sag.cagri.hedef, this.boruArgumanlariYerlestir(dugum, sag.cagri.argumanlar), islecB.satir, islecB.sutun);
        yeniCagri.tur_argumanlari = sag.cagri.tur_argumanlari;
        dugum = D.ZincirCagri(yeniCagri, sag.isleyici, sag.ek, sag.satir, sag.sutun);
      } else if (sag.tur === "DegiskenDugumu" || sag.tur === "KisaIslevDugumu") {
        dugum = D.Cagri(sag, [dugum], islecB.satir, islecB.sutun);
      } else {
        throw this.hata("Akış operatörünün (->) sağ tarafında bir işlev veya işlev çağrısı bekleniyordu.", islecB,
          "Örnek: veri -> karekök() veya veri -> yaz");
      }
    }
    return dugum;
  }
  dugumMetni(d) {
    if (d === null || d === undefined) return "";
    switch (d.tur) {
      case "DegiskenDugumu": return d.ad;
      case "MetinDugumu": return `"${d.deger}"`;
      case "SayiDugumu": return strDeger(d.deger);
      case "BosDugumu": return "boş";
      case "NitelikErisimDugumu": return `${this.dugumMetni(d.hedef)}.${d.nitelik}`;
      case "IndeksErisimDugumu": return `${this.dugumMetni(d.hedef)}[${this.dugumMetni(d.indeks)}]`;
      case "IslevCagrisiDugumu": return `${this.dugumMetni(d.hedef)}()`;
      case "EngelliCagriDugumu": return `${this.dugumMetni(d.cagri)}${d.ek}(...)`;
      case "AkisCagriDugumu": return `${this.dugumMetni(d.cagri)}${d.ek}`;
      case "ZincirCagriDugumu": return `${this.dugumMetni(d.cagri)}${d.ek}(...)`;
      default: return "değer";
    }
  }
  yoksaIfadesi() {
    let dugum = this.mantiksalVeya();
    for (;;) {
      if (this.es("BOSSA")) {
        const islecB = this.ilerle();
        const sag = this.mantiksalVeya();
        dugum = D.Yoksa(dugum, sag, islecB.satir, islecB.sutun, false);
      } else if (this.mevcut().tur === "TANIMLAYICI" && asciiKatla(turkceKucuk(strDeger(this.mevcut().deger))) === "olmazsa" &&
                 (this.onceki().satir === this.mevcut().satir || this.parantezDerinligi > 0)) {
        const islecB = this.ilerle();
        if (this.es("DONDUR") && asciiKatla(turkceKucuk(strDeger(this.mevcut().deger))) === "dondur") {
          this.ilerle();
          dugum = D.Olmazsa(dugum, "dondur", null, null, islecB.satir, islecB.sutun);
        } else if (this.adMi() && this.sonraki(1).tur === "KISA_ISLEV") {
          const hataAdB = this.ilerle();
          this.ilerle(); // '=>'
          if (this.hataDondurMu()) ret("'hata döndür' (sistem kipi)");
          const sag = this.ifade();
          dugum = D.Olmazsa(dugum, "yakala", sag, hataAdB.deger, islecB.satir, islecB.sutun);
        } else {
          const sag = this.mantiksalVeya();
          dugum = D.Olmazsa(dugum, "varsayilan", sag, null, islecB.satir, islecB.sutun);
        }
      } else if (!this.yoksaEngeli && this.es("DEGILSE") && this.onceki().satir === this.mevcut().satir &&
                 turkceKucuk(strDeger(this.mevcut().deger)) === "yoksa" &&
                 !["IKI_NOKTA", "EGER", "OK", "YENI_SATIR", "DOSYA_SONU"].includes(this.sonraki(1).tur)) {
        const islecB = this.ilerle();
        const sag = this.mantiksalVeya();
        const ornek = `${this.dugumMetni(dugum)} boşsa ${this.dugumMetni(sag)}`;
        throw new PHata("SozdizimHatasi", "Boş-birleştirme için 'yoksa' kaldırıldı; bunun yerine 'boşsa' yaz.",
          { satir: islecB.satir, sutun: islecB.sutun, dosya: this.dosya, kaynak: this.kaynak, ipucu: `Örnek: ${ornek}` });
      } else break;
    }
    return dugum;
  }
  mantiksalVeya() {
    let d = this.mantiksalVe();
    while (this.es("VEYA")) { const b = this.ilerle(); const s = this.mantiksalVe(); d = D.IkiTerimli(d, b.deger, s, b.satir, b.sutun); }
    return d;
  }
  mantiksalVe() {
    let d = this.mantiksalDegil();
    while (this.es("VE")) { const b = this.ilerle(); const s = this.mantiksalDegil(); d = D.IkiTerimli(d, b.deger, s, b.satir, b.sutun); }
    return d;
  }
  mantiksalDegil() {
    if (this.es("DEGIL")) { const b = this.ilerle(); const e = this.mantiksalDegil(); return D.TekTerimli(b.deger, e, b.satir, b.sutun); }
    return this.karsilastirma();
  }
  karsilastirma() {
    let dugum = this.aralikIfadesi();
    if (this.es("ICINDE")) {
      const s = this.sonraki(1);
      if (s.tur === "HER" || (s.tur === "TANIMLAYICI" && this.kelime(s) === "her")) return dugum;
      const islecB = this.ilerle();
      const kol = this.aralikIfadesi();
      let degil = false;
      if (this.es("DEGIL")) { this.ilerle(); degil = true; }
      return D.Icinde(dugum, kol, degil, islecB.satir, islecB.sutun);
    }
    if (this.satirdaBelirtecVarMi("ICINDE")) {
      const kolB = this.mevcut();
      const kol = this.koleksiyonIfadesi();
      if (this.es("ICINDE")) {
        if (tekAralikliListeMi(kol)) {
          throw this.hata("Köşeli parantez içindeki aralık tek öğe sayılır; sayılar o öğenin içinde kalır.", kolB,
            "Aralıkta aramak için köşeli parantezi kaldır: x 1 .. 5 içinde");
        }
        const islecB = this.ilerle();
        let degil = false;
        if (this.es("DEGIL")) { this.ilerle(); degil = true; }
        return D.Icinde(dugum, kol, degil, islecB.satir, islecB.sutun);
      }
    }
    let zincir = false;
    while (this.es("ESIT", "ESIT_DEGIL", "KUCUK", "KUCUK_ESIT", "BUYUK", "BUYUK_ESIT")) {
      const b = this.ilerle();
      const s = this.aralikIfadesi();
      dugum = D.IkiTerimli(dugum, b.deger, s, b.satir, b.sutun);
      if (zincir) dugum.zincirli = true;  // a < b < c = a < b ve b < c (ayristirici ile aynı)
      zincir = true;
    }
    if (this.es("DEGIL") && this.onceki().satir === this.mevcut().satir &&
        ["değil", "degil"].includes(turkceKucuk(strDeger(this.mevcut().deger)))) {
      const bD = this.ilerle();
      dugum = D.TekTerimli("değil", dugum, bD.satir, bD.sutun);
    }
    return dugum;
  }
  aralikIfadesi() {
    let dugum = this.ekleme();
    if (!this.aralikEngeli && this.es("NOKTA_NOKTA") && !this.satirdaAralikDongusuVarMi()) {
      const bN = this.ilerle();
      const bitis = this.ekleme();
      let adim = this.adimVeyaUlestirmeTuket(() => this.ekleme());
      if (adim === null) adim = D.Sayi(1n, bN.satir, bN.sutun);
      dugum = D.Cagri(D.Degisken("aralık", bN.satir, bN.sutun), [dugum, bitis, adim], bN.satir, bN.sutun);
    }
    return dugum;
  }
  ekleme() {
    let d = this.carpma();
    while (this.es("ARTI", "EKSI")) { const b = this.ilerle(); const s = this.carpma(); d = D.IkiTerimli(d, b.deger, s, b.satir, b.sutun); }
    return d;
  }
  carpma() {
    let d = this.tekTerimli();
    while (this.es("CARPI", "BOLU", "TAM_BOLU", "MOD")) { const b = this.ilerle(); const s = this.tekTerimli(); d = D.IkiTerimli(d, b.deger, s, b.satir, b.sutun); }
    return d;
  }
  tekTerimli() {
    if (this.es("EKSI", "ARTI")) { const b = this.ilerle(); const e = this.tekTerimli(); return D.TekTerimli(b.deger, e, b.satir, b.sutun); }
    return this.usAlma();
  }
  usAlma() {
    const d = this.cagriVeIndeks();
    if (this.es("US")) { const b = this.ilerle(); const s = this.tekTerimli(); return D.IkiTerimli(d, b.deger, s, b.satir, b.sutun); }
    return d;
  }
  cagriArgumanlariOku(dugum) {
    const pB = this.ilerle();
    this.parantezDerinligi += 1;
    const e1 = this.aralikEngeli, e2 = this.kosulEngeli, e3 = this.yoksaEngeli;
    this.aralikEngeli = false; this.kosulEngeli = false; this.yoksaEngeli = false;
    const argumanlar = [];
    let adliBasladi = false;
    let sagP;
    try {
      if (!this.es("SAG_PARANTEZ")) {
        for (;;) {
          const b = this.mevcut();
          if ((this.adMi(b) || this.sertKelimeMi(b)) && this.i + 1 < this.b.length && this.b[this.i + 1].tur === "IKI_NOKTA") {
            if (this.sertKelimeMi(b) && asciiKatla(this.kelime(b)) !== "islev") this.sertKelimeHatasi(b);     // eşle(l, işlev: f)
            const adB = this.ilerle();
            this.ilerle();
            const deger = this.ifade();
            argumanlar.push(D.AdliArguman(adB.deger, deger, adB.satir, adB.sutun));
            adliBasladi = true;
          } else if ((this.adMi(b) || this.sertKelimeMi(b)) && this.i + 1 < this.b.length && this.b[this.i + 1].tur === "ATAMA") {
            ret("Adlı argümanda '=' yazımı (ipucu metni)");
          } else {
            if (adliBasladi) {
              throw this.hata("Adlı argümanlardan sonra konumsal argüman gelemez.", b,
                "Konumsal argümanları adlı argümanlardan önce yazmalısın.");
            }
            if (dugum.tur === "DegiskenDugumu" && asciiKatla(turkceKucuk(dugum.ad)) === "bayt_boyutu") ret("bayt_boyutu (sistem kipi)");
            argumanlar.push(this.ifade());
          }
          if (this.es("VIRGUL")) { this.ilerle(); if (this.es("SAG_PARANTEZ")) break; }
          else break;
        }
      }
      sagP = this.kapanisTuket("SAG_PARANTEZ", "Argüman listesini kapatmak için ')' bekleniyordu.", pB, "Argümanların arasına ',' konur.");
    } finally {
      this.parantezDerinligi -= 1;
      this.aralikEngeli = e1; this.kosulEngeli = e2; this.yoksaEngeli = e3;
    }
    const cagriDugumu = D.Cagri(dugum, argumanlar, pB.satir, pB.sutun);
    return this.engelliCagriEkiOku(cagriDugumu, sagP);
  }
  bitisikCagriSonuEki(sagP) {
    const b = this.mevcut();
    if (b.tur === "TANIMLAYICI" && TUM_CAGRI_SONU_EKLER.includes(b.deger) && b.satir === sagP.satir && b.sutun === sagP.sutun + 1) {
      return b.deger;
    }
    return null;
  }
  eskiAkisEkiEngeli(cagriDugumu, sagP) {
    // Eski ')arak' / ')erek' / ')yarak' / ')yerek' ekine hedefli hata (ayristirici._eski_akis_eki_engeli ile birebir)
    const b = this.mevcut();
    if (!(b.tur === "TANIMLAYICI" && ["arak", "erek", "yarak", "yerek"].includes(b.deger)
      && b.satir === sagP.satir && b.sutun === sagP.sutun + 1)) return;
    const hedef = cagriDugumu.hedef;
    const ad = hedef.tur === "DegiskenDugumu" ? hedef.ad : hedef.tur === "NitelikErisimDugumu" ? hedef.nitelik : null;
    const yeni = ad ? ipEkiOnerisi(ad) : null;
    const ipucu = yeni ? `'${ad}(...)${b.deger}' yerine '${ad}(...)${yeni}' yaz.`
      : "Çağrının adının son ünlüsüne göre ')ıp', ')ip', ')up' ya da ')üp' yaz; ad ünlüyle bitiyorsa başına 'y' gelir: 'ekle(x)yip', 'kur()up'.";
    throw this.hata(
      `')${b.deger}' çağrı sonu eki artık yok; yerine '-ıp' eki kullanılır (ıp/ip/up/üp, ünlüden sonra yıp/yip/yup/yüp).`,
      b,
      ipucu
    );
  }
  engelliCagriEkiOku(cagriDugumu, sagP) {
    const ekAday = this.bitisikCagriSonuEki(sagP);
    if (ekAday === null) {
      this.eskiAkisEkiEngeli(cagriDugumu, sagP);
      return cagriDugumu;
    }

    if (AKIS_EKLER.includes(ekAday)) {
      const ekB = this.ilerle();
      const ek = ekB.deger;
      const sonraki = this.mevcut();
      if (sonraki.tur === "SOL_PARANTEZ" && sonraki.satir === ekB.satir && sonraki.sutun === ekB.sutun + kp(ek).length) {
        throw this.hata(
          `')${ek}' çağrı sonu eki parantezli argüman almaz; argümanları çağrının kendi parantezi içine yaz.`,
          sonraki,
          `Örnek: liste.ekle(x)${ek} veya ekle(liste, x)${ek}`
        );
      }
      return D.AkisCagri(cagriDugumu, ek, ekB.satir, ekB.sutun);
    }

    if (ZINCIR_EKLER.includes(ekAday)) {
      const ekB = this.ilerle();
      const ek = ekB.deger;
      const solP = this.mevcut();
      if (solP.tur !== "SOL_PARANTEZ" || solP.satir !== ekB.satir || solP.sutun !== ekB.sutun + kp(ek).length) {
        throw this.hata(
          `')${ek}' çağrı sonu ekinden hemen sonra boşluksuz '(' ve işleyici ifadesi gelmelidir.`,
          ekB,
          `Örnek: kullanıcı_bul(id)${ek}(selamla)`
        );
      }
      this.ilerle();
      let isleyici, kapanisP;
      this.parantezIci(() => {
        if (this.es("SAG_PARANTEZ")) {
          throw this.hata(
            `')${ek}(...)' çağrı sonu ekinde işleyici ifadesi bekleniyordu.`,
            this.mevcut(),
            `Örnek: kullanıcı_bul(id)${ek}(selamla)`
          );
        }
        isleyici = this.ifade();
        if (this.es("VIRGUL")) {
          throw this.hata(
            `')${ek}(...)' çağrı sonu eki tek bir işleyici ifadesi alır.`,
            this.mevcut(),
            `Örnek: sayı_bul(k)${ek}(x => x * 2)`
          );
        }
        kapanisP = this.tuket(
          "SAG_PARANTEZ",
          `')${ek}(...)' çağrı sonu ekini kapatmak için ')' bekleniyordu.`,
          `Örnek: kullanıcı_bul(id)${ek}(selamla)`
        );
      });
      if (this.bitisikCagriSonuEki(kapanisP) !== null) {
        throw this.hata(
          "Aynı çağrıya birden fazla çağrı sonu eki bağlanamaz.",
          this.mevcut(),
          "Zincirleme için '->' boru hattı ya da ayrı bir çağrı kullan."
        );
      }
      return D.ZincirCagri(cagriDugumu, isleyici, ek, ekB.satir, ekB.sutun);
    }

    const ekB = this.ilerle();
    const ek = ekB.deger;
    const solP = this.mevcut();
    if (solP.tur !== "SOL_PARANTEZ" || solP.satir !== ekB.satir || solP.sutun !== ekB.sutun + 2) {
      throw this.hata(
        "Çağrı engelleme ekinden (')ma' / ')me') hemen sonra boşluksuz '(' ve koşul gelmelidir.",
        ekB,
        `Örnek: vur()${ek}(yaş < 18)`
      );
    }
    this.ilerle();
    let kosul, kapanisP;
    this.parantezIci(() => {
      if (this.es("SAG_PARANTEZ")) {
        throw this.hata(
          "Çağrı engelleme ekinde koşul ifadesi bekleniyordu.",
          this.mevcut(),
          `Örnek: vur()${ek}(yaş < 18)`
        );
      }
      kosul = this.ifade();
      if (this.es("VIRGUL")) {
        throw this.hata(
          "Çağrı engelleme eki tek bir koşul ifadesi alır.",
          this.mevcut(),
          `Birden fazla koşul için 'veya' / 've' kullanın: vur()${ek}(a veya b)`
        );
      }
      kapanisP = this.tuket(
        "SAG_PARANTEZ",
        "Çağrı engelleme koşulunu kapatmak için ')' bekleniyordu.",
        `Örnek: vur()${ek}(yaş < 18)`
      );
    });
    const ikinci = this.bitisikCagriSonuEki(kapanisP);
    if (ikinci !== null) {
      if (ikinci === "ma" || ikinci === "me") {
        throw this.hata(
          "Bir çağrıya birden fazla ')ma' / ')me' eki bağlanamaz.",
          this.mevcut(),
          "Birden çok engelleme koşulunu 'veya' ile birleştirin: vur()ma(koşul1 veya koşul2)"
        );
      }
      throw this.hata(
        "Aynı çağrıya birden fazla çağrı sonu eki bağlanamaz.",
        this.mevcut(),
        "Zincirleme için '->' boru hattı ya da ayrı bir çağrı kullan."
      );
    }
    return D.EngelliCagri(cagriDugumu, kosul, ek, ekB.satir, ekB.sutun);
  }
  kaynakArasi(b1, b2) {
    if (!this.kaynak || b1.satir !== b2.satir || !b1.satir || !b1.sutun || !b2.sutun) return null;
    const satirlar = this.kaynak.split(/\r\n|\r|\n/);
    if (b1.satir > satirlar.length) return null;
    return pyStrip(kp(satirlar[b1.satir - 1]).slice(b1.sutun - 1, b2.sutun - 1).join(""));
  }
  eskiDilimHatasi(kB) {
    const nnB = this.ilerle();   // '..'
    const e1 = this.aralikEngeli;
    const bitBasB = this.mevcut();
    if (!this.es("SAG_KOSELI", "ADIM") && this.ulestirmeDegeriAl() === null) {
      this.aralikEngeli = true;
      try { this.ifade(); } finally { this.aralikEngeli = e1; }
    }
    const bitSonB = this.mevcut();
    let adimMetni = null;
    const ulestirme = this.ulestirmeDegeriAl();
    if (this.es("ADIM")) {
      this.ilerle();
      const adimBasB = this.mevcut();
      this.aralikEngeli = true;
      try { this.ifade(); } finally { this.aralikEngeli = e1; }
      adimMetni = this.kaynakArasi(adimBasB, this.mevcut());
      if (adimMetni === null) adimMetni = "";
    } else if (ulestirme !== null) {
      this.ilerle();
      adimMetni = String(ulestirme);
    }
    const kapanisB = this.mevcut();
    let ipucu = ESKI_DILIM_GENEL_IPUCU;
    if (kapanisB.tur === "SAG_KOSELI") {
      let bas = this.kaynakArasi(kB, nnB);
      const bit = this.kaynakArasi(bitBasB, bitSonB);
      let eski = this.kaynakArasi(kB, kapanisB);
      if (bas !== null && bas.startsWith("[")) bas = pyStrip(bas.slice(1));
      if (eski !== null && eski.startsWith("[")) eski = pyStrip(eski.slice(1));
      if (bas !== null && bit !== null && eski !== null && adimMetni !== "") {
        const oneri = eskiDilimOnerisi(bas, bit, adimMetni);
        if (oneri !== null) ipucu = `'[${eski}]' yerine '${oneri}' yaz.`;
      }
    }
    throw this.hata(ESKI_DILIM_ILETISI, nnB, ipucu);
  }
  koleksiyonIfadesi() {     // ayristirici._koleksiyon_ifadesi
    const eski = this.koleksiyonDerinligi;
    this.koleksiyonDerinligi = this.parantezDerinligi;
    try { return this.aralikIfadesi(); } finally { this.koleksiyonDerinligi = eski; }
  }
  uyelikListesiMi() {       // ayristirici._uyelik_listesi_mi
    let i = this.i, derinlik = 0, virgul = false;
    for (;; i++) {
      const tur = this.b[i].tur;
      if (ACICILAR.includes(tur)) derinlik += 1;
      else if (KAPATICILAR.includes(tur)) { derinlik -= 1; if (derinlik === 0) break; }
      else if (tur === "VIRGUL" && derinlik === 1) virgul = true;
      else if (tur === "DOSYA_SONU") return false;
    }
    if (this.turAt(i + 1) !== "ICINDE" || this.koleksiyonDerinligi === this.parantezDerinligi) return false;
    const sonraki = this.b[i + 2];
    if (!UYELIK_SONU.includes(sonraki.tur) && asciiKatla(turkceKucuk(strDeger(sonraki.deger))) !== "olmali") return false;
    if (virgul || i === this.i + 1) return true;
    const b = this.mevcut(), satir = pySplitlines(this.kaynak || "")[b.satir - 1];
    return satir !== undefined && /^\s$/.test(Array.from(satir)[b.sutun - 2] || "");
  }
  cagriVeIndeks() {
    let dugum = this.atom();
    for (;;) {
      if (this.es("SOL_PARANTEZ")) dugum = this.cagriArgumanlariOku(dugum);
      else if (this.es("SOL_KOSELI")) {
        if (this.uyelikListesiMi()) return dugum;
        // Eğitim kipinde 'islevler[i](5)' her zaman indeks + çağrıdır (genel tür argümanı yalnız sistem kipinde)
        const kB = this.ilerle();
        this.parantezDerinligi += 1;
        const e1 = this.aralikEngeli, e2 = this.kosulEngeli, e3 = this.yoksaEngeli;
        this.kosulEngeli = false; this.yoksaEngeli = false;
        try {
          // Python dilimi: [baş]:[bitiş][:[adım]] — yarı açık (bitiş hariç); 'uzaklık:' yalnız sistem kipindedir.
          let baslangic = null;
          if (!this.es("IKI_NOKTA", "NOKTA_NOKTA")) {
            this.aralikEngeli = true;
            try { baslangic = this.ifade(); } finally { this.aralikEngeli = e1; }
          }
          if (this.es("NOKTA_NOKTA")) this.eskiDilimHatasi(kB);
          if (this.es("IKI_NOKTA")) {
            this.ilerle();
            let bitis = null, adim = null;
            if (!this.es("IKI_NOKTA", "SAG_KOSELI")) {
              this.aralikEngeli = true;
              try { bitis = this.ifade(); } finally { this.aralikEngeli = e1; }
            }
            if (this.es("IKI_NOKTA")) {
              this.ilerle();
              if (!this.es("SAG_KOSELI")) {
                this.aralikEngeli = true;
                try { adim = this.ifade(); } finally { this.aralikEngeli = e1; }
              }
            }
            this.tuket("SAG_KOSELI", "Dilimlemeyi kapatmak için ']' bekleniyordu.", "Örnek: dizi[0:3] veya metin[:5]");
            dugum = D.Dilim(dugum, baslangic, bitis, adim, kB.satir, kB.sutun);
            continue;
          }
          if (this.es("VIRGUL")) {
            const sol = this.soldakiTerim(this.b.indexOf(kB))[1];
            throw this.hata("İndeks erişimini kapatmak için ']' bekleniyordu.", this.mevcut(),
              this.islevAdiMi(sol) ? `İşlev çağrısı parantezle yazılır: ${sol}([...])` : COK_BOYUT_IPUCU);
          }
          this.kapanisTuket("SAG_KOSELI", "İndeks erişimini kapatmak için ']' bekleniyordu.", kB);
          dugum = D.Indeks(dugum, baslangic, kB.satir, kB.sutun);
        } finally {
          this.parantezDerinligi -= 1;
          this.aralikEngeli = e1; this.kosulEngeli = e2; this.yoksaEngeli = e3;
        }
      } else if (this.es("NOKTA")) {
        const nB = this.ilerle();
        const nitB = this.adTuket("Noktadan sonra bir özellik veya metot adı bekleniyordu.", "Örnek: kovan.bal_miktarı veya kovan.bal_ekle()");
        dugum = D.Nitelik(dugum, nitB.deger, nB.satir, nB.sutun);
      } else break;
    }
    return dugum;
  }
  parantezIci(fn) {
    this.parantezDerinligi += 1;
    const e1 = this.aralikEngeli, e2 = this.kosulEngeli, e3 = this.yoksaEngeli;
    this.aralikEngeli = false; this.kosulEngeli = false; this.yoksaEngeli = false;
    try { return fn(); }
    finally {
      this.parantezDerinligi -= 1;
      this.aralikEngeli = e1; this.kosulEngeli = e2; this.yoksaEngeli = e3;
    }
  }
  // Küme kurucunun ilk ifadeden sonraki kısmı (ayristirici._uretici_kuyrugu ile birebir); kurucu değilse null.
  // 1. [ifade her x için koleksiyon (içinde|içinden|arası)? (eğer koşul (ise)?)?]  2. [koleksiyon içindeki her x için ... ifade]
  ureticiCozmeIpucu() {   // ayristirici._uretici_cozme_ipucu
    return this.es("SOL_PARANTEZ") ? "Küme kurucuda öğe parantezle çözülmez; öğeye ad verip indeksle: [p[0] + p[1] her p için noktalar]" : null;
  }
  ureticiDegiskeni(ornek) {   // ayristirici._uretici_degiskeni
    const ad = this.adTuket("'her' kelimesinden sonra bir değişken adı bekleniyordu.", this.ureticiCozmeIpucu()).deger;
    let ad2 = null;
    if (this.es("VIRGUL")) {
      this.ilerle();
      ad2 = this.adTuket("Virgülden sonra ikinci değişken adı bekleniyordu.",
        this.ureticiCozmeIpucu() || "Örnek: [i * x her i, x için sayılar içinde]").deger;
      this.ucuncuAdDenetle();
    }
    const sonAd = ad2 || ad;
    ornek = ornek.replace(/\bx\b/g, () => sonAd);
    if (ad2) ornek = ornek.replace(`her ${ad2} için`, () => `her ${ad}, ${ad2} için`);
    this.tuket("ICIN", `'${sonAd}' değişkeninden sonra 'için' kelimesi bekleniyordu.`, `Örnek: ${ornek}`);
    this.yeniSatirlariAtla();
    return [ad, ad2];
  }
  herMi() { return this.es("HER") || (this.es("TANIMLAYICI") && this.kelime(this.mevcut()) === "her"); }
  ureticiKuyrugu(ilk, b, kapanis, kapanisKarakteri, kume) {
    const ornek = kume ? "{sayılar içindeki her x için x * 10}" : "[sayılar içindeki her x için x * 10]";
    const ornekKosul = kume ? "{sayılar içindeki her x için eğer x > 5 ise x * 10}" : "[sayılar içindeki her x için eğer x > 5 ise x * 10]";
    if (this.herMi()) {
      this.ilerle();
      const degisken = this.ureticiDegiskeni(kume ? "{x * 10 her x için sayılar içinde}" : "[x * 10 her x için sayılar içinde]");
      const kol = this.koleksiyonIfadesi();
      this.yeniSatirlariAtla();
      if (this.es("ICINDE", "ICINDEN", "ARASI")) this.ilerle();
      this.yeniSatirlariAtla();
      let kosul = null;
      if (this.es("EGER")) { this.ilerle(); kosul = this.ifadeKosulsuz(); this.kosuluDogrula(kosul); if (this.es("ISE")) this.ilerle(); }
      this.yeniSatirlariAtla();
      this.kapanisTuket(kapanis, `Küme kurucu ifadeyi kapatmak için '${kapanisKarakteri}' bekleniyordu.`, b);
      return D.ListeUretici(ilk, degisken, kol, kosul, b.satir, b.sutun, kume);
    }
    if (this.es("ICINDEN", "ICINDE", "ARASI")) {
      this.ilerle();
      this.yeniSatirlariAtla();
      if (this.herMi()) this.ilerle();
      else throw this.hata(`${this.belirtecGosterimi(this.mevcut(), true)} yerine 'her' kelimesi bekleniyordu.`, this.mevcut(),
        `Örnek: ${ornek}`);
      const degisken = this.ureticiDegiskeni(ornek);
      let kosul = null;
      if (this.es("EGER")) {
        this.ilerle();
        kosul = this.ifadeKosulsuz();
        this.kosuluDogrula(kosul);
        this.tuket("ISE", "Küme kurucuda ön koşuldan ('eğer ...') sonra 'ise' bekleniyordu.", `Örnek: ${ornekKosul}`);
      }
      this.yeniSatirlariAtla();
      const uretici = this.ifade();
      this.yeniSatirlariAtla();
      let sozlukDeger = null;
      if (kume && this.es("IKI_NOKTA")) {
        this.ilerle();
        this.yeniSatirlariAtla();
        sozlukDeger = this.ifade();
        this.yeniSatirlariAtla();
      }
      if (kosul === null && this.es("EGER")) { this.ilerle(); kosul = this.ifadeKosulsuz(); this.kosuluDogrula(kosul); if (this.es("ISE")) this.ilerle(); }
      this.yeniSatirlariAtla();
      if (sozlukDeger !== null) {
        this.kapanisTuket(kapanis, `Sözlük kurucu ifadeyi kapatmak için '${kapanisKarakteri}' bekleniyordu.`, b);
        return D.SozlukUretici(uretici, sozlukDeger, degisken, ilk, kosul, b.satir, b.sutun);
      }
      this.kapanisTuket(kapanis, `Küme kurucu ifadeyi kapatmak için '${kapanisKarakteri}' bekleniyordu.`, b);
      return D.ListeUretici(uretici, degisken, ilk, kosul, b.satir, b.sutun, kume);
    }
    return null;
  }
  atom() {
    const b = this.mevcut();
    if (this.es("SAYI")) { this.ilerle(); return D.Sayi(b.deger, b.satir, b.sutun); }
    if (this.es("METIN")) { if (b.deger.includes("{")) this.icTirnagiReddet(b); this.ilerle(); return this.bicimliMetinIsle(b.deger, b.satir, b.sutun, !!b.ucluTirnak); }
    if (this.es("DOGRU")) { this.ilerle(); return D.Mantik(true, b.satir, b.sutun); }
    if (this.es("YANLIS")) { this.ilerle(); return D.Mantik(false, b.satir, b.sutun); }
    if (this.es("BOS")) { this.ilerle(); return D.Bos(b.satir, b.sutun); }
    if (this.es("ARI") && this.sonrakiAriCagrisiMi()) return this.ariDeyimi();
    if (this.adMi(b)) { this.ilerle(); return D.Degisken(b.deger, b.satir, b.sutun); }
    if (this.sertKelimeMi(b)) this.sertKelimeHatasi(b);
    if (this.es("SOL_KOSELI")) {
      this.ilerle();
      return this.parantezIci(() => {
        const elemanlar = [];
        this.yeniSatirlariAtla();
        if (!this.es("SAG_KOSELI")) {
          const ilk = this.ifade();
          this.yeniSatirlariAtla();
          const uretici = this.ureticiKuyrugu(ilk, b, "SAG_KOSELI", "]", false);
          if (uretici) return uretici;
          elemanlar.push(ilk);
          while (this.es("VIRGUL")) {
            this.ilerle();
            this.yeniSatirlariAtla();
            if (this.es("SAG_KOSELI")) break;
            elemanlar.push(this.ifade());
            this.yeniSatirlariAtla();
          }
        }
        if (elemanlar.length === 1 && elemanlar[0].ad === "her") {
          this.tuket("SAG_KOSELI", "Listeyi kapatmak için ']' bekleniyordu.", "Küme kurucuda önce üretilecek ifade yazılır: [x * 10 her x için sayılar içinde]");
        } else this.kapanisTuket("SAG_KOSELI", "Listeyi kapatmak için ']' bekleniyordu.", b, "Öğelerin arasına ',' konur.");
        return D.Liste(elemanlar, b.satir, b.sutun);
      });
    }
    if (this.es("SOL_SUSLU")) {
      this.ilerle();
      return this.parantezIci(() => {
        const ciftler = [];
        let kumeOgeleri = null;   // {1, 2, 3}: ilk öğeden sonra ',' ya da '}' gelirse küme değişmezi (ayristirici ile aynı)
        this.yeniSatirlariAtla();
        if (!this.es("SAG_SUSLU")) {
          for (;;) {
            this.yeniSatirlariAtla();
            if (this.es("SAG_SUSLU")) break;
            const anahtar = this.ifade();
            if (kumeOgeleri === null && !ciftler.length) {
              this.yeniSatirlariAtla();
              const uretici = this.ureticiKuyrugu(anahtar, b, "SAG_SUSLU", "}", true);
              if (uretici) return uretici;
              if (this.es("VIRGUL", "SAG_SUSLU")) kumeOgeleri = [];
            }
            if (kumeOgeleri !== null) {
              if (this.es("IKI_NOKTA")) {
                throw this.hata("Küme değişmezinde ':' kullanılmaz.", this.mevcut(),
                  "Küme için yalnız değerleri yaz: {1, 2, 3}; sözlük için her eleman 'anahtar: değer' olmalı.");
              }
              kumeOgeleri.push(anahtar);
            } else {
              this.tuket("IKI_NOKTA", "Sözlük elemanında anahtar ile değer arasında ':' bekleniyordu.", 'Örnek: {"isim": "Ali", "yaş": 15}');
              const deger = this.ifade();
              this.yeniSatirlariAtla();
              if (!ciftler.length && this.herMi()) {
                this.ilerle();
                const degisken = this.ureticiDegiskeni("{x: x * 10 her x için sayılar içinde}");
                const kol = this.koleksiyonIfadesi();
                this.yeniSatirlariAtla();
                if (this.es("ICINDE", "ICINDEN", "ARASI")) this.ilerle();
                this.yeniSatirlariAtla();
                let kosul = null;
                if (this.es("EGER")) { this.ilerle(); kosul = this.ifadeKosulsuz(); this.kosuluDogrula(kosul); if (this.es("ISE")) this.ilerle(); }
                this.yeniSatirlariAtla();
                this.kapanisTuket("SAG_SUSLU", "Sözlük kurucu ifadeyi kapatmak için '}' bekleniyordu.", b);
                return D.SozlukUretici(anahtar, deger, degisken, kol, kosul, b.satir, b.sutun);
              }
              ciftler.push([anahtar, deger]);
            }
            this.yeniSatirlariAtla();
            if (this.es("VIRGUL")) { this.ilerle(); this.yeniSatirlariAtla(); if (this.es("SAG_SUSLU")) break; }
            else break;
          }
        }
        this.kapanisTuket("SAG_SUSLU", kumeOgeleri !== null ? "Kümeyi kapatmak için '}' bekleniyordu." : "Sözlüğü kapatmak için '}' bekleniyordu.",
          b, "Öğelerin arasına ',' konur.");
        if (kumeOgeleri !== null) return D.Kume(kumeOgeleri, b.satir, b.sutun);
        return D.Sozluk(ciftler, b.satir, b.sutun);
      });
    }
    if (this.es("SOL_PARANTEZ")) {
      this.ilerle();
      return this.parantezIci(() => {
        const e = this.ifade();
        this.kosuluDogrula(null);
        this.kapanisTuket("SAG_PARANTEZ", "İfadeyi kapatmak için ')' bekleniyordu.", b);
        return e;
      });
    }
    const ipucu = this.beklenmeyenIpucu(b) || "Burada bir sayı, metin, değişken veya parantezli ifade bekleniyordu.";
    throw this.hata(`Beklenmeyen ifade veya sözcük: ${this.belirtecGosterimi(b)}`, b, ipucu);
  }
  static enDisEkAyraciBul(expr) {
    let tirnak = null, kacis = false, p = 0, k = 0, s = 0, sonKolon = -1;
    const ch = kp(expr);
    for (let idx = 0; idx < ch.length; idx++) {
      const c = ch[idx];
      if (tirnak) {
        if (kacis) kacis = false;
        else if (c === "\\") kacis = true;
        else if (c === tirnak) tirnak = null;
      } else {
        if (c === '"' || c === "'") tirnak = c;
        else if (c === "(") p += 1;
        else if (c === ")") { if (p > 0) p -= 1; }
        else if (c === "[") k += 1;
        else if (c === "]") { if (k > 0) k -= 1; }
        else if (c === "{") s += 1;
        else if (c === "}") { if (s > 0) s -= 1; }
        else if (c === ":" && p === 0 && k === 0 && s === 0) sonKolon = idx;
      }
    }
    if (sonKolon !== -1) {
      const sol = pyStrip(ch.slice(0, sonKolon).join(""));
      const sag = pyStrip(ch.slice(sonKolon + 1).join(""));
      if (sol && sag && pyIsalpha(sag)) return [sol, sag];
    }
    return null;
  }
  static enDisBicimBelirteciBul(exprMetin) {
    let p = 0, k = 0, s = 0, tirnak = null, kacis = false, sonKolon = -1;
    const ch = kp(exprMetin);
    for (let idx = 0; idx < ch.length; idx++) {
      const c = ch[idx];
      if (tirnak !== null) {
        if (kacis) kacis = false;
        else if (c === "\\") kacis = true;
        else if (c === tirnak) tirnak = null;
      } else {
        if (c === '"' || c === "'") tirnak = c;
        else if (c === "(") p += 1;
        else if (c === ")") { if (p > 0) p -= 1; }
        else if (c === "[") k += 1;
        else if (c === "]") { if (k > 0) k -= 1; }
        else if (c === "{") s += 1;
        else if (c === "}") { if (s > 0) s -= 1; }
        else if (c === ":" && p === 0 && k === 0 && s === 0) sonKolon = idx;
      }
    }
    if (sonKolon === -1) return null;
    const sol = pyStrip(ch.slice(0, sonKolon).join(""));
    const sagHam = ch.slice(sonKolon + 1).join("");
    const sag = pyStrip(sagHam);
    if (!sol || !sag || sol[0] === '"' || sol[0] === "'" || pyIsalpha(sag)) return null;
    if (!/^(?:[^a-zA-Z0-9_{}\s]?[<>=^])?[+\- ]?#?0?\d*[,_]?(\.\d+)?[bcdeEfFgGnosxX%]?$/.test(sag)) return null;
    if (sagHam.startsWith(" ") && !/[.<>=^,%bcdeEfFgGnosxX]/.test(sag)) return null;
    return [sol, sag, sonKolon];
  }
  degiskenArgumanReddet() {
    const m = this.mevcut();
    if (m.tur === "CARPI" || m.tur === "US") {
      const yildiz = m.tur === "US" ? "**" : "*";
      const snr = this.sonraki(1);
      const ad = this.adMi(snr) ? strDeger(snr.deger) : "";
      const ipucu = yildiz === "*"
        ? "Birden çok değer almak için dizi parametresi kullan: işlev f(değerler) ve çağırırken f([1, 2, 3]) yaz."
        : "Adlı seçenekler için sözlük parametresi kullan: işlev f(seçenekler)";
      throw this.hata(`Petek'te değişken sayıda argüman ('${yildiz}${ad}') desteklenmiyor.`, m, ipucu);
    }
  }
  bicimliMetinIsle(metin, satir, sutun, ucluTirnak = false) {
    if (!metin.includes("{") && !metin.includes("}")) return D.Metin(kacislariCoz(metin), satir, sutun);
    const ch = kp(metin);
    const n = ch.length;
    const parcalar = [];
    let i = 0;
    let statik = "";
    while (i < n) {
      const c = ch[i];
      if ((c === "{" || c === "}") && i + 1 < n && ch[i + 1] === c) { statik += c; i += 2; continue; }
      else if (c === "{") {
        const kapat = susluBitisi(ch, i);
        if (kapat === null) { statik += c; i += 1; }
        else {
          const ham = ch.slice(i + 1, kapat).join("");
          const exprKod = pyStrip(ham);
          if (!exprKod) { statik += "{}"; i = kapat + 1; }
          else {
            if (statik) { parcalar.push(statik); statik = ""; }
            const ek = SozdizimCozumleyici.enDisEkAyraciBul(exprKod);
            const hamOnUz = kpUzunluk(ham) - kpUzunluk(pyLstrip(ham));
            const hamOn = kp(ham).slice(0, hamOnUz).join("");
            const oncekiParca = ch.slice(0, i).join("") + "{" + hamOn;
            let icSatir, basSutun;
            if (oncekiParca.includes("\n")) {
              const parcalarSatir = oncekiParca.split("\n");
              icSatir = satir + parcalarSatir.length - 1;
              basSutun = kpUzunluk(parcalarSatir[parcalarSatir.length - 1]) + 1;
            } else {
              icSatir = satir;
              basSutun = sutun + (ucluTirnak ? 3 : 1) + 1 + i + hamOnUz;
            }
            if (ek === null) {
              const bb = SozdizimCozumleyici.enDisBicimBelirteciBul(exprKod);
              if (bb !== null) {
                const [bSol, bSag, bKolon] = bb;
                const bm = /^\.(\d+)[fFgGeE]$/.exec(bSag);
                const bIpucu = bm
                  ? `Biçimlendirmek için biçimle(${bSol}, basamak: ${bm[1]}) yaz.`
                  : `Biçimlendirmek için biçimle(${bSol}, basamak: 2, genişlik: 10) kullan; ':' metin içinde yalnız Türkçe ekler içindir.`;
                throw new PHata("SozdizimHatasi",
                  `Metin içinde biçim belirteci (':${bSag}') desteklenmiyor; ':' yalnız Türkçe ekler içindir.`,
                  { satir: icSatir, sutun: basSutun + bKolon, dosya: this.dosya, kaynak: this.kaynak, ipucu: bIpucu });
              }
            }
            const hedefKod = ek !== null ? ek[0] : exprKod;
            const alt = new SozcukCozumleyici(hedefKod, this.dosya);
            let altB;
            try { altB = alt.belirtecleriAl(); }
            catch (e) {
              if (e instanceof PHata) {
                if (e.satir === 1 && e.sutun !== null) e.sutun = basSutun + e.sutun - 1;
                if (e.satir !== null) e.satir = icSatir + e.satir - 1;
                e.kaynak = this.kaynak;
              }
              throw e;
            }
            for (const t of altB) {
              if (t.satir === 1) t.sutun = basSutun + t.sutun - 1;
              t.satir = icSatir + t.satir - 1;
            }
            const altA = new SozdizimCozumleyici(altB, this.dosya, this.kaynak);
            altA.bicimliMetinIci = true;
            let dugum = altA.ifade();
            altA.yeniSatirlariAtla();
            if (!altA.es("DOSYA_SONU")) {
              const kalan = altA.mevcut();
              throw altA.hata(`Biçimli metin ifadesinde beklenmeyen belirteç: ${altA.belirtecGosterimi(kalan)}.`, kalan,
                "Düz süslü parantez yazmak istiyorsan '\\{' veya '{{' kullan.");
            }
            if (ek !== null) {
              dugum = D.Cagri(D.Degisken("ek", icSatir, basSutun), [dugum, D.Metin(ek[1], icSatir, basSutun)], icSatir, basSutun);
            }
            parcalar.push(dugum);
            i = kapat + 1;
          }
        }
      } else { statik += c; i += 1; }
    }
    if (statik) parcalar.push(statik);
    const p2 = parcalar.map(p => typeof p === "string" ? kacislariCoz(p) : p);
    if (!p2.length) return D.Metin("", satir, sutun);
    if (p2.length === 1 && typeof p2[0] === "string") return D.Metin(p2[0], satir, sutun);
    return D.BicimliMetin(p2, satir, sutun);
  }
}
function kacislariCoz(m) { return m.split("").join("{").split("").join("}"); }

// ===========================================================================
// 6. Çalışma anlamı (calisma.py) ve yardımcılar
// ===========================================================================

// --- difflib.SequenceMatcher (isjunk=None) birebir aktarımı ---
class DiziEsleyici {
  constructor(a, b) { this.a = kp(a); this.b = kp(b); this.zincirB(); this.tamB = null; }
  zincirB() {
    const b = this.b;
    this.b2j = new Map();
    b.forEach((e, i) => { if (!this.b2j.has(e)) this.b2j.set(e, []); this.b2j.get(e).push(i); });
    const n = b.length;
    if (n >= 200) {
      const ntest = Math.floor(n / 100) + 1;
      for (const [e, idx] of Array.from(this.b2j)) if (idx.length > ntest) this.b2j.delete(e);
    }
  }
  enUzunEslesme(alo, ahi, blo, bhi) {
    const a = this.a, b = this.b;
    let besti = alo, bestj = blo, bestsize = 0;
    let j2len = new Map();
    for (let i = alo; i < ahi; i++) {
      const yeni = new Map();
      for (const j of (this.b2j.get(a[i]) || [])) {
        if (j < blo) continue;
        if (j >= bhi) break;
        const k = (j2len.get(j - 1) || 0) + 1;
        yeni.set(j, k);
        if (k > bestsize) { besti = i - k + 1; bestj = j - k + 1; bestsize = k; }
      }
      j2len = yeni;
    }
    while (besti > alo && bestj > blo && a[besti - 1] === b[bestj - 1]) { besti--; bestj--; bestsize++; }
    while (besti + bestsize < ahi && bestj + bestsize < bhi && a[besti + bestsize] === b[bestj + bestsize]) bestsize++;
    return [besti, bestj, bestsize];
  }
  eslesmeToplami() {
    const kuyruk = [[0, this.a.length, 0, this.b.length]];
    let toplam = 0;
    while (kuyruk.length) {
      const [alo, ahi, blo, bhi] = kuyruk.pop();
      const [i, j, k] = this.enUzunEslesme(alo, ahi, blo, bhi);
      if (k) {
        toplam += k;
        if (alo < i && blo < j) kuyruk.push([alo, i, blo, j]);
        if (i + k < ahi && j + k < bhi) kuyruk.push([i + k, ahi, j + k, bhi]);
      }
    }
    return toplam;
  }
  oran() { const t = this.a.length + this.b.length; return t ? 2.0 * this.eslesmeToplami() / t : 1.0; }
  hizliOran() {
    if (this.tamB === null) { this.tamB = new Map(); for (const e of this.b) this.tamB.set(e, (this.tamB.get(e) || 0) + 1); }
    const avail = new Map();
    let m = 0;
    for (const e of this.a) {
      const numb = avail.has(e) ? avail.get(e) : (this.tamB.get(e) || 0);
      avail.set(e, numb - 1);
      if (numb > 0) m++;
    }
    const t = this.a.length + this.b.length;
    return t ? 2.0 * m / t : 1.0;
  }
  cokHizliOran() { const la = this.a.length, lb = this.b.length; const t = la + lb; return t ? 2.0 * Math.min(la, lb) / t : 1.0; }
}
function diffOran(a, b) { return new DiziEsleyici(a, b).oran(); }
function yakinEslesmeler(kelime, olasiliklar, n, esik) {   // difflib.get_close_matches
  const sonuc = [];
  for (const x of olasiliklar) {
    const s = new DiziEsleyici(x, kelime);
    if (s.cokHizliOran() >= esik && s.hizliOran() >= esik) {
      const r = s.oran();
      if (r >= esik) sonuc.push([r, x]);
    }
  }
  sonuc.sort((p, q) => (p[0] !== q[0]) ? (q[0] - p[0]) : -kodNoktasiKarsilastir(p[1], q[1]));
  return sonuc.slice(0, n).map(p => p[1]);
}

// --- hata.py: Türkçe kök adayları ve en yakın öneri ---
function sertlestirAdaylari(govde) {
  const a = [];
  if (kpUzunluk(govde) >= 3 && govde.endsWith("ng")) a.push(govde.slice(0, -2) + "nk");
  if (govde.endsWith("b")) a.push(govde.slice(0, -1) + "p");
  else if (govde.endsWith("c")) a.push(govde.slice(0, -1) + "ç");
  else if (govde.endsWith("d")) a.push(govde.slice(0, -1) + "t");
  else if (govde.endsWith("ğ")) a.push(govde.slice(0, -1) + "k");
  else if (govde.endsWith("g")) a.push(govde.slice(0, -1) + "k");
  return a;
}
function turkceKokAdaylari(kelime) {
  if (typeof kelime !== "string") return [];
  const k = turkceKucuk(pyStrip(kelime));
  if (!k) return [];
  const adaylar = [], gorulen = new Set();
  const ekle = s => { if (kpUzunluk(s) >= 2 && !gorulen.has(s)) { gorulen.add(s); adaylar.push(s); } };
  ekle(k);
  for (const ek of VERI.cekim_ekleri) {
    if (k.endsWith(ek)) {
      const govde = k.slice(0, k.length - ek.length);
      if (kpUzunluk(govde) >= 2) { ekle(govde); for (const s of sertlestirAdaylari(govde)) ekle(s); }
    }
  }
  return adaylar;
}
function puanBuyukMu(p, q) {
  for (let i = 0; i < p.length; i++) { if (p[i] !== q[i]) return p[i] > q[i]; }
  return false;
}
const TURKCE_HARF_RE = /[çğıöşüÇĞİÖŞÜ]/;
function asilYazimlar(adaylar) {   // hata._asil_yazimlar: Türkçe harfli yazımı olan adın harfsiz eşi ('cikar') atılır
  adaylar = adaylar.filter(a => !(typeof a === "string" && /^_öğe_\d+_\d+$/.test(a)));   // belirtec.gizli_ad_mi
  const katlilar = new Set();
  for (const a of adaylar) if (typeof a === "string" && TURKCE_HARF_RE.test(a)) katlilar.add(asciiKatla(a));
  return adaylar.filter(a => !(typeof a === "string" && !TURKCE_HARF_RE.test(a) && katlilar.has(asciiKatla(a))));
}
function enYakinAday(aranan, adaylar) {   // hata.en_yakin_aday
  if (!aranan || !adaylar || !adaylar.length) return null;
  adaylar = asilYazimlar(adaylar);
  const arananK = turkceKucuk(aranan), arananA = asciiKatla(aranan);
  const kokTr = new Set(turkceKokAdaylari(arananK));
  const kokAscii = new Set([...Array.from(kokTr, asciiKatla), ...turkceKokAdaylari(arananA)]);
  let enIyi = null, enIyiPuan = null;
  for (const aday of adaylar) {
    if (typeof aday !== "string" || !aday) continue;
    const adayK = turkceKucuk(aday), adayA = asciiKatla(aday);
    const aTr = new Set(turkceKokAdaylari(adayK));
    const aAscii = new Set([...Array.from(aTr, asciiKatla), ...turkceKokAdaylari(adayA)]);
    const ortakTr = [...kokTr].filter(x => aTr.has(x));
    const ortakAscii = [...kokAscii].filter(x => aAscii.has(x));
    if (ortakTr.length || ortakAscii.length) {
      const tum = new Set([...ortakTr, ...ortakAscii]);
      let maks = 0; for (const x of tum) maks = Math.max(maks, kpUzunluk(x));
      const dogrudan = kokTr.has(adayK) || kokAscii.has(adayA);
      const puan = [maks, dogrudan ? 1 : 0, ortakTr.length ? 1 : 0, diffOran(arananK, adayK), diffOran(arananA, adayA)];
      if (enIyiPuan === null || puanBuyukMu(puan, enIyiPuan) ||   // eşit puanda büyük ad kazanır
          (!puanBuyukMu(enIyiPuan, puan) && kodNoktasiKarsilastir(aday, enIyi) > 0)) { enIyiPuan = puan; enIyi = aday; }
    }
  }
  if (enIyi !== null) return enIyi;
  // Yazım hatası: benzerlik yazıldığı gibi ve Türkçe harfler katlanarak ölçülür; eşit puanda büyük ad kazanır
  let enIyiOran = 0, enIyiAd = null;
  for (const aday of adaylar) {
    if (typeof aday !== "string" || !aday) continue;
    const oran = Math.max(diffOran(aday, aranan), diffOran(asciiKatla(aday), arananA));
    if (oran >= 0.7 && (enIyiAd === null || oran > enIyiOran || (oran === enIyiOran && kodNoktasiKarsilastir(aday, enIyiAd) > 0))) {
      enIyiOran = oran; enIyiAd = aday;
    }
  }
  return enIyiAd;
}
function enYakinOner(aranan, adaylar) {   // hata.en_yakin_oner
  const aday = enYakinAday(aranan, adaylar);
  return aday === null ? null : `'${aranan}' tanımlı değil. ${oneriCumlesi(aday)}`;
}
function oneriCumlesi(aday) { return `Bunu mu demek istedin: '${aday}'?`; }   // hata.oneri_cumlesi
const DIL_SABITLERI_ONERI = ["doğru", "yanlış", "boş"];   // calisma.DIL_SABITLERI_ONERI: yalnız değer konumunda aday
function olusmamisAlanIpucu(ad) {   // calisma.olusmamis_alan_ipucu
  return `'${ad}' alanı burada henüz oluşmadı: alan, başlangıç değeri verildiği satırda oluşur (${ad} = ...).`;
}
function kalipUyesiIpucu(ad, alanlar, metotlar, alanBaslangici) {   // calisma.kalip_uyesi_ipucu
  if (metotlar.has(ad)) return `'${ad}' bu kalıbın metodu; ${alanBaslangici ? "" : "metot içinde "}'bu.${ad}(...)' diye çağrılır.`;
  if (alanlar.includes(ad)) return alanBaslangici ? olusmamisAlanIpucu(ad) : `'${ad}' bu kalıbın alanı; metot içinde 'bu.${ad}' diye yazılır.`;
  return null;
}
function ozelAdIpucu(ad, cagriMi) {   // calisma.ozel_ad_ipucu
  if (["yeni", "new"].includes(turkceKucuk(ad)) && !cagriMi) {
    return `Nesne oluştururken '${ad}' yazılmaz: kalıbı işlev gibi çağırmak yeter, örneğin k = Kişi().`;
  }
  if (ad === "bu" || ad === "kendisi") return `'${ad}', kalıbın metotlarında nesnenin kendisini gösterir; kalıbın dışında tanımlı değildir.`;
  return null;
}
function ingilizceIpucu(ad, cagriMi) {   // calisma.ingilizce_ipucu
  const k = turkceKucuk(ad), a = asciiKatla(k);
  if (sahip(VERI.ingilizce_sozluk, k)) return `Petek'te \`${k}\` yerine \`${VERI.ingilizce_sozluk[k]}\` kullanılır.`;
  return cagriMi && sahip(VERI.ingilizce_cagrilar, a) ? `Petek'te \`${ad}\` yerine \`${VERI.ingilizce_cagrilar[a]}\` kullanılır.` : null;
}
const NOKTA_ERISIMI_IPUCU = "Nokta erişimi yalnızca kalıp alanları, metotlar ve modüller içindir.";
const NOKTA_CAGRISI_IPUCU = "Nokta çağrısı yalnızca kalıp metotları ve tanımlı işlevler içindir: 'x.f(a)', 'f(x, a)' demektir.";
const SOZLUK_NOKTA_CAGRISI_IPUCU = "Sözlükte nokta çağrısı yalnızca yerleşik veya tanımlı işlevler (UFCS) içindir.";
function noktaIpucu(ad, islevler, kaliplar, cagriMi, sozlukMu, degiskenMi) {   // calisma.nokta_ipucu
  const genel = !cagriMi ? NOKTA_ERISIMI_IPUCU : sozlukMu ? SOZLUK_NOKTA_CAGRISI_IPUCU : NOKTA_CAGRISI_IPUCU;
  const kucuk = asciiKatla(turkceKucuk(ad));
  const karsilik = (sahip(VERI.ingilizce_sozluk, kucuk) && VERI.ingilizce_sozluk[kucuk]) ||
    (sahip(VERI.ingilizce_cagrilar, kucuk) && VERI.ingilizce_cagrilar[kucuk]) || null;
  let oneri = null;
  if (!cagriMi && islevler.has(ad)) {
    oneri = `'${ad}' bir işlev: noktadan sonra parantezle çağrılır, '.${ad}()'.`;
  } else if (kaliplar.size) {
    const k = Array.from(kaliplar, x => `'${x}'`).sort(kodNoktasiKarsilastir), uye = cagriMi ? "metodu" : "alanı";
    oneri = k.length === 1 ? `'${ad}', ${k[0]} kalıbının ${uye}: noktadan önce bu kalıptan bir nesne olmalı.` :
      `'${ad}', ${k.slice(0, -1).join(", ")} ve ${k[k.length - 1]} kalıplarının ${uye}: noktadan önce bu kalıplardan bir nesne olmalı.`;
  } else if (degiskenMi) {
    if (cagriMi && islevDegilIpucu(ad) !== islevDegilIpucu(null)) oneri = islevDegilIpucu(ad);
  } else if (karsilik !== null && (islevler.has(karsilik) || karsilik.includes("("))) {
    oneri = `Petek'te \`${ad}\` yerine \`${karsilik}${cagriMi || karsilik.includes("(") ? "" : "()"}\` kullanılır.`;
  } else if (cagriMi) {
    oneri = enYakinOner(ad, Array.from(islevler).sort(kodNoktasiKarsilastir));
  }
  return oneri === null ? genel : sozlukMu ? `${oneri} ${genel}` : oneri;
}
function modulDisiIpucu(ad) {   // calisma.modul_disi_ipucu
  return `'${ad}' modülün dışında tanımlı: başına modülün adını yazma, ${ad}(...).`;
}
function noktaHatasiIpucu(ad, alici, gorunen, cagriMi) {   // calisma.nokta_hatasi_ipucu
  const sozlukMu = alici instanceof Sozluk;
  if (sozlukMu && alici.var(ad)) return cagriMi ? SOZLUK_NOKTA_CAGRISI_IPUCU : NOKTA_ERISIMI_IPUCU;
  const islevler = new Set(), kaliplar = new Set();
  for (const [a, v] of gorunen) {
    if (cagrilabilirMi(v)) islevler.add(a);
    if (v instanceof KalipNesnesi && (cagriMi ? v.metotlar.has(ad) : v.alanAdlari.includes(ad) || v.eklenenAlanlar.includes(ad))) kaliplar.add(v.ad);
  }
  return noktaIpucu(ad, islevler, kaliplar, cagriMi, sozlukMu, gorunen.has(ad));
}
function tanimsizAdHatasi(ad, adaylar, satir, sutun, dosya, kaynak, cagriMi, uyeIpucu) {
  const k = turkceKucuk(ad), a = asciiKatla(k);
  const o = { satir: satir ? satir : null, sutun: sutun ? sutun : null, dosya, kaynak };
  if (k === "eklen") {
    return czh("'eklen' işlevi 0.7.0 sürümünde kaldırıldı.", {
      ...o,
      ipucu: "Liste değil eleman eklenir ('liste eklendi' denmez). Yerinde eklemek için 'ekle(l, x)' ya da 'l.ekle(x)', yeni kopya için 'ekli(l, x)' yaz.",
    });
  }
  if (VERI.yasak_sistem_donusumleri.includes(k) || VERI.yasak_sistem_donusumleri.includes(a)) {
    return czh(`'${ad}' dönüşümü yalnızca sistem kipinde var.`, { ...o, ipucu: "Dosyanın başına '# kip: sistem' yaz." });
  }
  if (VERI.sistem_sar_doy.includes(k) || VERI.sistem_sar_doy.includes(a)) {
    return czh(`'${ad}' işlevi yalnızca sistem kipinde var.`, { ...o, ipucu: "Dosyanın başına '# kip: sistem' yaz." });
  }
  let ipucu = uyeIpucu || ozelAdIpucu(ad, cagriMi) || ingilizceIpucu(ad, cagriMi);
  if (!ipucu) {
    if (adaylar && adaylar.length) {
      const tum = cagriMi ? adaylar : adaylar.concat(DIL_SABITLERI_ONERI.filter(s => !adaylar.includes(s)));
      ipucu = enYakinOner(ad, tum);
    }
    if (!ipucu && !cagriMi) ipucu = `Bunu metin olarak yazmak istediysen tırnak içine al: "${ad}"`;
  }
  return czh(`'${ad}' adında bir değişken veya işlev tanımlanmamış.`, { ...o, ipucu });
}

// --- Ortam (kapsam) ---
class Ortam {
  constructor(ebeveyn, yerelAtama) {
    this.d = new Map(); this.sabitler = new Set(); this.ebeveyn = ebeveyn || null; this.yerelAtama = !!yerelAtama;
    this.yerlesikler = null;   // kök ortamda yerleşik adların ilk değerleri
  }
  yerlesikleriBelirle() { this.yerlesikler = new Map(this.d); }
  yerlesikMi(ad) { return this.yerlesikler !== null && this.yerlesikler.has(ad) && this.d.get(ad) === this.yerlesikler.get(ad); }
  tanimla(ad, deger, sabit, y, satir, sutun) {
    if (this.sabitler.has(ad)) {
      throw czh(`'${ad}' bir sabittir, değeri sonradan değiştirilemez.`,
        { satir: satir !== undefined ? satir : null, sutun: sutun !== undefined ? sutun : null,
          dosya: y ? y.dosya : "<kod>", kaynak: y ? y.kaynak : null,
          ipucu: VERI.sabit_ipucu });
    }
    this.d.set(ad, deger);
    if (sabit) this.sabitler.add(ad);
  }
  ata(ad, deger, y, satir, sutun) {
    const sabitHata = () => czh(`'${ad}' bir sabittir, değeri sonradan değiştirilemez.`,
      { satir, sutun, dosya: y.dosya, kaynak: y.kaynak, ipucu: VERI.sabit_ipucu });
    if (this.sabitler.has(ad)) throw sabitHata();
    if (this.yerelAtama || this.d.has(ad)) { this.d.set(ad, deger); return; }
    let m = this.ebeveyn;
    while (m) {
      if (m.sabitler.has(ad)) throw sabitHata();
      if (m.d.has(ad)) {
        if (m.yerlesikMi(ad)) break;   // yerleşik ad dıştaki değişken sayılmaz
        m.d.set(ad, deger); return;
      }
      m = m.ebeveyn;
    }
    this.d.set(ad, deger);
  }
  getir(ad, y, satir, sutun, cagriMi) {
    let m = this;
    while (m) { if (m.d.has(ad)) return m.d.get(ad); m = m.ebeveyn; }
    throw tanimsizAdHatasi(ad, this.tumAdlar(), satir, sutun, y.dosya, y.kaynak, cagriMi, this.uyeIpucu(ad));
  }
  uyeIpucu(ad) {   // yorumlayici.Ortam._uye_ipucu
    let m = this;
    while (m && !m.d.has("bu")) m = m.ebeveyn;
    const kalip = m && m.d.get("bu") instanceof OrnekNesnesi ? m.d.get("bu").kalip : null;
    return kalip && kalipUyesiIpucu(ad, m.yerelAtama ? kalip.alanAdlari : kalip.alanAdlari.concat(kalip.eklenenAlanlar), kalip.metotlar, m.yerelAtama);
  }
  bul(ad) {
    let m = this;
    while (m) { if (m.d.has(ad)) return { var: true, deger: m.d.get(ad) }; m = m.ebeveyn; }
    return { var: false, deger: undefined };
  }
  gorunenDegerler() {   // yorumlayici.Ortam.gorunen_degerler
    const s = new Map();
    let m = this;
    while (m) { for (const [k, v] of m.d) if (!s.has(k)) s.set(k, v); m = m.ebeveyn; }
    return s;
  }
  tumAdlar() {
    const s = new Set();
    let m = this;
    while (m) { for (const k of m.d.keys()) s.add(k); m = m.ebeveyn; }
    return Array.from(s);
  }
}

// 'yakala h' ve 'süresince k' bloklarının kapsamı (yorumlayici.YakalaOrtami ile birebir): yalnız o değişkeni tutar (bloğa yerel;
// dıştaki aynı adlı değişkene dokunmaz). Başka adların tanımı ve ataması bir üst kapsamın kuralıyla yapılır.
class YakalaOrtami extends Ortam {
  constructor(ebeveyn, ad, deger) { super(ebeveyn, false); this.gecirgen = true; this.d.set(ad, deger); }
  tanimla(ad, deger, sabit, y, satir, sutun) {
    if (this.d.has(ad)) return super.tanimla(ad, deger, sabit, y, satir, sutun);
    return this.ebeveyn.tanimla(ad, deger, sabit, y, satir, sutun);
  }
  ata(ad, deger, y, satir, sutun) {
    if (this.d.has(ad)) return super.ata(ad, deger, y, satir, sutun);
    return this.ebeveyn.ata(ad, deger, y, satir, sutun);
  }
}

// --- Değerin metne dönüşümü (calisma.metne / deger_temsil) ---
let metneDerinlik = 0;
function listeCarpimiIpucu(sol, sag) {   // calisma.liste_carpimi_ipucu ile birebir
  if (Array.isArray(sag) && !Array.isArray(sol)) [sol, sag] = [sag, sol];
  if (!Array.isArray(sol) || Array.isArray(sag) || typeof sag === "string" || sag instanceof Sozluk || typeof sag === "boolean") return null;
  const adet = tamsayiyaDonustur(sag);
  let ornek;
  if (sol.length === 1 && adet !== null) {
    const r = metne([sol[0]]);
    ornek = `[${r.slice(1, -1)} her i için 1 .. ${adet} içinde]`;
  } else ornek = "[0 her i için 1 .. 3 içinde]";
  return `Petek'te liste çarpımı yoktur. Aynı değerle dolu liste için küme kurucu kullan: ${ornek} (her eleman ayrı üretilir); listeleri art arda eklemek için '+' kullan.`;
}
function nitelikBulunamadiIpucu(ad, mevcut) {   // calisma.nitelik_bulunamadi_ipucu
  const ipucu = `Mevcut özellikler: ${metne(mevcut)}`;
  const oneri = enYakinAday(ad, mevcut);
  return oneri === null ? ipucu : `${oneriCumlesi(oneri)} ${ipucu}`;
}
function metne(v) {
  if (v === true) return "doğru";
  if (v === false) return "yanlış";
  if (v === null) return "boş";
  if (typeof v === "string") return v;
  if (typeof v === "bigint" || v instanceof Ondalik) return sayiMetni(v);
  if (v instanceof Kesir) return v.q === 1n ? v.p.toString() : `${v.p}/${v.q}`;
  if (yapiMi(v)) {
    if (metneDerinlik >= 100) throw COK_DERIN;
    metneDerinlik++;
    try {
      if (Array.isArray(v)) return "[" + v.map(temsil).join(", ") + "]";
      if (v instanceof Sozluk) return "{" + Array.from(v.m.values(), ([k, x]) => `${temsil(k)}: ${temsil(x)}`).join(", ") + "}";
      return `${v.kalip.ad}(${Array.from(v.nitelikler, ([k, x]) => `${k}=${temsil(x)}`).join(", ")})`;
    } catch (e) {
      if (e !== COK_DERIN || metneDerinlik > 1) throw e;
    } finally { metneDerinlik--; }
    return new DonguluYazici().yaz(v);
  }
  if (v instanceof Kume) return v.boyut ? "{" + v.ogeler().map(temsil).join(", ") + "}" : "küme()";
  if (v instanceof YerlesikIslev) return "<yerleşik işlev>";
  if (v instanceof KullaniciIslevi) return `<işlev ${v.ad}(${v.parametreler.join(", ")})>`;
  if (v instanceof KalipNesnesi) return `<kalıp ${v.ad}>`;
  if (v instanceof BagliMetot) return `<bağlı metot ${v.islev.ad}>`;
  if (v instanceof AriGorevi) return `<Arı ${v.ad} [tamamlandı]>`;
  if (v instanceof PetekKuyrugu) return `<Petek kuyruğu göz_sayısı=${v.q.length}>`;
  ret("Bu değerin metne dönüşümü desteklenmiyor");
}
class DonguluYazici {   // calisma._DonguluYazici: birbirini gösteren yapılar; kısaltma kuralları orada
  constructor() { this.yol = new Map(); this.nesne = 0; this.kisalan = new Set(); this.nesneKisa = 0; this.kapKisa = 0; this.derinlik = 0; }
  yaz(v) {
    if (!yapiMi(v)) return temsil(v);
    const kap = !(v instanceof OrnekNesnesi), onceki = this.yol.get(v);
    if (this.kisalan.has(v) || onceki !== undefined && (!kap || onceki === this.nesne)) {
      if (kap) this.kapKisa++;
      this.nesneKisa++;
      return this.kisa(v);
    }
    if (++this.derinlik > 1000) ret("Çok derin iç içe yapı yazdırma");
    const n = kap ? this.kapKisa : this.nesneKisa;
    this.yol.set(v, this.nesne);
    let sonuc;
    if (Array.isArray(v)) sonuc = "[" + v.map(x => this.yaz(x)).join(", ") + "]";
    else if (kap) sonuc = "{" + Array.from(v.m.values(), ([k, x]) => `${temsil(k)}: ${this.yaz(x)}`).join(", ") + "}";
    else {
      this.nesne++;
      sonuc = `${v.kalip.ad}(${Array.from(v.nitelikler, ([k, x]) => `${k}=${this.yaz(x)}`).join(", ")})`;
      this.nesne--;
    }
    if (onceki === undefined) this.yol.delete(v); else this.yol.set(v, onceki);
    if (n !== (kap ? this.kapKisa : this.nesneKisa)) this.kisalan.add(v);
    this.derinlik--;
    return sonuc;
  }
  kisa(v) {
    if (Array.isArray(v)) return "[...]";
    const sozlukMu = v instanceof Sozluk;
    for (const [k, x] of sozlukMu ? v.m.values() : v.nitelikler) {
      if (typeof x === "string" || typeof x === "bigint" || x instanceof Ondalik || x instanceof Kesir) {
        return sozlukMu ? `{${temsil(k)}: ${temsil(x)}, ...}` : `${v.kalip.ad}(${k}=${temsil(x)}, ...)`;
      }
    }
    return sozlukMu ? "{...}" : `${v.kalip.ad}(...)`;
  }
}
function temsil(v) {
  if (typeof v === "string") {
    return '"' + v.split("\\").join("\\\\").split('"').join('\\"').split("\n").join("\\n").split("\t").join("\\t") + '"';
  }
  return metne(v);
}
function pyStr(v) {           // Python str() (hata iletilerindeki f-string'ler için)
  if (typeof v === "string") return v;
  if (typeof v === "bigint") return tamMetni(v);
  if (v instanceof Ondalik) return ondalikStr(v);
  if (v === true) return "True";
  if (v === false) return "False";
  if (v === null) return "None";
  ret("Bu değerin Python gösterimi desteklenmiyor");
}
function pyRepr(v) {
  if (typeof v === "string") return pyMetinRepr(v);
  if (v instanceof Ondalik) return `Decimal('${ondalikStr(v)}')`;
  return pyStr(v);
}
function pyListeRepr(liste) { return "[" + liste.map(pyRepr).join(", ") + "]"; }

function kopya(v) {           // yerlesik.yerlesik_kopya: aynı nesne bir kez kopyalanır (ortak ve kendini içeren yapılar korunur)
  const yeniler = new Map(), sira = [];
  const al = x => {
    if (x === null || typeof x !== "object" || x instanceof Ondalik || x instanceof Kesir || cagrilabilirMi(x)) return x;
    if (x instanceof AriGorevi || x instanceof PetekKuyrugu) return x;   // kopya aynı arıyı, aynı kuyruğu gösterir
    let y = yeniler.get(x);
    if (y === undefined) {
      if (x instanceof OrnekNesnesi) y = new OrnekNesnesi(x.kalip);
      else if (Array.isArray(x)) y = [];
      else if (x instanceof Sozluk) y = new Sozluk(false);
      else if (x instanceof Kume) y = new Kume();
      else ret("Bu değerin derin kopyası çevrimdışı motorda desteklenmiyor");
      yeniler.set(x, y);
      sira.push(x);
    }
    return y;
  };
  const sonuc = al(v);
  while (sira.length) {   // özyineleme yok: uzun zincirler de kopyalanır
    const x = sira.pop(), y = yeniler.get(x);
    if (x instanceof OrnekNesnesi) for (const [k, d] of x.nitelikler) y.nitelikler.set(k, al(d));
    else if (Array.isArray(x)) for (const d of x) y.push(al(d));
    else if (x instanceof Sozluk) for (const [k, d] of x.m.values()) y.koy(k, al(d));
    else for (const [k, d] of x.m) y.m.set(k, d);
  }
  return sonuc;
}

// --- İşleçler (calisma.islem / tekli / icinde) ---
function islenenIpucu(degerler, ipucu) {   // calisma.tur_ipucu
  const adlar = degerler.map(turAdi), ip = VERI.islem_ipuclari;
  if (adlar.includes("işlev")) return { ipucu: ip.islev };
  if (adlar.includes("boş")) return { ipucu: ip.bos };
  if (!ipucu && adlar.includes("metin") && adlar.every(a => a === "metin" || a === "sayı" || a === "kesir")) return { ipucu: ip.sayiya };
  return ipucu ? { ipucu } : undefined;
}
function sayiBeklenir(mesaj, ...degerler) {   // calisma.sayi_beklenir
  return czh(mesaj, islenenIpucu(degerler));
}
function sayiMiKontrol(sol, sag, islec) {
  if (!sayiMi(sol) || !sayiMi(sag)) {
    throw czh(`'${islec}' işlemi yalnızca sayılar arasında yapılabilir ('${turAdi(sol)}' ve '${turAdi(sag)}' verildi).`,
      (sol instanceof Kume && sag instanceof Kume) ? { ipucu: KUME_ISLEM_IPUCU } : islenenIpucu([sol, sag]));
  }
}
function sifirMi(v) { return sayiMi(v) && sayiKarsilastir(v, 0n) === 0; }
function pyTamBol(a, b) { const q = a / b; return ((a % b !== 0n) && ((a < 0n) !== (b < 0n))) ? q - 1n : q; }
function pyMod(a, b) { const r = a % b; return (r !== 0n && ((r < 0n) !== (b < 0n))) ? r + b : r; }
function ondalikSonucTamsa(o) { return ondalikTamMi(o) ? ondalikKesik(o) : o; }
function metinTekrarla(s, n) {
  if (n <= 0n) return "";
  if (BigInt(s.length) * n > 1000000n) ret("Çok uzun metin tekrarı");
  return s.repeat(Number(n));
}
function usSiniriniDenetle(taban, us) {   // calisma.us_sinirini_denetle
  if (taban < 0n) taban = -taban;
  if (us <= 64n || taban < 2n) return;
  const ikilik = taban.toString(16), bas = ikilik.slice(0, 13);
  const ikili = us < 10n ** 15n ? (Math.log2(Number("0x" + bas)) + 4 * (ikilik.length - bas.length)) * Number(us) : Infinity;
  if (ikili <= 2 ** 28) return;
  const basamak = ikili * Math.log10(2);
  let uzunluk = "trilyonlarca";
  for (const [sinir, birim] of [[1e9, "milyon"], [1e12, "milyar"], [1e15, "trilyon"]]) {
    if (basamak < sinir) { uzunluk = `yaklaşık ${Math.trunc(basamak / (sinir / 1000))} ${birim}`; break; }
  }
  throw czh(`Üs almanın sonucu çok büyük: ${uzunluk} basamaklı bir sayı.`,
    { ipucu: "Art arda üs almada önce sağdaki hesaplanır: a ** b ** c, a ** (b ** c) demektir." });
}
function tamUs(a, b) {        // int ** int (b >= 0), tam
  if (a === 0n || a === 1n) return b === 0n ? 1n : a;
  if (a === -1n) return (b % 2n === 0n) ? 1n : -1n;
  usSiniriniDenetle(a, b);
  const tahmin = Number(b) * Math.log10(Math.abs(Number(a)) || 1);
  if (b > 100000n || tahmin > 20000) ret("Çok büyük üs");
  return a ** b;
}
// Üs alma yorumlayıcının ondalık kitaplığıyla (libmpdec) aynı yolu izler, ara sonuçları da onun yuvarladığı basamağa
// yuvarlar: tam üste birkaç basamak fazlasıyla art arda kare alınır, kesirli üste e ** (b * ln a) hesaplanır.
function _haneyeYuvarla(o, hane) {   // en çok hane basamak, eşitlikte çifte
  let at = basamak(o.k) - hane;
  if (at <= 0) return o;
  const b = onK(at), r = o.k % b, yari = b / 2n;
  let q = o.k / b;
  if (r > yari || (r === yari && (q & 1n))) q += 1n;
  if (q === onK(hane)) { q /= 10n; at += 1; }
  return new Ondalik(o.isaret, q, o.us + at);
}
function _usTasmasi() { return czh("Sayı sınırı aşıldı (sonuç sonsuz veya tanımsız)."); }
function _tamUslu(a, n, hane) {   // |a| ** n
  let t = new Ondalik(0, a.k, a.us);
  if (n < 0n) {   // tabanın tersi alınır; bölme kesinse sonucun üssü elden geldiğince -a.us'tur
    n = -n; hane += 1;
    const kayma = basamak(a.k) + hane, pay = onK(kayma);
    let q = pay / a.k, us = -a.us - kayma;
    if (pay % a.k !== 0n) { if (q % 5n === 0n) q += 1n; }
    else while (us < -a.us && q % 10n === 0n) { q /= 10n; us += 1; }
    t = _haneyeYuvarla(new Ondalik(0, q, us), hane);
  }
  let s = t;
  const bitler = n.toString(2);
  for (let i = 1; i < bitler.length; i++) {
    s = _haneyeYuvarla(new Ondalik(0, s.k * s.k, 2 * s.us), hane);
    if (bitler[i] === "1") s = _haneyeYuvarla(new Ondalik(0, s.k * t.k, s.us + t.us), hane);
    const ust = basamak(s.k) - 1 + s.us;
    if (ust > EMAX) throw _usTasmasi();
    if (ust < ETINY - 1) return new Ondalik(0, 0n, 0);
  }
  return s;
}
const _lnSabitleri = new Map();
function _lnSabit(p) {   // [ln 2, ln 10], p ikilik basamak
  let s = _lnSabitleri.get(p);
  if (!s) {
    const seri = (n) => { let t = (1n << (p + 32n)) / n, s = 0n; for (let k = 1n; t !== 0n; k += 2n) { s += t / k; t /= n * n; } return 2n * s; };
    const ln2 = seri(3n);   // ln((n + 1) / (n - 1)) = 2 artanh(1 / n); 10 = 2 ** 3 * 5/4
    _lnSabitleri.set(p, s = [ln2 >> 32n, (3n * ln2 + seri(9n)) >> 32n]);
  }
  return s;
}
function _sabitOndalik(v, p, hane) {   // v / 2 ** p (v > 0), hane basamağa yuvarlanmış
  const us = Math.floor((v.toString(2).length - Number(p)) * Math.LOG10E * Math.LN2) - hane - 2;   // en az iki fazla basamak
  const k = us < 0 ? (v * onK(-us)) >> p : (v / onK(us)) >> p;
  return _haneyeYuvarla(new Ondalik(0, k | 1n, us), hane);   // | 1n: atılan kısım sıfır değildir, eşitlik sayılmasın
}
function _kesirliUslu(a, b) {   // a ** b; a > 0, b tam sayı değil
  const ab = basamak(a.k), hane = Math.max(PREC, ab) + 23;
  if (ab === 1 - a.us && a.k === onK(ab - 1)) return new Ondalik(0, onK(PREC - 1), 1 - PREC);   // 1 ** b
  if (hane > 2000) ret("Çok uzun sayının kesirli kuvveti");
  // a 1'e yakınsa ln a'nın başındaki sıfırlar da (en çok ab basamak) duyarlıktan gider
  const p = BigInt(Math.ceil((hane + ab) / 48) * 160 + 64), bir = 1n << p, [ln2, ln10] = _lnSabit(p);
  const bit = BigInt(a.k.toString(2).length) - 1n;   // a.k = 2 ** bit * m, 1 <= m < 2
  const m = bit <= p ? a.k << (p - bit) : a.k >> (bit - p), z = ((m - bir) << p) / (m + bir), z2 = (z * z) >> p;
  let ln = 0n;
  for (let t = z, i = 1n; t !== 0n; i += 2n) { ln += t / i; t = (t * z2) >> p; }
  ln = 2n * ln + bit * ln2 + BigInt(a.us) * ln10;
  const l = _sabitOndalik(ln < 0n ? -ln : ln, p, hane), c = _haneyeYuvarla(new Ondalik(0, l.k * b.k, l.us + b.us), hane);
  const eksi = (ln < 0n) !== (b.isaret === 1);
  if (basamak(c.k) + c.us > 8) { if (eksi) return new Ondalik(0, 0n, 0); throw _usTasmasi(); }
  let y = c.us < 0 ? (c.k << p) / onK(-c.us) : (c.k * onK(c.us)) << p;
  if (eksi) y = -y;
  let n = y / ln10, r = y - n * ln10;   // e ** y = 10 ** n * e ** r, 0 <= r < ln 10
  if (r < 0n) { r += ln10; n -= 1n; }
  if (n < BigInt(ETINY - 1)) return new Ondalik(0, 0n, 0);
  let e = 0n;
  for (let t = bir, i = 1n; t !== 0n; i += 1n) { e += t; t = ((t * r) >> p) / i; }
  const s = _sabitOndalik(e, p, hane);
  return new Ondalik(0, s.k, s.us + Number(n));
}
function ondalikUs(a, b) {    // Decimal ** Decimal
  if (b.k === 0n) return new Ondalik(0, 1n, 0);
  if (a.k === 0n) {
    if (b.isaret) throw czh("Sıfırın negatif kuvveti alınamaz.");
    return new Ondalik(0, 0n, 0);
  }
  let s;
  if (ondalikTamMi(b)) {
    const n = ondalikKesik(b);
    s = _tamUslu(a, n, PREC + basamak(b.k) + b.us + 2);
    if (a.isaret && (n & 1n)) s = new Ondalik(1, s.k, s.us);
  } else {
    if (a.isaret) throw czh("Karmaşık sayı sonuçları desteklenmiyor.");
    s = _kesirliUslu(a, b);
  }
  if (s.k !== 0n && basamak(s.k) - 1 + s.us > EMAX) throw _usTasmasi();
  return duzelt(s);
}

function islem(sol, islec, sag) {
  if (sol instanceof Kesir || sag instanceof Kesir) {
    const s = kesirIslem(sol, islec, sag);
    if (s !== KESIR_YOK) return s;
  }
  if (islec === "+") {
    if (tamMi(sol) && tamMi(sag)) return sol + sag;
    if (sayiMi(sol) && sayiMi(sag)) return ondalikTopla(od(sol), od(sag));
    if (typeof sol === "string" && typeof sag === "string") {
      if (sol.length + sag.length > 2000000) ret("Çok uzun metin");
      return sol + sag;
    }
    if (typeof sol === "string" || typeof sag === "string") {
      const tur = turAdi(typeof sol === "string" ? sag : sol), ip = VERI.islem_ipuclari;
      throw czh(`Metin ile ${tur} doğrudan toplanamaz.`, islenenIpucu([sol, sag], tur === "sayı" || tur === "kesir" ? ip.metin_sayi : ip.metne));
    }
    if (Array.isArray(sol) && Array.isArray(sag)) return sol.concat(sag);
    throw czh(`'${turAdi(sol)}' ile '${turAdi(sag)}' toplanamaz.`,
      (sol instanceof Kume && sag instanceof Kume) ? { ipucu: KUME_ISLEM_IPUCU }
        : islenenIpucu([sol, sag], Array.isArray(sol) || Array.isArray(sag) ? VERI.islem_ipuclari.liste_toplama : null));
  }
  if (islec === "==") return pyEsit(sol, sag);
  if (islec === "!=") return !pyEsit(sol, sag);
  if (islec === "-") {
    sayiMiKontrol(sol, sag, "-");
    if (tamMi(sol) && tamMi(sag)) return sol - sag;
    return ondalikCikar(od(sol), od(sag));
  }
  if (islec === "*") {
    if (sayiMi(sol) && sayiMi(sag)) {
      if (tamMi(sol) && tamMi(sag)) return sol * sag;
      return ondalikCarp(od(sol), od(sag));
    }
    const tSag = tamsayiyaDonustur(sag);
    if (typeof sol === "string" && tSag !== null) return metinTekrarla(sol, tSag);
    const tSol = tamsayiyaDonustur(sol);
    if (typeof sag === "string" && tSol !== null) return metinTekrarla(sag, tSol);
    throw czh(`'${turAdi(sol)}' ile '${turAdi(sag)}' çarpılamaz.`, islenenIpucu([sol, sag], listeCarpimiIpucu(sol, sag)));
  }
  if (islec === "/") {
    sayiMiKontrol(sol, sag, "/");
    if (sifirMi(sag)) throw czh("Sıfıra bölme hatası: Bir sayı 0'a bölünemez.");
    if (tamMi(sol) && tamMi(sag)) {
      if (pyMod(sol, sag) === 0n) return pyTamBol(sol, sag);
      return ondalikBol(od(sol), od(sag));
    }
    return ondalikSonucTamsa(ondalikBol(od(sol), od(sag)));
  }
  if (islec === "//") {
    sayiMiKontrol(sol, sag, "//");
    if (sifirMi(sag)) throw czh("Sıfıra bölme hatası.");
    if (tamMi(sol) && tamMi(sag)) return pyTamBol(sol, sag);
    return ondalikTaban(ondalikBol(od(sol), od(sag)));
  }
  if (islec === "%") {
    sayiMiKontrol(sol, sag, "%");
    if (sifirMi(sag)) throw czh("Sıfıra göre mod alınamaz.");
    if (tamMi(sol) && tamMi(sag)) return pyMod(sol, sag);
    const ds = od(sol), dg = od(sag);
    const bolum = ondalikTaban(ondalikBol(ds, dg));
    const kalan = ondalikCikar(ds, ondalikCarp(ondalikTamdan(bolum), dg));
    return ondalikSonucTamsa(kalan);
  }
  if (islec === "**") {
    sayiMiKontrol(sol, sag, "**");
    if (tamMi(sol) && tamMi(sag) && sag >= 0n) return tamUs(sol, sag);
    return ondalikSonucTamsa(ondalikUs(od(sol), od(sag)));
  }
  if (islec === "<" || islec === "<=" || islec === ">" || islec === ">=") {
    const tSol = turAdi(sol), tSag = turAdi(sag);
    if (tSol !== tSag && pyTur(sol) !== pyTur(sag) && !(sayiMi(sol) && sayiMi(sag))) {
      throw czh(`Farklı türler karşılaştırılamaz: '${tSol}' ve '${tSag}'.`, islenenIpucu([sol, sag]));
    }
    let c;
    if (sayiMi(sol)) c = sayiKarsilastir(sol, sag);
    else if (typeof sol === "string") c = metinKarsilastir(sol, sag);
    else if (Array.isArray(sol)) {
      c = diziKarsilastir(sol, sag);
      if (c === null) throw czh("'dizi' türündeki değerler büyüklük/küçüklük olarak karşılaştırılamaz.", islenenIpucu([sol, sag]));
    }
    else {
      if (tSol === tSag) {
        throw czh(`'${tSol}' türündeki değerler büyüklük/küçüklük olarak karşılaştırılamaz.`,
          tSol === "küme" ? { ipucu: "Alt küme için alt_küme_mi(A, B) kullan." } : islenenIpucu([sol, sag]));
      }
      throw czh(`Farklı türler karşılaştırılamaz: '${tSol}' ve '${tSag}'.`);
    }
    if (islec === "<") return c < 0;
    if (islec === "<=") return c <= 0;
    if (islec === ">") return c > 0;
    return c >= 0;
  }
  throw czh(`Bilinmeyen iki terimli işleç: ${islec}`);
}
function tekli(islec, deger) {
  if (deger instanceof Kesir && (islec === "-" || islec === "+")) return islec === "-" ? new Kesir(-deger.p, deger.q) : deger;
  if (islec === "-") {
    if (!sayiMi(deger)) throw czh(`Eksi işareti (-) yalnızca sayılar için geçerlidir, ${turAdi(deger)} verildi.`, islenenIpucu([deger]));
    if (typeof deger === "boolean") return deger ? -1n : 0n;
    if (tamMi(deger)) return -deger;
    return ondalikEksi(deger);
  }
  if (islec === "+") {
    if (!sayiMi(deger)) throw czh(`Artı işareti (+) yalnızca sayılar için geçerlidir, ${turAdi(deger)} verildi.`, islenenIpucu([deger]));
    return deger;
  }
  if (islec === "değil" || islec === "!" || islec === "degil") return !dogruMu(deger);
  throw czh(`Bilinmeyen tek terimli işleç: ${islec}`);
}
// calisma.sira_al / sira_ata / icinde / yerlesik_icerir_mi ile aynı Türkçe ileti
function metinArgumaniDenetle(m, islevAdi) {   // yerlesik._metin_argumani_denetle
  if (typeof m !== "string") throw czh(`'${islevAdi}' bir metin bekliyor, ${turAdi(m)} verildi.`, { ipucu: `'${islevAdi}(metin)' şeklinde kullan.` });
}
function hashlenemezAnahtarHatasi(anahtar) {
  return czh(`Sözlük anahtarı olarak ${turAdi(anahtar)} türü kullanılamaz.`,
    { ipucu: "Sözlük anahtarları metin veya sayı gibi değişmez değerler olmalıdır." });
}
// calisma.islev_degil_ipucu: düz adla çağrılan değer yerleşik bir işlevin adını taşıyorsa (yaz = 30 sonra yaz(1)) yerleşiği örter
let yerlesikIslevAdlari = null;
function islevDegilIletisi(ad, tur) {
  return ad === "işlev" ? `Çağrılan değer bir işlev değildir (${tur} türünde).` : `'${ad}' bir işlev değildir (${tur} türünde).`;
}
function yerlesikIslevMi(ad) {
  if (yerlesikIslevAdlari === null) yerlesikIslevAdlari = new Set(VERI.yerlesikler.filter(([, k]) => k.t !== "ondalik").map(([a]) => a));
  return yerlesikIslevAdlari.has(ad);
}
function islevDegilIpucu(ad, tur = null, bosCagri = false, arida = false) {
  if (ad !== null) {
    if (yerlesikIslevMi(ad)) {
      return `'${ad}' adlı değişken yerleşik '${ad}' işlevinin üstünü örtüyor. Değişkene başka bir ad ver; örneğin '${ad}_değeri'.`;
    }
  }
  if (arida && tur !== "boş") return VERI.ari_hedefi_ipucu;
  if (bosCagri && tur !== "boş") return VERI.bos_cagri_ipucu;
  return sahip(VERI.islev_degil_ipuclari, tur) ? VERI.islev_degil_ipuclari[tur] : "Yalnızca tanımlı işlevleri çağırabilirsin.";
}
function sozlukteVarMi(s, eleman) {
  try { return s.var(eleman); }
  catch (e) { if (e instanceof HashlenemezHata) throw hashlenemezAnahtarHatasi(eleman); throw e; }
}
function listedeVarMi(l, eleman) {
  for (let i = 0; i < l.length; i++) if (l[i] === eleman || pyEsit(l[i], eleman)) return true;
  return false;
}
function icinde(eleman, kol) {
  if (kol instanceof Sozluk) return sozlukteVarMi(kol, eleman);
  if (kol instanceof Kume) return kol.varMi(eleman);
  if (Array.isArray(kol)) return listedeVarMi(kol, eleman);
  if (typeof kol === "string") return kol.includes(typeof eleman === "string" ? eleman : metne(eleman));  // doğru, boş, 2.5
  throw czh(`'${turAdi(kol)}' üzerinde 'içinde' kontrolü yapılamaz.`,
    { ipucu: "'içinde' operatörü yalnızca sözlük, dizi veya metinler için geçerlidir." });
}

// --- Seçim aralığı ve çoklu atama (calisma.secim_aralik_eslesir_mi / sira_coz) ---
function aralikSayiMi(v) { return typeof v === "bigint" || v instanceof Ondalik || v instanceof Kesir; }
function secimAralikEslesirMi(hedef, bas, bit) {
  if (aralikSayiMi(bas) && aralikSayiMi(bit)) {
    if (aralikSayiMi(hedef)) return sayiKarsilastir(bas, hedef) <= 0 && sayiKarsilastir(hedef, bit) <= 0;
    return false;
  }
  if (typeof bas === "string" && typeof bit === "string") {
    if (typeof hedef === "string") return metinKarsilastir(bas, hedef) <= 0 && metinKarsilastir(hedef, bit) <= 0;
    return false;
  }
  throw czh("Seçim aralığının iki ucu da sayı veya ikisi de metin olmalıdır.", { ipucu: 'Örnek: 85 .. 100 veya "a" .. "z"' });
}
function siraCoz(deger, hedefSayisi) {
  if (Array.isArray(deger)) {
    if (deger.length !== hedefSayisi) {
      throw czh(`Çözülecek listede ${deger.length} öğe var, ancak ${hedefSayisi} hedef verildi.`,
        { ipucu: `Sol tarafta tam ${deger.length} hedef yaz veya liste uzunluğunu denetle.` });
    }
    return deger.slice();
  }
  if (typeof deger === "string") {
    const k = kp(deger);
    if (k.length !== hedefSayisi) {
      throw czh(`Çözülecek metinde ${k.length} karakter var, ancak ${hedefSayisi} hedef verildi.`,
        { ipucu: `Sol tarafta tam ${k.length} hedef yaz veya metin uzunluğunu denetle.` });
    }
    return k;
  }
  throw czh(`${turAdi(deger)} türü çoklu atamada çözülemez.`,
    { ipucu: "Çoklu atamada sağ taraf virgüllü değerler (a, b = 1, 2) ya da uygun uzunlukta bir liste/metin olmalıdır." });
}

// --- Sıra (indeks), dilim ve gezinme ---
function siraHatasiIpucu(uzunluk, liste) {
  if (uzunluk === 0) return liste ? "Dizi boş, hiç eleman yok." : "Metin boş";
  return `Uzunluk ${uzunluk}; geçerli indeksler 0 ile ${uzunluk - 1} arası (sondan: -1 ile -${uzunluk}).`;
}
function siraNumarasi(sira) {   // calisma._sira_numarasi
  const t = tamsayiyaDonustur(sira);
  if (t === null) {
    throw czh(`İndeks bir tamsayı olmalıdır, ${turAdi(sira)} verildi.`,
      typeof sira === "string" ? { ipucu: VERI.islem_ipuclari.sira_metin } : islenenIpucu([sira]));
  }
  return t;
}
function siraAl(hedef, sira) {
  if (hedef instanceof Sozluk) {
    let g;
    try { g = hedef.m.get(anahtarKodu(sira)); }
    catch (e) {
      if (e instanceof HashlenemezHata) throw hashlenemezAnahtarHatasi(sira);
      throw e;
    }
    if (g === undefined) {
      throw czh(`Sözlükte '${metne(sira)}' anahtarı bulunamadı.`, { ipucu: `Mevcut anahtarlar: ${metne(hedef.anahtarlar())}` });
    }
    return g[1];
  }
  if (!Array.isArray(hedef) && typeof hedef !== "string") {
    throw czh(`${turAdi(hedef)} türünde indeks erişimi yapılamaz.`, { ipucu: VERI.islem_ipuclari[hedef === null ? "bos" : "sira_hedef"] });
  }
  const t = siraNumarasi(sira);
  const ogeler = Array.isArray(hedef) ? hedef : kpOnbellekli(hedef);
  const n = BigInt(ogeler.length);
  const idx = t >= 0n ? t : n + t;
  if (idx < 0n || idx >= n) {
    throw czh(`İndeks sınırların dışında: ${t}`, { ipucu: siraHatasiIpucu(ogeler.length, Array.isArray(hedef)) });
  }
  return ogeler[Number(idx)];
}
function siraAta(hedef, sira, deger) {
  if (hedef instanceof Sozluk) {
    try { hedef.koy(sira, deger); }
    catch (e) { if (e instanceof HashlenemezHata) throw hashlenemezAnahtarHatasi(sira); throw e; }
    return deger;
  }
  if (!Array.isArray(hedef)) throw czh(`Yalnızca liste veya sözlük elemanlarına atama yapılabilir (${turAdi(hedef)} verilemez).`,
    hedef === null ? { ipucu: VERI.islem_ipuclari.bos } : undefined);
  const t = siraNumarasi(sira);
  const n = BigInt(hedef.length);
  const idx = t >= 0n ? t : n + t;
  if (idx < 0n || idx >= n) throw czh(`Liste boyutu aşıldı: indeks ${t}`, { ipucu: siraHatasiIpucu(hedef.length, true) });
  hedef[Number(idx)] = deger;
  return deger;
}
function pyDilimIndisleri(uzunluk, bas, bit, adim) {   // PySlice_AdjustIndices
  const step = adim === null ? 1 : adim;
  let start, stop;
  if (step < 0) {
    start = bas === null ? uzunluk - 1 : bas;
    stop = bit === null ? -1 : bit;
    if (bas !== null) { if (start < 0) { start += uzunluk; if (start < 0) start = -1; } else if (start >= uzunluk) start = uzunluk - 1; }
    if (bit !== null) { if (stop < 0) { stop += uzunluk; if (stop < 0) stop = -1; } else if (stop >= uzunluk) stop = uzunluk - 1; }
  } else {
    start = bas === null ? 0 : bas;
    stop = bit === null ? uzunluk : bit;
    if (bas !== null) { if (start < 0) { start += uzunluk; if (start < 0) start = 0; } else if (start > uzunluk) start = uzunluk; }
    if (bit !== null) { if (stop < 0) { stop += uzunluk; if (stop < 0) stop = 0; } else if (stop > uzunluk) stop = uzunluk; }
  }
  const idx = [];
  if (step > 0) for (let i = start; i < stop; i += step) idx.push(i);
  else for (let i = start; i > stop; i += step) idx.push(i);
  return idx;
}
function dilim(hedef, bas, bit, adim) {
  for (const p of [bas, bit, adim]) {
    if (p !== null && tamsayiyaDonustur(p) === null) throw czh(`Dilim sınırları tamsayı olmalıdır, ${turAdi(p)} verildi.`, islenenIpucu([p]));
  }
  const k = x => { if (x === null) return null; const t = tamsayiyaDonustur(x); if (t > 10n ** 15n || t < -(10n ** 15n)) ret("Çok büyük dilim sınırı"); return Number(t); };
  const b = k(bas), e = k(bit), a = k(adim);
  if (!Array.isArray(hedef) && typeof hedef !== "string") {
    throw czh(`${turAdi(hedef)} türünde dilimleme yapılamaz.`, { ipucu: hedef === null ? VERI.islem_ipuclari.bos : "Dilimleme dizi ve metinler için geçerlidir. Örnek: dizi[0:3]" });
  }
  if (a === 0) throw czh("Dilim adımı 0 olamaz.");
  // Python dilimi (calisma.dilim): yarı açık, 0 tabanlı, negatifler sondan
  const ogeler = Array.isArray(hedef) ? hedef : kpOnbellekli(hedef);
  const sonuc = pyDilimIndisleri(ogeler.length, b, e, a).map(i => ogeler[i]);
  return Array.isArray(hedef) ? sonuc : sonuc.join("");
}
function gezHatasi(kol) {
  const tur = turAdi(kol), ip = VERI.islem_ipuclari;
  return czh(`'${tur}' üzerinde döngü kurulamaz.`, { ipucu: tur === "boş" ? ip.bos : tur === "sayı" ? ip.gez_sayi : ip.gez });
}
function araliktaDegerler(bas, bit, adim) {   // aralik_degerleri: [baslangic, bitis, adim] ya da boş
  if (adim === null || adim === undefined) adim = 1n;
  const b = tamsayiyaDonustur(bas), e = tamsayiyaDonustur(bit), a = tamsayiyaDonustur(adim);
  if (b === null || e === null || a === null) throw czh("Döngü aralık değerleri tamsayı olmalıdır.", islenenIpucu([bas, bit, adim]));
  if (a === 0n) throw czh("Döngü adımı 0 olamaz.");
  return { b, e, a };
}

// --- Parametre bağlama (calisma.parametreleri_bagla) ---
function halEkiParametreEsle(argAd, parametreler) {
  if (typeof argAd !== "string" || !parametreler.length) return null;
  if (parametreler.includes(argAd)) return argAd;
  const katl = asciiKatla(argAd);
  const es = parametreler.filter(p => asciiKatla(p) === katl);
  if (es.length) return es[0];
  const kucuk = new Map(), asciiEs = new Map(), kokKucuk = new Map(), kokAscii = new Map();
  for (const p of parametreler) kucuk.set(turkceKucuk(p), p);
  const setdef = (m, k, v) => { if (!m.has(k)) m.set(k, v); };
  for (const p of parametreler) {
    const ak = asciiKatla(p);
    setdef(asciiEs, ak, p);
    for (const pk of turkceKokAdaylari(p)) { setdef(kokKucuk, pk, p); setdef(kokAscii, asciiKatla(pk), p); }
    for (const pak of turkceKokAdaylari(ak)) setdef(kokAscii, pak, p);
  }
  const kokler = turkceKokAdaylari(argAd);
  for (const k of kokler) if (kucuk.has(k)) return kucuk.get(k);
  const asciiKokler = [...kokler.map(asciiKatla), ...turkceKokAdaylari(katl)];
  for (const k of asciiKokler) if (asciiEs.has(k)) return asciiEs.get(k);
  const argKucuk = turkceKucuk(argAd);
  if (kokKucuk.has(argKucuk)) return kokKucuk.get(argKucuk);
  if (kokAscii.has(katl)) return kokAscii.get(katl);
  for (const k of kokler) if (kokKucuk.has(k)) return kokKucuk.get(k);
  for (const k of asciiKokler) if (kokAscii.has(k)) return kokAscii.get(k);
  return null;
}
function argumanAdiniCoz(argAd, parametreler, islevAdi, turAdiMetni) {
  const es = halEkiParametreEsle(argAd, parametreler);
  if (es !== null) return [es, null];
  let benzer = yakinEslesmeler(argAd, parametreler, 1, 0.5);
  if (!benzer.length) {
    const harita = new Map();
    for (const p of parametreler) harita.set(asciiKatla(p), p);
    const m = yakinEslesmeler(asciiKatla(argAd), Array.from(harita.keys()), 1, 0.5);
    if (m.length) benzer = [harita.get(m[0])];
  }
  let ipucu;
  if (benzer.length) ipucu = `Parametreler: ${parametreler.join(", ")}. ${oneriCumlesi(benzer[0])}`;
  else if (islevAdi) ipucu = `'${islevAdi}'${turAdiMetni ? " " + turAdiMetni : " işlevinin"} parametreleri: ${parametreler.join(", ")}`;
  else ipucu = `Geçerli parametreler: ${parametreler.join(", ")}`;
  return [null, ipucu];
}
// varsayilanlar: Map ad -> () => değer ; adli: [[ad, değer, satır, sütun], ...]
function parametreleriBagla(y, islevAdi, parametreler, varsayilanlar, konumsal, adli, satir, sutun, kalipMi, zorunlu) {
  if (zorunlu === undefined) zorunlu = !kalipMi;
  const beklenen = parametreler.length, verilen = konumsal.length;
  const o = (s, c) => ({ satir: s, sutun: c, dosya: y.dosya, kaynak: y.kaynak });
  if (!adli.length && verilen === beklenen) { const m = new Map(); parametreler.forEach((p, i) => m.set(p, konumsal[i])); return m; }
  const turMetni = kalipMi ? "kalıbının" : "işlevinin";
  const toplam = verilen + adli.length;
  if (verilen > beklenen) {
    if (kalipMi) throw czh(`'${islevAdi}' kalıbı en fazla ${beklenen} parametre kabul ediyor, ancak ${toplam} verildi.`,
      { ...o(satir, sutun), ipucu: `Parametreler: ${parametreler.join(", ")}` });
    throw czh(`'${islevAdi}' işlevi ${beklenen} parametre bekliyor, ancak ${toplam} verildi.`,
      { ...o(satir, sutun), ipucu: `İşlevin tanımı: ${islevAdi}(${parametreler.join(", ")})` });
  }
  const bag = new Map();
  const atanan = new Set();
  for (let i = 0; i < verilen; i++) { bag.set(parametreler[i], konumsal[i]); atanan.add(parametreler[i]); }
  for (const [argAd, deger, aS, aC] of adli) {
    const s = aS || satir, c = aC || sutun;
    const [hedefP, ipucu] = argumanAdiniCoz(argAd, parametreler, islevAdi, turMetni);
    if (hedefP === null) throw czh(`'${islevAdi}' ${turMetni} '${argAd}' adlı bir parametresi yok.`, { ...o(s, c), ipucu });
    if (atanan.has(hedefP)) throw czh(`'${islevAdi}' ${turMetni} '${hedefP}' parametresine birden fazla değer verildi.`,
      { ...o(s, c), ipucu: `Parametreler: ${parametreler.join(", ")}` });
    bag.set(hedefP, deger);
    atanan.add(hedefP);
  }
  for (const p of parametreler) {
    if (!atanan.has(p)) {
      if (varsayilanlar && varsayilanlar.has(p)) { bag.set(p, varsayilanlar.get(p)()); atanan.add(p); continue; }
      if (zorunlu) throw czh(`'${p}' parametresine değer verilmedi.`,
        { ...o(satir, sutun), ipucu: `'${islevAdi}' ${turMetni} parametreleri: ${parametreler.join(", ")}` });
    }
  }
  return bag;
}

// --- Yazıyla sayı (calisma.yazidan_sayiya_cevir) ---
const YAZIDAN_BIRLER = { bir: 1n, iki: 2n, uc: 3n, dort: 4n, bes: 5n, alti: 6n, yedi: 7n, sekiz: 8n, dokuz: 9n };
const YAZIDAN_ONLAR = { on: 10n, yirmi: 20n, otuz: 30n, kirk: 40n, elli: 50n, altmis: 60n, yetmis: 70n, seksen: 80n, doksan: 90n };
const YAZIDAN_OLCEKLER = { bin: 10n ** 3n, milyon: 10n ** 6n, milyar: 10n ** 9n, trilyon: 10n ** 12n, katrilyon: 10n ** 15n, kentilyon: 10n ** 18n };
const YAZIDAN_KESIR_TEK = { onda: 1, yuzde: 2, binde: 3, milyonda: 6, milyarda: 9, trilyonda: 12, katrilyonda: 15 };
const YAZIDAN_KESIR_IKILI = { "on binde": 4, "yuz binde": 5, "on milyonda": 7, "yuz milyonda": 8, "on milyarda": 10,
  "yuz milyarda": 11, "on trilyonda": 13, "yuz trilyonda": 14 };
const sahip = (o, k) => Object.prototype.hasOwnProperty.call(o, k);
function kelimelerdenPozitifTamsayi(kelimeler, orijinal) {
  const gecersiz = () => czh(`'${orijinal}' geçerli bir Türkçe sayı okunuşu değil.`);
  if (!kelimeler.length) throw gecersiz();
  if (kelimeler.length === 1 && kelimeler[0] === "sifir") return 0n;
  if (kelimeler.includes("sifir")) throw gecersiz();
  let toplam = 0n, sonOlcek = null, grup = 0n, asama = 0, bekleyen = null;
  for (const k of kelimeler) {
    if (sahip(YAZIDAN_BIRLER, k)) {
      if (asama === 0 && bekleyen === null) bekleyen = YAZIDAN_BIRLER[k];
      else if ((asama === 1 || asama === 2) && bekleyen === null) { grup += YAZIDAN_BIRLER[k]; asama = 3; }
      else throw gecersiz();
    } else if (k === "yuz") {
      if (asama === 0) { const c = bekleyen !== null ? bekleyen : 1n; bekleyen = null; grup += c * 100n; asama = 1; }
      else throw gecersiz();
    } else if (sahip(YAZIDAN_ONLAR, k)) {
      if (bekleyen !== null || !(asama === 0 || asama === 1)) throw gecersiz();
      grup += YAZIDAN_ONLAR[k]; asama = 2;
    } else if (sahip(YAZIDAN_OLCEKLER, k)) {
      if (bekleyen !== null) { grup += bekleyen; bekleyen = null; asama = 3; }
      const olcek = YAZIDAN_OLCEKLER[k];
      if (sonOlcek !== null && olcek >= sonOlcek) throw gecersiz();
      if (grup === 0n) { if (k === "bin") grup = 1n; else throw gecersiz(); }
      toplam += grup * olcek; sonOlcek = olcek; grup = 0n; asama = 0;
    } else throw gecersiz();
  }
  if (bekleyen !== null) grup += bekleyen;
  return toplam + grup;
}
function kesirOlcegiAyristir(kelimeler, orijinal) {
  const gecersiz = () => czh(`'${orijinal}' geçerli bir Türkçe sayı okunuşu değil.`);
  if (!kelimeler.length) throw gecersiz();
  let basamakS, kalan;
  if (kelimeler.length >= 2 && sahip(YAZIDAN_KESIR_IKILI, kelimeler[0] + " " + kelimeler[1])) {
    basamakS = YAZIDAN_KESIR_IKILI[kelimeler[0] + " " + kelimeler[1]]; kalan = kelimeler.slice(2);
  } else if (sahip(YAZIDAN_KESIR_TEK, kelimeler[0])) { basamakS = YAZIDAN_KESIR_TEK[kelimeler[0]]; kalan = kelimeler.slice(1); }
  else throw gecersiz();
  if (!kalan.length) throw gecersiz();
  return [basamakS, kalan];
}
function yazidanSayiyaCevir(metin) {
  if (typeof metin !== "string") throw czh(`'yazıdan_sayı' işlevi bir metin bekliyor, ${turAdi(metin)} verildi.`);
  const gecersiz = () => czh(`'${metin}' geçerli bir Türkçe sayı okunuşu değil.`);
  const katl = asciiKatla(pyStrip(metin));
  if (!katl) throw gecersiz();
  let kelimeler = pyBosluklaBol(katl);
  let negatif = false;
  if (kelimeler[0] === "eksi") { negatif = true; kelimeler = kelimeler.slice(1); }
  else if (kelimeler[0] === "arti") kelimeler = kelimeler.slice(1);
  if (!kelimeler.length) throw gecersiz();
  const say = (x) => kelimeler.filter(k => k === x).length;
  if (kelimeler.includes("tam")) {
    if (say("tam") > 1) throw gecersiz();
    const idx = kelimeler.indexOf("tam");
    const tamK = kelimeler.slice(0, idx), kesirK = kelimeler.slice(idx + 1);
    if (!tamK.length || !kesirK.length) throw gecersiz();
    const tamD = kelimelerdenPozitifTamsayi(tamK, metin);
    const [bs, payK] = kesirOlcegiAyristir(kesirK, metin);
    const payD = kelimelerdenPozitifTamsayi(payK, metin);
    if (payD >= 10n ** BigInt(bs)) throw gecersiz();
    const sonuc = ondalikTopla(ondalikTamdan(tamD), ondalikBol(ondalikTamdan(payD), ondalikTamdan(10n ** BigInt(bs))));
    return negatif ? ondalikEksi(sonuc) : sonuc;
  }
  let ayirici = null;
  if (kelimeler.includes("virgul") && kelimeler.includes("nokta")) throw gecersiz();
  if (kelimeler.includes("virgul")) ayirici = "virgul";
  else if (kelimeler.includes("nokta")) ayirici = "nokta";
  if (ayirici !== null) {
    if (say(ayirici) > 1) throw gecersiz();
    const idx = kelimeler.indexOf(ayirici);
    const tamK = kelimeler.slice(0, idx), kesirK = kelimeler.slice(idx + 1);
    if (!tamK.length || !kesirK.length) throw gecersiz();
    const tamD = kelimelerdenPozitifTamsayi(tamK, metin);
    let sifir = 0;
    while (sifir < kesirK.length && kesirK[sifir] === "sifir") sifir++;
    const kalan = kesirK.slice(sifir);
    let sonuc;
    if (!kalan.length) sonuc = ondalikTamdan(tamD);
    else {
      let kesirStr;
      try { kesirStr = "0".repeat(sifir) + kelimelerdenPozitifTamsayi(kalan, metin).toString(); }
      catch (e) {
        if (!czhMi(e)) throw e;
        const rakamlar = [];
        for (const rk of kesirK) {
          if (rk === "sifir") rakamlar.push("0");
          else if (sahip(YAZIDAN_BIRLER, rk)) rakamlar.push(YAZIDAN_BIRLER[rk].toString());
          else throw gecersiz();
        }
        kesirStr = rakamlar.join("");
      }
      sonuc = ondalikMetinden(`${tamD}.${kesirStr}`);
    }
    return negatif ? ondalikEksi(sonuc) : sonuc;
  }
  if (sahip(YAZIDAN_KESIR_TEK, kelimeler[0]) || (kelimeler.length >= 2 && sahip(YAZIDAN_KESIR_IKILI, kelimeler[0] + " " + kelimeler[1]))) {
    const [bs, payK] = kesirOlcegiAyristir(kelimeler, metin);
    const payD = kelimelerdenPozitifTamsayi(payK, metin);
    if (payD >= 10n ** BigInt(bs)) throw gecersiz();
    const sonuc = ondalikBol(ondalikTamdan(payD), ondalikTamdan(10n ** BigInt(bs)));
    return negatif ? ondalikEksi(sonuc) : sonuc;
  }
  const tamD = kelimelerdenPozitifTamsayi(kelimeler, metin);
  return (negatif && tamD !== 0n) ? -tamD : tamD;
}

// ===========================================================================
// 7. Yorumlayıcı (yorumlayici.py: Yorumlayici)
// ===========================================================================

const DOSYA = "<oyun_alanı>";
const ADIM_SINIRI = 4000000;
const DERINLIK_SINIRI = 300;
const CIKTI_SINIRI = 50000;
class ZamanAsimi { constructor(d) { this.d = d; } }
const YOK = Symbol("yok");
const ATLA_ALANLAR = new Set(["satir", "sutun", "kaynak_kod", "modul", "modul_uye", "modul_cagrisi",
  "yuklenen_moduller", "modul_baglantilari", "tum_kaliplar", "monomorf_kaliplar", "monomorf_islevler"]);

function pySayiStr(v) { return typeof v === "bigint" ? v.toString() : ondalikStr(v); }

const ORTAKLIK_SONEKLERI = ["_daş", "_deş", "_taş", "_teş", "_das", "_des", "_tas", "_tes"];
function ortaklikKoku(ad) {
  if (!ad) return null;
  for (const ek of ORTAKLIK_SONEKLERI) {
    if (ad.endsWith(ek) && ad.length > ek.length) return ad.slice(0, ad.length - ek.length);
  }
  return null;
}

class Yorumlayici {
  constructor(kaynak, cizim) {
    this.dosya = DOSYA;
    this.kaynak = kaynak ? kaynak.normalize("NFC") : "";
    this.stdout = [];
    this.stdoutUzunluk = 0;
    this.stderr = [];
    this.verilenUyarilar = new Set();
    this.adim = 0;
    this.adimSiniri = ADIM_SINIRI;   // calistir/gozleriCalistir seçeneğiyle değişebilir
    this.derinlik = 0;
    this.cizim = cizim;
    this.anaOrtam = new Ortam(null, false);
    yerlesikOrtamiKur(this);
    this.ortam = this.anaOrtam;
    this.koken = { dosya: this.dosya, kaynak: this.kaynak };
  }
  // Hata ve uyarıların dosya/kaynak bilgisi: başka bir defter gözünde tanımlanan işlev o gözün kaynağıyla çalışır
  kokenAyarla(k) { this.koken = k; this.dosya = k.dosya; this.kaynak = k.kaynak; }
  // --- çıktı ve uyarılar ---
  yaz(s) {
    this.stdout.push(s);
    this.stdoutUzunluk += s.length;
    if (this.stdoutUzunluk > 2000000) ret("Çok uzun çıktı");
  }
  // Uyarılar renksiz: tarayıcı terminal değil (Python'da hata.renkli_mi; web.py de standart hatayı renksiz toplar)
  uyariYaz(metin) { this.stderr.push(metin + "\n"); }
  uyariBasligi(satir) {
    return `🐝 [Petek Uyarısı] ${this.dosya}${satir !== null && satir !== undefined ? ` - Satır ${satir}` : ""}`;
  }
  kalkmaUyarisi(anahtar, ileti, ipucu, satir) {
    const tekil = JSON.stringify([this.dosya, satir === undefined ? null : satir, anahtar]);
    if (this.verilenUyarilar.has(tekil)) return;
    this.verilenUyarilar.add(tekil);
    const s = [this.uyariBasligi(satir), `  ${ileti}`];
    if (ipucu) s.push(`  🍯 Petek İpucu: ${ipucu}`);
    this.uyariYaz(s.join("\n"));
  }
  kapsamUyarisiDenetle(ad, satir) {
    let o = this.ortam;
    while (o.gecirgen) { if (o.d.has(ad)) return; o = o.ebeveyn; }   // 'yakala' bloğunun kendi hata değişkeni
    if (o === this.anaOrtam) return;
    if (o.yerelAtama) return;
    if (o.d.has(ad)) return;
    let disarida = false;
    let m = o.ebeveyn;
    while (m) {
      if (m.d.has(ad)) { disarida = !m.yerlesikMi(ad); break; }
      m = m.ebeveyn;
    }
    if (!disarida) return;
    const tekil = JSON.stringify([this.dosya, satir, ad]);
    if (this.verilenUyarilar.has(tekil)) return;
    this.verilenUyarilar.add(tekil);
    this.uyariYaz(`${this.uyariBasligi(satir)}\n  '${ad}' işlevin dışında tanımlı; bu atama dıştaki değişkeni değiştiriyor.\n` +
      `  🍯 Petek İpucu: Yalnızca işlevin içinde kullanılacak yeni bir değişken için 'değişken ${ad} = ...' yaz.`);
  }
  konumEkle(h, d) {
    if (h instanceof PHata) {
      if (h.satir === null) h.satir = d.satir;
      if (h.sutun === null) h.sutun = d.sutun;
      if (h.dosya === "<kod>" && this.dosya) h.dosya = this.dosya;
      if (h.kaynak === null && this.kaynak) h.kaynak = this.kaynak;
    }
    return h;
  }
  konumlu(d, fn) {
    try { return fn(); } catch (e) { if (czhMi(e)) throw this.konumEkle(e, d); throw e; }
  }
  // --- yürütme ---
  yorumla(d) {
    if (d === null || d === undefined) return null;
    if (++this.adim > this.adimSiniri) throw new ZamanAsimi(d);
    const f = this["z_" + d.tur];
    if (!f) ret(`Desteklenmeyen yapı: ${d.tur}`);
    return f.call(this, d);
  }
  calistir(d) { return this.yorumla(d); }
  blokCalistir(deyimler) { for (const x of deyimler) this.calistir(x); }
  dongu(govde) {      // true: kır
    try { this.blokCalistir(govde); }
    catch (e) { if (e === DEVAM) return false; if (e === KIR) return true; throw e; }
    return false;
  }
  // --- boş aralık taraması (calisma.bos_aralik_taramasi) ---
  bosAralikTaramasi(ast) {
    const uyarilan = new Set();
    const gorulen = new Set();
    const sayiDegeri = (d) => {
      if (d === null || d === undefined) return null;
      if (d.tur === "SayiDugumu") return d.deger;
      if (d.tur === "TekTerimliIslemDugumu" && d.islec === "-" && d.ifade.tur === "SayiDugumu") {
        const v = d.ifade.deger;
        return typeof v === "bigint" ? -v : ondalikEksi(v);
      }
      return null;
    };
    const denetle = (basD, bitD, admD, satir, aralikCagrisi) => {
      if (uyarilan.has(satir)) return;
      const b = sayiDegeri(basD), e = sayiDegeri(bitD);
      if (b !== null && e !== null && sayiKarsilastir(b, e) > 0) {
        // adım yoksa ya da sabit ve negatif değilse boştur; değişkenle verilen adım (-k) bilinemez (calisma.py ile aynı)
        const a = sayiDegeri(admD);
        if (admD === null || admD === undefined || (a !== null && sayiKarsilastir(a, 0n) >= 0)) {
          uyarilan.add(satir);
          const bs = pySayiStr(b), es = pySayiStr(e);
          const geri = aralikCagrisi ? `aralık(${bs}, ${es}, -1)` : `${bs} .. ${es} arası -1 adım her i için`;
          this.uyariYaz(`${this.uyariBasligi(satir)}\n  ${bs} .. ${es} boş bir aralıktır.\n` +
            `  🍯 Petek İpucu: Geri saymak için '${geri}' ya da 'ters(${es} .. ${bs})' yaz.`);
        }
      }
    };
    const gez = (node) => {
      if (node === null || node === undefined) return;
      if (typeof node !== "object" || node instanceof Ondalik) return;
      if (gorulen.has(node)) return;
      gorulen.add(node);
      if (Array.isArray(node)) { for (const x of node) gez(x); return; }
      if (!node.tur) { for (const k of Object.keys(node)) gez(node[k]); return; }   // varsayilanlar sözlüğü
      if (node.tur === "IcinDugumu") denetle(node.baslangic, node.bitis, node.adim, node.satir);
      else if (node.tur === "IslevCagrisiDugumu") {
        const ad = node.hedef ? node.hedef.ad : undefined;
        if ((ad === "aralık" || ad === "aralik") && node.argumanlar.length >= 2) {
          denetle(node.argumanlar[0], node.argumanlar[1], node.argumanlar.length > 2 ? node.argumanlar[2] : null, node.satir, true);
        }
      }
      const alanlar = VERI.dugum_alanlari[node.tur];
      if (!alanlar) ret(`Bilinmeyen düğüm alanları: ${node.tur}`);
      for (const ad of alanlar) {
        if (ATLA_ALANLAR.has(ad)) continue;
        gez(ad === "tur" ? node.tur_ : node[ad]);
      }
    };
    gez(ast);
  }
  // --- değerler ---
  z_ProgramDugumu(d) {
    this.bosAralikTaramasi(d);
    let sonuc = null;
    for (const x of d.deyimler) sonuc = this.calistir(x);
    return sonuc;
  }
  z_SayiDugumu(d) { return d.deger; }
  z_MetinDugumu(d) { return d.deger; }
  z_BicimliMetinDugumu(d) {
    let s = "";
    for (const p of d.parcalar) s += (typeof p === "string") ? p : metne(this.yorumla(p));
    return s;
  }
  z_MantikDugumu(d) { return d.deger; }
  z_BosDugumu() { return null; }
  z_ListeDugumu(d) { return d.elemanlar.map(e => this.yorumla(e)); }
  z_ListeUreticiDugumu(d) {
    const kol = this.yorumla(d.koleksiyon);
    const ikili = d.degisken_adi2 !== null;
    const ogeler = this.konumlu(d, () => (ikili ? this.gezIkiliOgeleri(kol) : this.gezOgeleri(kol)));
    const sonuc = d.kume ? new Kume() : [];   // {ifade her x için ...}: öğeler sırayla kümeye eklenir
    const uo = new Ortam(this.ortam, false);
    const eski = this.ortam;
    try {
      this.ortam = uo;
      this.konumlu(d, () => {
        for (const e of ogeler()) {
          uo.tanimla(d.degisken_adi, ikili ? e[0] : e);
          if (ikili) uo.tanimla(d.degisken_adi2, e[1]);
          if (d.kosul !== null && !dogruMu(this.yorumla(d.kosul))) continue;
          if (d.kume) { const v = this.yorumla(d.ifade); this.konumlu(d.ifade, () => sonuc.ekle(v)); }
          else sonuc.push(this.yorumla(d.ifade));
        }
      });
    } finally { this.ortam = eski; }
    return sonuc;
  }
  z_SozlukUreticiDugumu(d) {
    const kol = this.yorumla(d.koleksiyon);
    const ikili = d.degisken_adi2 !== null;
    const ogeler = this.konumlu(d, () => (ikili ? this.gezIkiliOgeleri(kol) : this.gezOgeleri(kol)));
    const sonuc = new Sozluk(false);
    const uo = new Ortam(this.ortam, false);
    const eski = this.ortam;
    try {
      this.ortam = uo;
      this.konumlu(d, () => {
        for (const e of ogeler()) {
          uo.tanimla(d.degisken_adi, ikili ? e[0] : e);
          if (ikili) uo.tanimla(d.degisken_adi2, e[1]);
          if (d.kosul !== null && !dogruMu(this.yorumla(d.kosul))) continue;
          const k = this.yorumla(d.anahtar);
          const v = this.yorumla(d.deger);
          try { sonuc.koy(k, v); }
          catch (err) {
            if (err instanceof HashlenemezHata) {
              throw czh(`Sözlük anahtarı olarak ${turAdi(k)} türü kullanılamaz.`, { satir: d.satir, sutun: d.sutun, dosya: this.dosya,
                kaynak: this.kaynak, ipucu: "Sözlük anahtarları metin veya sayı gibi değişmez değerler olmalıdır." });
            }
            throw err;
          }
        }
      });
    } finally { this.ortam = eski; }
    return sonuc;
  }
  z_YoksaDugumu(d) {
    const sol = this.yorumla(d.sol);
    if (sol !== null) return sol;
    return this.yorumla(d.sag);
  }
  z_KosulIfadesiDugumu(d) {
    for (const [k, v] of d.dallar) if (dogruMu(this.yorumla(k))) return this.yorumla(v);
    return this.yorumla(d.varsayilan);
  }
  z_EngelliCagriDugumu(d) {
    if (dogruMu(this.yorumla(d.kosul))) return null;
    return this.yorumla(d.cagri);
  }
  z_AkisCagriDugumu(d) {
    const cagri = d.cagri;
    if (cagri.hedef.tur === "NitelikErisimDugumu") {
      const v = this.solDegerOku(cagri.hedef.hedef);
      this.z_IslevCagrisiDugumu(cagri, v, null);
      return v;
    }
    const ilkKonumsalVar = cagri.argumanlar.some(a => a.tur !== "AdliArgumanDugumu");
    if (!ilkKonumsalVar) {
      throw czh(`')${d.ek}' eki için çağrıda en az bir alıcı veya konumsal argüman bulunmalıdır.`, {
        satir: d.satir, sutun: d.sutun, dosya: this.dosya, kaynak: this.kaynak,
        ipucu: `Örnek: liste.ekle(x)${d.ek} veya ekle(liste, x)${d.ek}`,
      });
    }
    const yakalanan = [];
    this.z_IslevCagrisiDugumu(cagri, YOK, yakalanan);
    return yakalanan[0];
  }
  z_ZincirCagriDugumu(d) {
    const sonuc = this.yorumla(d.cagri);
    if (sonuc === null) return null;
    const isleyici = d.isleyici.tur === "DegiskenDugumu" ? this.degiskenOku(d.isleyici, true) : this.yorumla(d.isleyici);
    const hedefAdi = d.isleyici.ad || d.isleyici.nitelik || "işlev";
    if (!cagrilabilirMi(isleyici)) {
      throw czh(islevDegilIletisi(hedefAdi, turAdi(isleyici)), {
        satir: d.isleyici.satir, sutun: d.isleyici.sutun, dosya: this.dosya, kaynak: this.kaynak,
        ipucu: islevDegilIpucu(d.isleyici.tur === "DegiskenDugumu" ? hedefAdi : null, turAdi(isleyici)),
      });
    }
    return this.hedefiCagir(isleyici, hedefAdi, [sonuc], [], d, true, null);
  }
  z_SozlukDugumu(d) {
    const s = new Sozluk(false);
    for (const [kd, vd] of d.ciftler) {
      const k = this.yorumla(kd);
      const v = this.yorumla(vd);
      try { s.koy(k, v); }
      catch (e) {
        if (e instanceof HashlenemezHata) {
          throw czh(`Sözlük anahtarı olarak ${turAdi(k)} türü kullanılamaz.`, { satir: d.satir, sutun: d.sutun, dosya: this.dosya,
            kaynak: this.kaynak, ipucu: "Sözlük anahtarları metin veya sayı gibi değişmez değerler olmalıdır." });
        }
        throw e;
      }
    }
    return s;
  }
  z_IcindeDugumu(d) {
    const e = this.yorumla(d.eleman);
    const k = this.yorumla(d.koleksiyon);
    const b = this.konumlu(d, () => icinde(e, k));
    return d.degil ? !b : b;
  }
  degiskenOku(d, cagriMi) { return this.ortam.getir(d.ad, this, d.satir, d.sutun, !!cagriMi); }
  z_DegiskenDugumu(d) { return this.degiskenOku(d, false); }
  z_TekTerimliIslemDugumu(d) {
    const v = this.yorumla(d.ifade);
    return this.konumlu(d, () => tekli(d.islec, v));
  }
  z_IkiTerimliIslemDugumu(d) {
    if (d.islec === "ve") { const sol = this.yorumla(d.sol); if (!dogruMu(sol)) return sol; return this.yorumla(d.sag); }
    if (d.islec === "veya") { const sol = this.yorumla(d.sol); if (dogruMu(sol)) return sol; return this.yorumla(d.sag); }
    if (d.zincirli) return this.zincirDegerlendir(d)[0];
    const sol = this.yorumla(d.sol);
    const sag = this.yorumla(d.sag);
    return this.islemUygula(sol, d.islec, sag, d);
  }
  islemUygula(sol, islec, sag, d) { return this.konumlu(d, () => islem(sol, islec, sag)); }
  zincirDegerlendir(d) {   // yorumlayici._zincir_degerlendir: [sonuç, son terim]
    let sol;
    if (d.zincirli) {
      const [onceki, son] = this.zincirDegerlendir(d.sol);
      if (!dogruMu(onceki)) return [onceki, null];
      sol = son;
    } else sol = this.yorumla(d.sol);
    const sag = this.yorumla(d.sag);
    return [this.islemUygula(sol, d.islec, sag, d), sag];
  }
  // --- gezinme yardımcıları ---
  gezOgeleri(kol) {   // calisma.gez: yineleyici üreten işlev
    if (Array.isArray(kol)) return function* () { for (let i = 0; i < kol.length; i++) yield kol[i]; };
    if (kol instanceof Kume) { const o = kol.ogeler(); return function* () { yield* o; }; }   // anlık görüntü
    if (typeof kol === "string") { const h = kp(kol); return function* () { yield* h; }; }
    if (kol instanceof Sozluk) {
      return function* () {
        const boyut = kol.boyut;
        for (const [, g] of kol.m) {
          yield g[0];
          if (kol.boyut !== boyut) throw czh("Döngü sırasında sözlük boyutu değiştirilemez.");
        }
      };
    }
    throw gezHatasi(kol);
  }
  gezIkiliOgeleri(kol) {
    if (kol instanceof Kume) { const o = kol.ogeler(); return function* () { for (let i = 0; i < o.length; i++) yield [BigInt(i), o[i]]; }; }
    if (kol instanceof Sozluk) {
      return function* () {
        const boyut = kol.boyut;
        for (const [, g] of kol.m) {
          yield [g[0], g[1]];
          if (kol.boyut !== boyut) throw czh("Döngü sırasında sözlük boyutu değiştirilemez.");
        }
      };
    }
    if (Array.isArray(kol)) return function* () { for (let i = 0; i < kol.length; i++) yield [BigInt(i), kol[i]]; };
    if (typeof kol === "string") { const h = kp(kol); return function* () { for (let i = 0; i < h.length; i++) yield [BigInt(i), h[i]]; }; }
    throw gezHatasi(kol);
  }
  // --- nitelikler ---
  nitelikAl(nesne, ad) {
    if (nesne instanceof OrnekNesnesi) {
      if (nesne.nitelikler.has(ad)) return nesne.nitelikler.get(ad);
      if (nesne.kalip.metotlar.has(ad)) return new BagliMetot(nesne, nesne.kalip.metotlar.get(ad));
      throw czh(`'${nesne.kalip.ad}' nesnesinde '${ad}' adında bir özellik veya metot bulunamadı.`,
        { ipucu: nesne.kalip.alanAdlari.includes(ad) ? olusmamisAlanIpucu(ad) :
          nitelikBulunamadiIpucu(ad, [...nesne.nitelikler.keys(), ...nesne.kalip.metotlar.keys()]) });
    }
    if (nesne instanceof KalipNesnesi) {
      if (nesne.metotlar.has(ad)) return nesne.metotlar.get(ad);
      throw czh(`'${nesne.ad}' kalıbında '${ad}' metodu bulunamadı.`);
    }
    if (nesne instanceof AriGorevi) return ariYontemi(nesne, ad);
    if (nesne instanceof PetekKuyrugu) return kuyrukYontemi(nesne, ad);
    if (nesne instanceof Sozluk) {
      if (nesne.modul) {
        if (nesne.var(ad)) return nesne.al(ad);
        const oneri = enYakinAday(ad, Array.from(nesne.anahtarlar(), String).sort(kodNoktasiKarsilastir));
        throw czh(`Modülde '${ad}' ögesi bulunamadı.`, { ipucu: oneri === null ? null : oneriCumlesi(oneri) });
      }
      throw czh(`Sözlükte nokta erişimi desteklenmiyor; sözlük["${ad}"] yaz.`, { ipucu: NOKTA_ERISIMI_IPUCU });
    }
    const hata = czh(`'${turAdi(nesne)}' nesnesinde nitelik erişimi yapılamaz.`, nesne === null ? { ipucu: VERI.islem_ipuclari.bos } : undefined);
    hata.noktaIpucuAlir = nesne !== null;   // boş alıcıda sorun ad değil değerdir
    throw hata;
  }
  noktaIpucu(ad, alici, cagriMi) {   // yorumlayici._nokta_ipucu
    const ortam = this.ortam;
    return () => noktaHatasiIpucu(ad, alici, ortam.gorunenDegerler(), cagriMi);
  }
  noktaHatasi(hata, d, alici, cagriMi) {   // yorumlayici._nokta_hatasi
    if (hata.noktaIpucuAlir) hata.ipucu = this.noktaIpucu(d.nitelik, alici, cagriMi);
    return this.konumEkle(hata, d);
  }
  nitelikOku(d, nesne) {   // yorumlayici._nitelik_oku
    if (nesne instanceof Sozluk && !nesne.modul) {
      const aliciAdi = (d.hedef.tur === "DegiskenDugumu" ? d.hedef.ad : null) || "sözlük";
      throw this.konumEkle(czh(`Sözlükte nokta erişimi desteklenmiyor; ${aliciAdi}["${d.nitelik}"] yaz.`,
        { ipucu: this.noktaIpucu(d.nitelik, nesne, false) }), d);
    }
    try { return this.nitelikAl(nesne, d.nitelik); }
    catch (e) { if (czhMi(e)) throw this.noktaHatasi(e, d, nesne, false); throw e; }
  }
  nitelikAta(nesne, ad, deger) {
    if (nesne instanceof OrnekNesnesi) { nesne.nitelikler.set(ad, deger); return deger; }
    if (nesne instanceof Sozluk) {
      if (nesne.modul) { nesne.koy(ad, deger); return deger; }
      throw czh(`Sözlükte nokta erişimi desteklenmiyor; sözlük["${ad}"] yaz.`, { ipucu: NOKTA_ERISIMI_IPUCU });
    }
    throw czh(`'${turAdi(nesne)}' nesnesine nitelik ataması yapılamaz.`, nesne === null ? { ipucu: VERI.islem_ipuclari.bos } : undefined);
  }
  solDegerOku(dugum) {   // _sol_deger_oku_ve_yazici_olustur (yalnız okuma)
    if (dugum.tur === "IndeksErisimDugumu") {
      const kol = this.yorumla(dugum.hedef);
      const idx = this.yorumla(dugum.indeks);
      return this.konumlu(dugum, () => siraAl(kol, idx));
    }
    if (dugum.tur === "NitelikErisimDugumu") {
      return this.nitelikOku(dugum, this.yorumla(dugum.hedef));
    }
    return this.yorumla(dugum);
  }
  // --- çağrılar ---
  argumanlariDegerlendir(d) {
    const konumsal = [], adli = [];
    for (const a of d.argumanlar) {
      if (a.tur === "AdliArgumanDugumu") adli.push([a.ad, this.yorumla(a.deger), a.satir, a.sutun]);
      else konumsal.push(this.yorumla(a));
    }
    return [konumsal, adli];
  }
  hedefiCagir(hedef, hedefAdi, konumsal, adli, d, yerlesikParamAra, aliciIfadesi) {
    if (hedef instanceof KullaniciIslevi) return this.kullaniciCagir(hedef, konumsal, adli, d.satir, d.sutun);
    if (hedef instanceof BagliMetot) return this.bagliMetotCagir(hedef, konumsal, adli, d.satir, d.sutun);
    if (hedef instanceof KalipNesnesi) return this.kalipCagir(hedef, konumsal, adli, d.satir, d.sutun);
    return this.yerlesikCagir(hedef, hedefAdi, konumsal, adli, d, yerlesikParamAra, aliciIfadesi);
  }
  ortaklikAlanCagir(hedefAdi, kok, alici, konumsal, adli, d) {
    if (adli.length) {
      throw czh(`'${hedefAdi}' alan ortaklığı çağrısında adlı argüman kullanılamaz.`,
        { satir: d.satir, sutun: d.sutun, dosya: this.dosya, kaynak: this.kaynak, ipucu: `Örnek: nesne.${kok}_daş(diğer)` });
    }
    if (konumsal.length < 1) {
      throw czh(`'${hedefAdi}' en az 1 karşılaştırılacak değer bekler.`,
        { satir: d.satir, sutun: d.sutun, dosya: this.dosya, kaynak: this.kaynak, ipucu: `Örnek: nesne.${kok}_daş(diğer)` });
    }
    const v0 = alici.nitelikler.get(kok);
    for (const bi of konumsal) {
      if (bi instanceof Sozluk && !bi.modul) {
        throw czh(`Sözlükte nokta erişimi desteklenmiyor; sözlük["${kok}"] yaz.`,
          { satir: d.satir, sutun: d.sutun, dosya: this.dosya, kaynak: this.kaynak, ipucu: NOKTA_ERISIMI_IPUCU });
      }
      let vi;
      try { vi = this.nitelikAl(bi, kok); }
      catch (e) { if (czhMi(e)) throw this.konumEkle(e, d); throw e; }
      if (!islem(v0, "==", vi)) return false;
    }
    return true;
  }
  ortaklikIslevCagir(hedefAdi, kok, kokFn, adaylar, adli, d, ufcs) {
    if (adaylar.length < 2) {
      const ornek = ufcs ? `a.${kok}_daş(b)` : `${kok}_daş(a, b)`;
      throw czh(`'${hedefAdi}' en az 2 karşılaştırılacak değer bekler.`,
        { satir: d.satir, sutun: d.sutun, dosya: this.dosya, kaynak: this.kaynak, ipucu: `Örnek: ${ornek}` });
    }
    const v0 = this.hedefiCagir(kokFn, kok, [adaylar[0]], adli, d, true, null);
    for (let i = 1; i < adaylar.length; i++) {
      const vi = this.hedefiCagir(kokFn, kok, [adaylar[i]], adli, d, true, null);
      if (!islem(v0, "==", vi)) return false;
    }
    return true;
  }
  // ertele: hedef ve argümanlar hesaplanır, çağrı yapılmaz; onu sonra yapacak işlev döner ('arı başlat')
  z_IslevCagrisiDugumu(d, oncedenAlici = YOK, yakalananIlk = null, ertele = false) {
    let ufcsAlici = YOK, yerlesikParamAra = true, hedef, hedefAdi;
    if (d.hedef.tur === "DegiskenDugumu") {
      hedefAdi = d.hedef.ad;
      const b = this.ortam.bul(hedefAdi);
      if (!b.var) {
        const kok = ortaklikKoku(hedefAdi);
        if (kok !== null) {
          const kb = this.ortam.bul(kok);
          if (kb.var && cagrilabilirMi(kb.deger)) {
            const [konumsal, adli] = this.argumanlariDegerlendir(d);
            if (yakalananIlk !== null && konumsal.length) yakalananIlk.push(konumsal[0]);
            const cagri = () => this.ortaklikIslevCagir(hedefAdi, kok, kb.deger, konumsal, adli, d, false);
            return ertele ? cagri : cagri();
          }
        }
        hedef = this.degiskenOku(d.hedef, true);
      } else {
        hedef = b.deger;
      }
    } else if (d.hedef.tur === "NitelikErisimDugumu") {
      const alici = oncedenAlici !== YOK ? oncedenAlici : this.solDegerOku(d.hedef.hedef);
      hedefAdi = d.hedef.nitelik;
      if (alici instanceof Sozluk && !alici.modul) {
        const u = this.ortam.bul(hedefAdi);
        if (u.var && cagrilabilirMi(u.deger)) { hedef = u.deger; ufcsAlici = alici; yerlesikParamAra = true; }
        else {
          const kok = ortaklikKoku(hedefAdi);
          const kb = kok !== null ? this.ortam.bul(kok) : { var: false };
          if (kok !== null && kb.var && cagrilabilirMi(kb.deger)) {
            const [konumsal, adli] = this.argumanlariDegerlendir(d);
            const cagri = () => this.ortaklikIslevCagir(hedefAdi, kok, kb.deger, [alici, ...konumsal], adli, d, true);
            return ertele ? cagri : cagri();
          }
          if (hedefAdi === "eklen") {
            throw tanimsizAdHatasi(hedefAdi, null, d.hedef.satir, d.hedef.sutun, this.dosya, this.kaynak, true);
          }
          const aliciAdi = (d.hedef.hedef.tur === "DegiskenDugumu" ? d.hedef.hedef.ad : null) || "sözlük";
          throw this.konumEkle(czh(`Sözlükte nokta erişimi desteklenmiyor; ${aliciAdi}["${hedefAdi}"](...) yaz.`,
            { ipucu: this.noktaIpucu(hedefAdi, alici, true) }), d.hedef);
        }
      } else {
        try { hedef = this.nitelikAl(alici, hedefAdi); yerlesikParamAra = false; }
        catch (e) {
          if (!czhMi(e)) throw e;
          const u = this.ortam.bul(hedefAdi);
          if (alici instanceof Sozluk) {   // modül bir ad alanıdır: dışarıdaki işlev modülün kendisiyle çağrılmaz
            if (u.var && cagrilabilirMi(u.deger)) e.ipucu = modulDisiIpucu(hedefAdi);
            throw this.konumEkle(e, d.hedef);
          }
          if (u.var && cagrilabilirMi(u.deger)) { hedef = u.deger; ufcsAlici = alici; yerlesikParamAra = true; }
          else {
            const kok = ortaklikKoku(hedefAdi);
            if (kok !== null) {
              if (alici instanceof OrnekNesnesi && alici.nitelikler.has(kok)) {
                const [konumsal, adli] = this.argumanlariDegerlendir(d);
                const cagri = () => this.ortaklikAlanCagir(hedefAdi, kok, alici, konumsal, adli, d);
                return ertele ? cagri : cagri();
              }
              const kb = this.ortam.bul(kok);
              if (kb.var && cagrilabilirMi(kb.deger)) {
                const [konumsal, adli] = this.argumanlariDegerlendir(d);
                const cagri = () => this.ortaklikIslevCagir(hedefAdi, kok, kb.deger, [alici, ...konumsal], adli, d, true);
                return ertele ? cagri : cagri();
              }
            }
            if (hedefAdi === "eklen") {
              throw tanimsizAdHatasi(hedefAdi, null, d.hedef.satir, d.hedef.sutun, this.dosya, this.kaynak, true);
            }
            throw this.noktaHatasi(e, d.hedef, alici, true);
          }
        }
      }
    } else {
      hedef = this.yorumla(d.hedef);
      hedefAdi = "işlev";
    }
    if (!cagrilabilirMi(hedef)) {
      throw czh(islevDegilIletisi(hedefAdi, turAdi(hedef)),
        { satir: d.satir, sutun: d.sutun, dosya: this.dosya, kaynak: this.kaynak,
          ipucu: islevDegilIpucu(d.hedef.tur === "DegiskenDugumu" ? hedefAdi : null, turAdi(hedef), !d.argumanlar.length, ertele) });
    }
    const [kArgs, adli] = this.argumanlariDegerlendir(d);
    const konumsal = ufcsAlici === YOK ? kArgs : [ufcsAlici, ...kArgs];
    if (yakalananIlk !== null && konumsal.length) yakalananIlk.push(konumsal[0]);
    const aliciIfadesi = (d.hedef.tur === "NitelikErisimDugumu" && d.hedef.hedef.tur === "DegiskenDugumu") ? d.hedef.hedef.ad : null;
    if (ertele) return () => this.hedefiCagir(hedef, hedefAdi, konumsal, adli, d, yerlesikParamAra, aliciIfadesi);
    return this.hedefiCagir(hedef, hedefAdi, konumsal, adli, d, yerlesikParamAra, aliciIfadesi);
  }
  yerlesikCagir(hedef, hedefAdi, konumsal, adli, d, yerlesikParamAra, aliciIfadesi) {
    let bilgi = hedef.bilgi;
    if (bilgi === null && yerlesikParamAra && sahip(VERI.yerlesik_parametreleri, hedefAdi)) bilgi = [hedefAdi, VERI.yerlesik_parametreleri[hedefAdi]];
    let args;
    if (bilgi !== null) {
      const [asilAd, liste] = bilgi;
      const gercekAd = hedef.adlar.has(hedefAdi) ? hedefAdi : asilAd;  // iletide çağrıdaki ad (ör. en_kucuk, sil)
      const params = liste.map(p => p[0]);
      const vars = new Map();
      for (const [p, v] of liste) if (!(v && v.yok)) vars.set(p, () => varsayilanDegeri(v));
      const bag = parametreleriBagla(this, gercekAd, params, vars, konumsal, adli, d.satir, d.sutun, false);
      args = params.map(p => bag.get(p));
      if (hedef.imza && args.length > hedef.imza.p.length && !hedef.imza.v) ret("Yerleşik imzası parametre bilgisiyle uyuşmuyor");
    } else {
      if (adli.length) {
        throw czh(`'${hedefAdi}' yerleşik işlevi adlı argüman desteklemiyor.`, { satir: d.satir, sutun: d.sutun, dosya: this.dosya, kaynak: this.kaynak });
      }
      args = konumsal;
      const h = this.imzaUyusmazligi(hedef, hedefAdi, args, d, aliciIfadesi);
      if (h) throw h;
    }
    if (!hedef.uygula) ret(`'${hedef.adlar.has(hedefAdi) ? hedefAdi : [...hedef.adlar][0]}' yerleşik işlevi çevrimdışı motorda desteklenmiyor`);
    try { return hedef.uygula(this, args, hedefAdi); }
    catch (e) {
      if (e instanceof PHata && !e.satir) { e.satir = d.satir; e.sutun = d.sutun; e.dosya = this.dosya; e.kaynak = this.kaynak; }
      throw e;
    }
  }
  imzaUyusmazligi(hedef, hedefAdi, args, d, aliciIfadesi) {
    const imza = hedef.imza;
    if (!imza) ret("Yerleşik imza bilgisi yok");
    const poz = imza.p;
    const zorunlu = poz.filter(p => !p[1]);
    if (!((args.length > poz.length && !imza.v) || args.length < zorunlu.length)) return null;
    const verilen = args.length, beklenen = poz.length;
    let mesaj;
    if (beklenen === 0 && !imza.v) mesaj = `'${hedefAdi}' işlevi argüman almaz, ${verilen} argüman verildi.`;
    else if (args.length > beklenen && !imza.v) mesaj = `'${hedefAdi}' işlevi en fazla ${beklenen} parametre kabul ediyor, ancak ${verilen} verildi.`;
    else if (args.length < zorunlu.length) mesaj = `'${zorunlu[args.length][0]}' parametresine değer verilmedi.`;
    else mesaj = `'${hedefAdi}' işlevi ${beklenen} parametre bekliyor, ancak ${verilen} verildi.`;
    let ipucu = null;
    if (args.length && (Array.isArray(args[0]) || args[0] instanceof Sozluk || typeof args[0] === "string")) {
      let yerinde = sahip(VERI.cati_yerinde, hedefAdi) ? VERI.cati_yerinde[hedefAdi] : null;
      if (!yerinde) for (const ek of ["n", "l", "len", "leş", "les"]) {
        if (sahip(VERI.yerlesik_parametreleri, hedefAdi + ek)) { yerinde = hedefAdi + ek; break; }
      }
      if (yerinde) {
        const kolAdi = Array.isArray(args[0]) ? "Listeyi" : (args[0] instanceof Sozluk ? "Sözlüğü" : "Koleksiyonu");
        const eylem = hedefAdi.includes("temiz") ? "boşaltmak" : "değiştirmek";
        ipucu = `${kolAdi} yerinde ${eylem} için ${aliciIfadesi || "l"}.${yerinde}() yaz.`;
      }
    }
    return czh(mesaj, { satir: d.satir, sutun: d.sutun, dosya: this.dosya, kaynak: this.kaynak, ipucu });
  }
  varsayilanHesaplayicilari(f, haric) {
    const m = new Map();
    for (const p of Object.keys(f.varsayilanlar)) {
      if (p === haric) continue;
      const dugum = f.varsayilanlar[p];
      m.set(p, () => { const eski = this.ortam; try { this.ortam = f.kapanis; return this.yorumla(dugum); } finally { this.ortam = eski; } });
    }
    return m;
  }
  govdeCalistir(f, ortam) {
    const eski = this.ortam, eskiKoken = this.koken;
    if (++this.derinlik > DERINLIK_SINIRI) { this.derinlik--; ret("Çok derin özyineleme (çevrimdışı motor sınırı)"); }
    try {
      this.ortam = ortam;
      if (f.koken && f.koken !== eskiKoken) this.kokenAyarla(f.koken);
      for (const x of f.govde) this.calistir(x);
    } catch (e) {
      if (e instanceof DonusIadesi) return e.deger;
      throw e;
    } finally { this.ortam = eski; this.derinlik--; if (this.koken !== eskiKoken) this.kokenAyarla(eskiKoken); }
    return null;
  }
  kullaniciCagir(f, konumsal, adli, satir, sutun, ornek) {
    const bag = parametreleriBagla(this, f.ad, f.parametreler, this.varsayilanHesaplayicilari(f), konumsal, adli, satir, sutun, false);
    const yeni = new Ortam(f.kapanis, false);
    if (ornek !== undefined) { yeni.tanimla("bu", ornek); yeni.tanimla("kendisi", ornek); }  // alıcı açıkça yazılsa da iki ad
    for (const p of f.parametreler) yeni.tanimla(p, bag.get(p));
    return this.govdeCalistir(f, yeni);
  }
  bagliMetotCagir(m, konumsal, adli, satir, sutun) {
    const f = m.islev;
    const p = f.parametreler;
    if (p.length && (p[0] === "bu" || p[0] === "kendisi")) return this.kullaniciCagir(f, [m.ornek, ...konumsal], adli, satir, sutun, m.ornek);
    const bag = parametreleriBagla(this, f.ad, p, this.varsayilanHesaplayicilari(f), konumsal, adli, satir, sutun, false);
    const yeni = new Ortam(f.kapanis, false);
    yeni.tanimla("bu", m.ornek);
    yeni.tanimla("kendisi", m.ornek);
    for (const x of p) yeni.tanimla(x, bag.get(x));
    return this.govdeCalistir(f, yeni);
  }
  kurucuCagir(f, ornek, konumsal, adli, satir, sutun) {
    const ilkOrnek = f.parametreler.length && (f.parametreler[0] === "bu" || f.parametreler[0] === "kendisi");
    const hedefP = ilkOrnek ? f.parametreler.slice(1) : f.parametreler;
    const vars = this.varsayilanHesaplayicilari(f, ilkOrnek ? f.parametreler[0] : undefined);
    const bag = parametreleriBagla(this, f.ad, hedefP, vars, konumsal, adli, satir, sutun, false);
    const yeni = new Ortam(f.kapanis, false);
    yeni.tanimla("bu", ornek);
    yeni.tanimla("kendisi", ornek);
    if (ilkOrnek) yeni.tanimla(f.parametreler[0], ornek);
    for (const x of hedefP) yeni.tanimla(x, bag.get(x));
    this.govdeCalistir(f, yeni);
    return null;
  }
  kalipCagir(k, konumsal, adli, satir, sutun) {
    const ornek = new OrnekNesnesi(k);
    const eski = this.ortam, eskiKoken = this.koken;
    const oo = new Ortam(k.kapanis, true);
    oo.tanimla("bu", ornek);
    oo.tanimla("kendisi", ornek);
    try {
      this.ortam = oo;
      if (k.koken && k.koken !== eskiKoken) this.kokenAyarla(k.koken);
      const nt = ornek.nitelikler;
      k.alanDeyimleri.forEach((x, i) => {
        this.calistir(x);
        const alan = k.deyimAlanlari[i];
        if (oo.d.has(alan)) nt.set(alan, oo.d.get(alan));   // sonraki alanların başlangıç değeri 'bu.<alan>' diye de okuyabilir
      });
      for (const [ad, v] of oo.d) if (ad !== "bu" && ad !== "kendisi") nt.set(ad, kopya(nt.has(ad) ? nt.get(ad) : v));
    } finally { this.ortam = eski; if (this.koken !== eskiKoken) this.kokenAyarla(eskiKoken); }
    let kurucu = null;
    for (const ad of KURUCU_ADLARI) {
      if (k.metotlar.has(ad)) { kurucu = k.metotlar.get(ad); break; }
    }
    if (kurucu) this.kurucuCagir(kurucu, ornek, konumsal, adli, satir, sutun);
    else {
      const bag = parametreleriBagla(this, k.ad, k.alanAdlari, null, konumsal, adli, satir, sutun, true, false);
      for (const [p, v] of bag) ornek.nitelikler.set(p, v);
    }
    return ornek;
  }
  yerlesikGeriCagir(f, args) {   // yerleşik işlev başka bir yerleşik içinden: hatanın yeri dıştaki çağrıdır
    return this.yerlesikCagir(f, f.bilgi ? f.bilgi[0] : f.anahtar, args, [], { satir: 0, sutun: 0 }, false, null);
  }
  geriCagir(f, args) {   // yerleşiğin aldığı işlevi çağırır (Python: islev(oge))
    if (f instanceof KullaniciIslevi) return this.kullaniciCagir(f, args, [], 0, 0);
    if (f instanceof BagliMetot) return this.bagliMetotCagir(f, args, [], 0, 0);
    if (f instanceof KalipNesnesi) return this.kalipCagir(f, args, [], 0, 0);
    if (f instanceof YerlesikIslev) return this.yerlesikGeriCagir(f, args);
    ret("Desteklenmeyen çağrılabilir değer");
  }
  ariBaslat(is, ad) {   // tarayıcıda iş parçacığı yok: arı, başlatıldığı yerde işini bitirir
    const g = new AriGorevi(ad);
    try { g.sonuc = is(); }
    catch (e) { if (e instanceof PHata) g.hata = e; else throw e; }
    return g;
  }
  z_KisaIslevDugumu(d) {
    return new KullaniciIslevi("isimsiz", d.parametreler, [D.Dondur(d.govde, d.satir, d.sutun)], this.ortam, d.varsayilanlar, this.koken);
  }
  z_DilimDugumu(d) {
    const h = this.yorumla(d.hedef);
    const b = d.baslangic !== null ? this.yorumla(d.baslangic) : null;
    const e = d.bitis !== null ? this.yorumla(d.bitis) : null;
    const a = d.adim !== null ? this.yorumla(d.adim) : null;
    return this.konumlu(d, () => dilim(h, b, e, a));
  }
  z_IndeksErisimDugumu(d) {
    const h = this.yorumla(d.hedef);
    const i = this.yorumla(d.indeks);
    return this.konumlu(d, () => siraAl(h, i));
  }
  z_NitelikErisimDugumu(d) { return this.nitelikOku(d, this.yorumla(d.hedef)); }
  // --- deyimler ---
  z_AtamaDugumu(d) {
    const ust = { satir: d.satir, sutun: d.sutun, dosya: this.dosya, kaynak: this.kaynak };
    if (d.hedef.tur === "DegiskenDugumu") {
      const ad = d.hedef.ad;
      let yeni;
      if (d.islec === "=") { this.kapsamUyarisiDenetle(ad, d.satir); yeni = this.yorumla(d.deger); }
      else {
        const eskiD = this.ortam.getir(ad, this, d.hedef.satir, d.hedef.sutun, false);
        const v = this.yorumla(d.deger);
        yeni = this.bilesikAtamaDegeri(eskiD, d, v);
      }
      this.ortam.ata(ad, yeni, this, d.satir, d.sutun);
      return yeni;
    }
    if (d.hedef.tur === "NitelikErisimDugumu") {
      const nesne = this.yorumla(d.hedef.hedef);
      const nit = d.hedef.nitelik;
      if (nesne instanceof Sozluk && !nesne.modul) {
        const aliciAdi = (d.hedef.hedef.tur === "DegiskenDugumu" ? d.hedef.hedef.ad : null) || "sözlük";
        throw this.konumEkle(czh(`Sözlükte nokta erişimi desteklenmiyor; ${aliciAdi}["${nit}"] yaz.`,
          { ipucu: NOKTA_ERISIMI_IPUCU }), d);
      }
      return this.konumlu(d, () => {
        if (d.islec === "=") { const v = this.yorumla(d.deger); return this.nitelikAta(nesne, nit, v); }
        // 0.7.0: modül (ModulNesnesi) dahil hepsi nitelik_al ile okunur (yorumlayici.py ile aynı)
        const eskiD = this.nitelikAl(nesne, nit);
        const v = this.yorumla(d.deger);
        return this.nitelikAta(nesne, nit, this.bilesikAtamaDegeri(eskiD, d, v));
      });
    }
    if (d.hedef.tur === "IndeksErisimDugumu") {
      const kol = this.yorumla(d.hedef.hedef);
      const idx = this.yorumla(d.hedef.indeks);
      let yeni;
      if (kol instanceof Sozluk) {
        if (d.islec === "=") yeni = this.yorumla(d.deger);
        else {
          let varMi;
          try { varMi = sozlukteVarMi(kol, idx); }
          catch (e) { if (czhMi(e)) throw this.konumEkle(e, d); throw e; }
          if (!varMi) throw this.konumEkle(czh(`'${metne(idx)}' anahtarı sözlükte bulunmadığından '${d.islec}' işlemi yapılamaz.`, { satir: d.satir }), d);
          const eskiD = kol.al(idx);
          const v = this.yorumla(d.deger);
          yeni = this.bilesikAtamaDegeri(eskiD, d, v);
        }
        return this.konumlu(d, () => { siraAta(kol, idx, yeni); return yeni; });
      }
      if (d.islec === "=") yeni = this.yorumla(d.deger);
      else {
        const eskiD = this.konumlu(d, () => siraAl(kol, idx));
        const v = this.yorumla(d.deger);
        yeni = this.bilesikAtamaDegeri(eskiD, d, v);
      }
      return this.konumlu(d, () => { siraAta(kol, idx, yeni); return yeni; });
    }
    void ust;
    ret("Geçersiz atama hedefi");
  }
  bilesikAtamaDegeri(eski, d, deger) {
    if (!["+=", "-=", "*=", "/=", "//=", "%=", "**="].includes(d.islec)) throw czh(`Geçersiz atama işleci: ${d.islec}`, { satir: d.satir });
    return this.islemUygula(eski, d.islec.slice(0, -1), deger, d);
  }
  z_DegiskenTanimDugumu(d) {
    const v = d.deger !== null ? this.yorumla(d.deger) : null;
    this.ortam.tanimla(d.ad, v, d.sabit, this, d.satir, d.sutun);
    return v;
  }
  z_CokluAtamaDugumu(d) {   // önce bütün sağ taraf, sonra hedefler soldan sağa (yorumlayici.py ile aynı)
    let degerler;
    if (d.degerler.length === 1) {
      const ham = this.yorumla(d.degerler[0]);
      degerler = this.konumlu(d, () => siraCoz(ham, d.hedefler.length));
    } else {
      degerler = [];
      for (const v of d.degerler) degerler.push(this.yorumla(v));
    }
    for (let i = 0; i < d.hedefler.length; i++) {
      const hedef = d.hedefler[i], val = degerler[i];
      if (d.degisken_tanimi) this.ortam.tanimla(hedef.ad, val, d.sabit, this, hedef.satir, hedef.sutun);
      else if (hedef.tur === "DegiskenDugumu") {
        this.kapsamUyarisiDenetle(hedef.ad, hedef.satir);
        this.ortam.ata(hedef.ad, val, this, hedef.satir, hedef.sutun);
      } else if (hedef.tur === "NitelikErisimDugumu") {
        const nesne = this.yorumla(hedef.hedef);
        const nit = hedef.nitelik;
        if (nesne instanceof Sozluk && !nesne.modul) {
          const aliciAdi = (hedef.hedef.tur === "DegiskenDugumu" ? hedef.hedef.ad : null) || "sözlük";
          throw this.konumEkle(czh(`Sözlükte nokta erişimi desteklenmiyor; ${aliciAdi}["${nit}"] yaz.`,
            { ipucu: NOKTA_ERISIMI_IPUCU }), hedef);
        }
        this.konumlu(hedef, () => this.nitelikAta(nesne, nit, val));
      } else if (hedef.tur === "IndeksErisimDugumu") {
        const kol = this.yorumla(hedef.hedef);
        const idx = this.yorumla(hedef.indeks);
        this.konumlu(hedef, () => siraAta(kol, idx, val));
      } else ret("Geçersiz çoklu atama hedefi");
    }
    return null;
  }
  z_EgerDugumu(d) {
    if (dogruMu(this.yorumla(d.kosul))) { this.blokCalistir(d.govde); return null; }
    for (const [k, g] of d.degilse_egerler) {
      if (dogruMu(this.yorumla(k))) { this.blokCalistir(g); return null; }
    }
    this.blokCalistir(d.degilse_govde);
    return null;
  }
  z_IkenDugumu(d) {
    while (dogruMu(this.yorumla(d.kosul))) { if (this.dongu(d.govde)) break; }
    return null;
  }
  z_KezTekrarlaDugumu(d) {
    const v = this.yorumla(d.adet);
    const adet = this.konumlu(d, () => {
      const t = tamsayiyaDonustur(v);
      if (t === null) throw czh("Tekrar sayısı tam sayı olmalı.", islenenIpucu([v]));
      return t > 0n ? t : 0n;
    });
    for (let i = 0n; i < adet; i++) { if (this.dongu(d.govde)) break; }
    return null;
  }
  z_OlanaKadarDugumu(d) {
    while (!dogruMu(this.yorumla(d.kosul))) { if (this.dongu(d.govde)) break; }
    return null;
  }
  z_SurekliTekrarlaDugumu(d) {
    for (;;) {
      if (++this.adim > this.adimSiniri) throw new ZamanAsimi(d);
      if (this.dongu(d.govde)) break;
    }
    return null;
  }
  z_IcinDugumu(d) {
    const bas = this.yorumla(d.baslangic);
    const bit = this.yorumla(d.bitis);
    const adm = d.adim !== null ? this.yorumla(d.adim) : 1n;
    const { b, e, a } = this.konumlu(d, () => araliktaDegerler(bas, bit, adm));
    const ortam = this.ortam;
    const devamMi = (i) => (a > 0n ? (b <= e && i <= e) : (b >= e && i >= e));
    for (let i = b; devamMi(i); i += a) {
      this.kapsamUyarisiDenetle(d.degisken_adi, d.satir);
      ortam.ata(d.degisken_adi, i, this, d.satir, d.sutun);
      if (this.dongu(d.govde)) break;
    }
    return null;
  }
  z_HerDugumu(d) {
    const kol = this.yorumla(d.dizi_ifadesi);
    if (d.degisken_adi2 !== null) {
      const ogeler = this.konumlu(d, () => this.gezIkiliOgeleri(kol));
      this.konumlu(d, () => {
        for (const [k, v] of ogeler()) {
          this.kapsamUyarisiDenetle(d.degisken_adi, d.satir);
          this.ortam.ata(d.degisken_adi, k, this, d.satir, d.sutun);
          this.kapsamUyarisiDenetle(d.degisken_adi2, d.satir);
          this.ortam.ata(d.degisken_adi2, v, this, d.satir, d.sutun);
          if (this.dongu(d.govde)) break;
        }
      });
    } else {
      const ogeler = this.konumlu(d, () => this.gezOgeleri(kol));
      this.konumlu(d, () => {
        for (const e of ogeler()) {
          this.kapsamUyarisiDenetle(d.degisken_adi, d.satir);
          this.ortam.ata(d.degisken_adi, e, this, d.satir, d.sutun);
          if (this.dongu(d.govde)) break;
        }
      });
    }
    return null;
  }
  secimDeseniEslesirMi(h, desen) {
    const tekler = desen.tur === "CokluDesenDugumu" ? desen.desenler : [desen];
    for (const tek of tekler) {
      if (tek.tur === "AralikDeseniDugumu") {
        const bas = this.yorumla(tek.baslangic);
        const bit = this.yorumla(tek.bitis);
        if (this.konumlu(tek, () => secimAralikEslesirMi(h, bas, bit))) return true;
      } else if (pyEsit(h, this.yorumla(tek))) return true;
    }
    return false;
  }
  z_SecimDugumu(d) {
    const h = this.yorumla(d.hedef);
    let eslesti = false;
    for (const [dd, g] of d.durumlar) {
      if (this.secimDeseniEslesirMi(h, dd)) { eslesti = true; this.blokCalistir(g); break; }
    }
    if (!eslesti && d.varsayilan.length) this.blokCalistir(d.varsayilan);
    return null;
  }
  z_SecimIfadesiDugumu(d) {
    const h = this.yorumla(d.hedef);
    for (const [desen, v] of d.durumlar) if (this.secimDeseniEslesirMi(h, desen)) return this.yorumla(v);
    return this.yorumla(d.varsayilan);
  }
  z_DeneDugumu(d) {
    try { this.blokCalistir(d.dene_govde); }
    catch (e) {
      if (e instanceof DonusIadesi || e === KIR || e === DEVAM || e instanceof ZamanAsimi || e instanceof Desteklenmiyor) throw e;
      if (e instanceof PHata) {
        // Hata değişkeni bloğa yereldir ('olmazsa h =>' gibi; yorumlayici._yakala_govdesini_calistir)
        const eski = this.ortam;
        this.ortam = new YakalaOrtami(eski, d.hata_degiskeni, e.mesaj);
        try { this.blokCalistir(d.yakala_govde); }
        finally { this.ortam = eski; }
        return null;
      }
      if (e instanceof RangeError) ret("Yığın sınırı aşıldı");
      throw e;
    }
    return null;
  }
  z_SuresinceDugumu(d) {   // blok nasıl biterse bitsin (hata, döndür, kır, devam) nesnenin varsa bırakılınca() metodu çağrılır
    const kaynak = this.yorumla(d.kaynak);
    const birak = () => {
      const metotlar = kaynak instanceof OrnekNesnesi ? kaynak.kalip.metotlar : new Map();
      const ad = ["bırakılınca", "birakilinca"].find((a) => metotlar.has(a));
      if (ad) this.bagliMetotCagir(new BagliMetot(kaynak, metotlar.get(ad)), [], [], d.satir, d.sutun);
    };
    const eski = this.ortam;
    this.ortam = new YakalaOrtami(eski, d.ad, kaynak);
    try { this.blokCalistir(d.govde); }
    catch (e) {
      this.ortam = eski;
      if (e instanceof RangeError) ret("Yığın sınırı aşıldı");
      if (!(e instanceof Desteklenmiyor)) birak();
      throw e;
    }
    this.ortam = eski;
    birak();
    return null;
  }
  z_OlmazsaDugumu(d) {
    if (d.kip === "dondur" && this.derinlik === 0) {
      throw czh("'olmazsa döndür' yalnızca işlev içinde kullanılabilir.", {
        satir: d.satir, sutun: d.sutun, dosya: this.dosya, kaynak: this.kaynak,
        ipucu: "Üst düzeyde varsayılan değer ('olmazsa değer') veya hata yakalama ('olmazsa h => ...') kullan.",
      });
    }
    try {
      return this.yorumla(d.sol);
    } catch (e) {
      if (e instanceof DonusIadesi || e === KIR || e === DEVAM || e instanceof ZamanAsimi || e instanceof Desteklenmiyor) throw e;
      if (e instanceof PHata) {
        if (d.kip === "dondur") throw new DonusIadesi(null);
        if (d.kip === "varsayilan") return this.yorumla(d.sag);
        if (d.kip === "yakala") {
          const yeni = new Ortam(this.ortam, false);
          yeni.tanimla(d.hata_adi, e.mesaj, true, this, d.satir, d.sutun);
          const eski = this.ortam;
          try { this.ortam = yeni; return this.yorumla(d.sag); }
          finally { this.ortam = eski; }
        }
      }
      if (e instanceof RangeError) ret("Yığın sınırı aşıldı");
      throw e;
    }
  }
  z_KullanDugumu(d) {
    const hedef = this.yorumla(d.hedef);
    const hedefStr = pyStrip(pyStr(hedef));
    if (hedefStr !== "cizim" && hedefStr !== "çizim") {
      throw czh(`Web oyun alanında '${hedefStr}' kovanı yüklenemez; yalnızca dahili "cizim" kovanı kullanılabilir.`,
        { satir: d.satir ? d.satir : null, sutun: d.sutun ? d.sutun : null, dosya: this.dosya, kaynak: this.kaynak,
          ipucu: "Kendi .bal kovanlarını bilgisayarında çalıştır: python3 ana.py program.bal" });
    }
    const modul = cizimModulu(this);
    if (d.takma_ad) this.ortam.tanimla(d.takma_ad, modul, false, this, d.satir, d.sutun);
    else {
      for (const [k, v] of modul.m.values()) this.ortam.tanimla(k, v, false, this, d.satir, d.sutun);
      for (const ad of ["cizim", "çizim"]) this.ortam.tanimla(ad, modul, false, this, d.satir, d.sutun);
    }
    return modul;
  }
  z_IslevTanimDugumu(d) {
    const f = new KullaniciIslevi(d.ad, d.parametreler, d.govde, this.ortam, d.varsayilanlar, this.koken);
    this.ortam.tanimla(d.ad, f, false, this, d.satir, d.sutun);
    return f;
  }
  z_DondurDugumu(d) {
    const v = d.deger !== null ? this.yorumla(d.deger) : null;
    throw new DonusIadesi(v);
  }
  z_SozlesmeDugumu(d) {   // yorumlayici._ziyaret_SozlesmeDugumu
    if (dogruMu(this.yorumla(d.kosul))) return null;
    let m = "Sözleşme sağlanmadı.";
    if (d.mesaj !== null) { m = this.yorumla(d.mesaj); if (typeof m !== "string") m = metne(m); }
    throw this.konumEkle(new PHata("DogrulamaHatasi", m), d);
  }
  z_KirDugumu() { throw KIR; }
  z_DevamDugumu() { throw DEVAM; }
  z_IfadeDeyimiDugumu(d) { return this.yorumla(d.ifade); }
  z_OrneklerDugumu() { return null; }
  z_KumeDugumu(d) {   // yorumlayici._ziyaret_KumeDugumu
    const k = new Kume();
    for (const e of d.elemanlar) { const v = this.yorumla(e); this.konumlu(e, () => k.ekle(v)); }
    return k;
  }   // 'örnekler:' normal çalışmada hesaplanmaz (petek test çalıştırır)
  z_KalipTanimDugumu(d) {
    const metotlar = new Map();
    for (const m of d.metotlar) metotlar.set(m.ad, new KullaniciIslevi(m.ad, m.parametreler, m.govde, this.ortam, m.varsayilanlar, this.koken));
    const k = new KalipNesnesi(d.ad, d.alanlar, metotlar, this.ortam, this.koken, d.eklenen_alanlar);
    this.ortam.tanimla(d.ad, k, false, this, d.satir, d.sutun);
    return k;
  }
  z_AriGorevDugumu(d) {
    let c = d.cagri;
    if (c.tur === "EngelliCagriDugumu") {
      if (dogruMu(this.yorumla(c.kosul))) return null;
      c = c.cagri;
    }
    return this.ariBaslat(this.z_IslevCagrisiDugumu(c, YOK, null, true), c.hedef.ad || c.hedef.nitelik || "işçi_arı");
  }
  ciktiMetni() {
    let c = this.stdout.join("");
    const e = this.stderr.join("");
    if (e) c = c ? c + "\n" + e : e;
    return c;
  }
}

// ===========================================================================
// 8. Python float yardımcıları (cizim.py için)
// ===========================================================================

function kesinOndalik(x) {     // double -> {isaret, k, us} (kesin)
  const dv = new DataView(new ArrayBuffer(8));
  dv.setFloat64(0, x);
  const hi = dv.getUint32(0), lo = dv.getUint32(4);
  const isaret = hi >>> 31;
  const usBit = (hi >>> 20) & 0x7ff;
  let mant = (BigInt(hi & 0xfffff) << 32n) | BigInt(lo);
  let e2;
  if (usBit === 0) e2 = -1074; else { mant |= 1n << 52n; e2 = usBit - 1075; }
  if (e2 >= 0) return { isaret, k: mant << BigInt(e2), us: 0 };
  return { isaret, k: mant * (5n ** BigInt(-e2)), us: e2 };
}
function yarimCiftYuvarla(k, us, hedefUs) {   // k*10^us -> hedefUs basamağına (ROUND_HALF_EVEN), tamsayı katsayı
  if (us >= hedefUs) return k * (10n ** BigInt(us - hedefUs));
  const bol = 10n ** BigInt(hedefUs - us);
  let q = k / bol;
  const r = k % bol;
  const yarim = bol / 2n;
  if (r > yarim || (r === yarim && q % 2n === 1n)) q += 1n;
  return q;
}
function pyFormatF(x, nd) {    // format(x, f".{nd}f")
  if (!Number.isFinite(x)) ret("Sonsuz/NaN koordinat");
  const { isaret, k, us } = kesinOndalik(x);
  const q = yarimCiftYuvarla(k, us, -nd).toString().padStart(nd + 1, "0");
  const s = nd > 0 ? q.slice(0, q.length - nd) + "." + q.slice(q.length - nd) : q;
  return (isaret ? "-" : "") + s;
}
function pyRound(x, nd) {      // round(float, nd)
  if (!Number.isFinite(x)) return x;
  const { isaret, k, us } = kesinOndalik(x);
  const q = yarimCiftYuvarla(k, us, -nd);
  return Number(`${isaret ? "-" : ""}${q}e${-nd}`);
}
function pyFloatRepr(x) {      // repr(float)
  if (Number.isNaN(x)) return "nan";
  if (!Number.isFinite(x)) return x > 0 ? "inf" : "-inf";
  if (x === 0) return Object.is(x, -0) ? "-0.0" : "0.0";
  const isaret = x < 0 ? "-" : "";
  const [m, ex] = Math.abs(x).toExponential().split("e");
  const rakam = m.replace(".", "");
  const us = parseInt(ex, 10);
  if (us >= -4 && us < 16) {
    let s;
    if (us >= 0) {
      if (rakam.length <= us + 1) s = rakam + "0".repeat(us + 1 - rakam.length) + ".0";
      else s = rakam.slice(0, us + 1) + "." + rakam.slice(us + 1);
    } else s = "0." + "0".repeat(-us - 1) + rakam;
    return isaret + s;
  }
  const mant = rakam[0] + (rakam.length > 1 ? "." + rakam.slice(1) : "");
  return isaret + mant + "e" + (us < 0 ? "-" : "+") + String(Math.abs(us)).padStart(2, "0");
}
function ondalikPyMetinden(s) {   // Decimal(repr(float))
  const m = /^(-?)([0-9]+)(?:\.([0-9]*))?(?:e([+-][0-9]+))?$/.exec(s);
  if (!m) ret("Beklenmeyen sayı biçimi");
  const kesir = m[3] || "";
  return new Ondalik(m[1] ? 1 : 0, BigInt(m[2] + kesir), (m[4] ? parseInt(m[4], 10) : 0) - kesir.length);
}
function petekSayisi(val) {    // cizim._to_petek_sayi
  const d = ondalikPyMetinden(pyFloatRepr(pyRound(val, 10)));
  if (ondalikTamMi(d)) return ondalikKesik(d);
  return d;
}
function pyFloat(v) {          // float(x)
  if (typeof v === "boolean") return v ? 1 : 0;
  if (typeof v === "bigint") { const n = Number(v); if (!Number.isFinite(n)) ret("Float'a sığmayan tamsayı"); return n; }
  if (v instanceof Ondalik) {
    const n = Number(`${v.isaret ? "-" : ""}${v.k}e${v.us}`);
    if (!Number.isFinite(n)) ret("Float'a sığmayan sayı");
    return n;
  }
  ret("Çizim işlevine sayı olmayan değer (Python float())");
}
function pyFmod360(a) {
  let m = a % 360;
  if (m !== 0) { if (m < 0) m += 360; } else m = 0;
  return m;
}

// ===========================================================================
// 9. Arı Çizim (cizim.py: AriCizim)
// ===========================================================================

const DERECE_RADYAN = Math.PI / 180.0;
const GECERLI_RENK_RE = /^(?:#(?:[0-9a-fA-F]{3,4}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})|rgb\([ \t\n\r\f\v]*\d{1,3}[ \t\n\r\f\v]*,[ \t\n\r\f\v]*\d{1,3}[ \t\n\r\f\v]*,[ \t\n\r\f\v]*\d{1,3}[ \t\n\r\f\v]*\))$/;
const CIZIM_EN_UZAK = 1e100, GOZ_PAYI = 1e-9;

function cizimSayisi(deger, ad) {   // cizim._cizim_sayisi: sayı yazan metin de olur
  let v = deger;
  if (typeof deger === "string" || deger instanceof Kesir) {
    try { v = yerlesikSayi(deger); }
    catch (e) { if (!czhMi(e)) throw e; v = null; }
  }
  if (!sayiMi(v)) {
    throw czh(`'${ad}' bir sayı bekliyor, ${turAdi(deger)} verildi.`, { ipucu: ad === "git" ? "Örnek: git(100, 50)" : `Örnek: ${ad}(50)` });
  }
  const x = v instanceof Ondalik ? Number(`${v.isaret ? "-" : ""}${v.k}e${v.us}`) : Number(v);
  if (!Number.isFinite(x)) throw czh(`'${ad}' için verilen sayı çok büyük.`);
  return x;
}
function ekranBoyutu(deger, ad) {   // cizim._ekran_boyutu
  const boyut = tamsayiyaDonustur(deger);
  if (boyut === null || boyut < 1n || boyut > 500n) {
    const verilen = (sayiMi(deger) && typeof deger !== "boolean") || deger instanceof Kesir ? metne(deger) : turAdi(deger);
    throw czh(`'ekrana_çiz' için ${ad} 1 ile 500 arasında bir tam sayı olmalıdır, ${verilen} verildi.`, { ipucu: "Örnek: ekrana_çiz(45, 18)" });
  }
  return Number(boyut);
}

class AriCizim {
  constructor() { this.sifirla(); }
  sifirla() {
    this.x = 0.0; this.y = 0.0; this.yon = 90.0; this.kalem = true;
    this.renk = "#FFB300"; this.kalinlik = 2.0;
    this.cizgiler = []; this.noktalar = [[0.0, 0.0]];
  }
  konum() { return [petekSayisi(this.x), petekSayisi(this.y)]; }
  tasi(x, y, ad) {
    if (!(Math.abs(x) <= CIZIM_EN_UZAK && Math.abs(y) <= CIZIM_EN_UZAK)) throw czh(`'${ad}' için verilen sayı çok büyük.`);
    if (this.kalem) { this.cizgiler.push([this.x, this.y, x, y, this.renk, this.kalinlik]); this.noktalar.push([x, y]); }
    this.x = x; this.y = y;
  }
  ilerle(adim, ad) {
    const rad = this.yon * DERECE_RADYAN;
    this.tasi(this.x + adim * Math.cos(rad), this.y + adim * Math.sin(rad), ad);
    this.x = pyRound(this.x, 4);
    this.y = pyRound(this.y, 4);
    return this.konum();
  }
  don(derece) { this.yon = pyFmod360(this.yon + derece); return petekSayisi(this.yon); }
  petekCiz(kenar) {
    for (let i = 0; i < 6; i++) { this.ilerle(kenar, "petek_çiz"); this.don(-60); }
    return this.konum();
  }
  renkAyarla(renkAdi) {
    const metin = metne(renkAdi);
    const ad = pyStrip(asciiKatla(metin));
    if (sahip(VERI.renkler, ad)) this.renk = VERI.renkler[ad];
    else if (VERI.svg_renkleri.includes(ad)) this.renk = ad;
    else if (GECERLI_RENK_RE.test(pyStrip(metin))) this.renk = pyStrip(metin);
    else {
      throw czh(`'${metin}' geçerli bir renk değil.`,
        { ipucu: "Türkçe bir renk adı (altın, mavi, kırmızı...), '#FFB300' gibi bir kod veya 'rgb(255, 179, 0)' kullan." });
    }
    return this.renk;
  }
  git(x, y) {
    const fx = cizimSayisi(x, "git"), fy = cizimSayisi(y, "git");
    this.tasi(fx, fy, "git");
    return this.konum();
  }
  ekranaCiz(genislik, yukseklik) {
    genislik = ekranBoyutu(genislik, "genişlik"); yukseklik = ekranBoyutu(yukseklik, "yükseklik");
    if (!this.cizgiler.length) return "[Arı Çizim] Henüz çizilmiş bir çizgi yok.\n";
    let minX = Infinity, maxX = -Infinity, minY = Infinity, maxY = -Infinity;
    for (const [x1, y1, x2, y2] of this.cizgiler) {
      minX = Math.min(minX, x1, x2); maxX = Math.max(maxX, x1, x2);
      minY = Math.min(minY, y1, y2); maxY = Math.max(maxY, y1, y2);
    }
    const dx = Math.max(1, maxX - minX), dy = Math.max(1, maxY - minY);
    const izgara = Array.from({ length: yukseklik }, () => new Array(genislik).fill(" "));
    const koy = (x, y, im) => {
      const gx = Math.trunc(((x - minX) / dx) * (genislik - 1) + GOZ_PAYI), gy = Math.trunc(((maxY - y) / dy) * (yukseklik - 1) + GOZ_PAYI);
      izgara[Math.max(0, Math.min(yukseklik - 1, gy))][Math.max(0, Math.min(genislik - 1, gx))] = im;
    };
    const ustSinir = 4 * (genislik + yukseklik);
    for (const [x1, y1, x2, y2] of this.cizgiler) {
      const mesafe = Math.max(1, Math.min(ustSinir, Math.trunc(Math.hypot(x2 - x1, y2 - y1) + GOZ_PAYI)));
      for (let adim = 0; adim <= mesafe; adim++) {
        const t = adim / mesafe;
        koy(x1 + t * (x2 - x1), y1 + t * (y2 - y1), "✦");
      }
    }
    koy(this.x, this.y, "🐝");
    const cizgi = "─".repeat(genislik);
    return `┌${cizgi}┐\n${izgara.map(s => `│${s.join("")}│\n`).join("")}└${cizgi}┘\n`;
  }
  svgUret() {
    let tumX, tumY;
    if (!this.cizgiler.length && !this.noktalar.length) { tumX = [0.0]; tumY = [0.0]; }
    else {
      tumX = [...this.noktalar.map(p => p[0]), ...this.cizgiler.map(c => c[0]), ...this.cizgiler.map(c => c[2])];
      tumY = [...this.noktalar.map(p => p[1]), ...this.cizgiler.map(c => c[1]), ...this.cizgiler.map(c => c[3])];
    }
    const enK = a => a.reduce((m, v) => (v < m ? v : m), a[0]);
    const enB = a => a.reduce((m, v) => (v > m ? v : m), a[0]);
    // Kenar payı, çizgi, parıltı ve arı çizimle aynı oranda büyür (cizim.py ile birebir)
    const olcek = Math.max(200, enB(tumX) - enK(tumX) + 80, enB(tumY) - enK(tumY) + 80) / 200;
    const pay = 40 * olcek;
    const minX = enK(tumX) - pay, maxX = enB(tumX) + pay, minY = enK(tumY) - pay, maxY = enB(tumY) + pay;
    const alan = v => pyFloatRepr(pyRound(v, 4));  // sinüs ile kosinüsün son basamağı motordan motora değişir
    const gF = maxX - minX, yF = maxY - minY;
    const genislik = gF > 200 ? alan(gF) : "200";
    const yukseklik = yF > 200 ? alan(yF) : "200";
    const svgY = v => maxY - (v - minY);
    // Parıltı tek grupta, bölgesi bütün çizim alanı: çizgi başına objectBoundingBox süzgeci yatay/dikey çizgileri siliyordu
    const s = [
      `<svg xmlns="http://www.w3.org/2000/svg" viewBox="${alan(minX)} ${alan(minY)} ${genislik} ${yukseklik}" width="100%" height="100%" style="background: #18181B; border-radius: 12px; font-family: sans-serif;">`,
      `  <defs>`,
      `    <filter id="glow" filterUnits="userSpaceOnUse" x="${alan(minX)}" y="${alan(minY)}" width="${genislik}" height="${yukseklik}">`,
      `      <feGaussianBlur stdDeviation="${pyFormatF(3 * olcek, 2)}" result="glow"/>`,
      `      <feMerge><feMergeNode in="glow"/><feMergeNode in="SourceGraphic"/></feMerge>`,
      `    </filter>`,
      `  </defs>`,
      `  <!-- Petek Çizim Çizgileri -->`,
      `  <g filter="url(#glow)" stroke-linecap="round">`,
    ];
    for (const [x1, y1, x2, y2, renk, kal] of this.cizgiler) {
      s.push(`    <line x1="${pyFormatF(x1, 2)}" y1="${pyFormatF(svgY(y1), 2)}" x2="${pyFormatF(x2, 2)}" y2="${pyFormatF(svgY(y2), 2)}" ` +
        `stroke="${renk}" stroke-width="${pyFormatF(kal * olcek, 2)}" />`);
    }
    s.push("  </g>");
    s.push(`  <text x="${pyFormatF(this.x, 2)}" y="${pyFormatF(svgY(this.y), 2)}" font-size="${pyFormatF(24 * olcek, 2)}" text-anchor="middle" dominant-baseline="central">🐝</text>`);
    s.push("</svg>");
    return s.join("\n");
  }
}

// ===========================================================================
// 10. Yerleşik işlevler (yerlesik.py)
// ===========================================================================

function varsayilanDegeri(v) {
  if (v === null || typeof v === "boolean" || typeof v === "string") return v;
  if (v.tam !== undefined) return BigInt(v.tam);
  if (v.ondalik !== undefined) return ondalikMetinden(v.ondalik);
  if (v.verilmedi) return undefined;
  ret("Bilinmeyen varsayılan değer");
}
function ikiKume(a, b, islevAdi) {   // yerlesik._iki_kume
  for (const x of [a, b]) {
    if (!(x instanceof Kume)) {
      throw czh(`'${islevAdi}' işlevi iki küme ister, ${turAdi(x)} verildi.`, { ipucu: `Diziyi önce kümeye çevir: ${islevAdi}(küme(dizi), B)` });
    }
  }
}
function diziOgeleri(kol, islevAdi) {
  if (Array.isArray(kol)) return kol.slice();
  if (kol instanceof Kume) return kol.ogeler();
  if (typeof kol === "string") return kp(kol);
  let ipucu = `'${islevAdi}()' dizi veya metin ile kullanılır.`;
  if (kol instanceof Sozluk) ipucu += " Sözlükler için anahtarlar(sözlük) veya değerler(sözlük) kullanabilirsin.";
  throw czh(`${turAdi(kol)} türü üzerinde '${islevAdi}' yapılamaz.`, { ipucu });
}
function islevMiKontrol(islev, islevAdi, ornek) {
  if (!cagrilabilirMi(islev)) {
    throw czh(`'${islevAdi}' işlevinin ikinci argümanı bir işlev olmalıdır, ${turAdi(islev)} verildi.`, { ipucu: `Örnek: ${ornek}` });
  }
}
// yerlesik_sirala: anahtarlar (yoksa öğelerin kendisi) sıralanır, öğeler aynı sırayla döner; eşitler yerini korur
function siraliKopya(ogeler, ters, anahtarlar = ogeler) {
  if (ogeler.length < 2) return ogeler.slice();
  const turler = new Set(anahtarlar.map(o => typeof o === "string" ? "tuple" : turAdi(o)));
  const hepsiSayi = anahtarlar.every(o => sayiMi(o) || o instanceof Kesir), hepsiMetin = anahtarlar.every(o => typeof o === "string");
  const hepsiDizi = anahtarlar.every(o => Array.isArray(o));
  if (!hepsiSayi && !hepsiMetin && !hepsiDizi) {
    if (turler.size > 1) {
      throw czh("Farklı türdeki değerler birlikte sıralanamaz (örneğin sayı ile metin).",
        { ipucu: "Sıralanacak dizideki elemanların hepsi sayı ya da hepsi metin olmalıdır." });
    }
    throw czh(`'${turler.values().next().value}' türündeki değerler sıralanamaz.`,
      { ipucu: "Sıralama yapabilmek için sıralanabilir değerler (sayı veya metin) kullanmalı veya bir anahtar işlevi belirtmelisin." });
  }
  const kars = hepsiSayi ? sayiKarsilastir : (hepsiMetin ? metinKarsilastir : (a, b) => {
    const c = diziKarsilastir(a, b);
    if (c === null) {
      throw czh("'dizi' türündeki değerler sıralanamaz.",
        { ipucu: "Sıralama yapabilmek için sıralanabilir değerler (sayı veya metin) kullanmalı veya bir anahtar işlevi belirtmelisin." });
    }
    return c;
  });
  const sirali = anahtarlar.map((o, i) => [o, i]);
  sirali.sort((p, q) => { const c = ters ? kars(q[0], p[0]) : kars(p[0], q[0]); return c !== 0 ? c : p[1] - q[1]; });
  return sirali.map(p => ogeler[p[1]]);
}
function sayiNormalize(v, islevAdi) {
  if (typeof v === "boolean" || !(sayiMi(v) || v instanceof Kesir)) throw sayiBeklenir(`'${islevAdi}' işlevi yalnızca sayılarla çalışır, ${turAdi(v)} verildi.`, v);
  return v;
}
function sayiArgumanDenetle(v, islevAdi) {
  if (typeof v === "boolean" || !(sayiMi(v) || v instanceof Kesir)) throw sayiBeklenir(`'${islevAdi}' işlevi bir sayı bekliyor, ${turAdi(v)} verildi.`, v);
}
function kesirSayiKontrol(sol, sag, islec) {   // calisma.sayi_mi_kontrol (int/bool/Decimal/Fraction)
  if (!kesirSayisiMi(sol) || !kesirSayisiMi(sag)) {
    throw czh(`'${islec}' işlemi yalnızca sayılar arasında yapılabilir ('${turAdi(sol)}' ve '${turAdi(sag)}' verildi).`,
      (sol instanceof Kume && sag instanceof Kume) ? { ipucu: KUME_ISLEM_IPUCU } : islenenIpucu([sol, sag]));
  }
}
function kesHesapla(a, b, islemAdi) {   // yerlesik._kes_hesapla
  kesirSayiKontrol(a, b, islemAdi);
  const [aTam, bTam] = tamArgumanlar(islemAdi, a, b);
  if (bTam === 0n) {
    throw czh("Sıfıra bölme hatası: bölen sıfır olamaz.",
      { ipucu: "Bölenin sıfırdan farklı bir değer olduğundan emin ol." });
  }
  const q = aTam / bTam;
  return [q, aTam - bTam * q];
}
function utf8BaytSayisi(m) {
  let n = 0;
  for (const ch of m) {
    const c = ch.codePointAt(0);
    if (c >= 0xD800 && c <= 0xDFFF) ret("Yalnız surrogate karakter UTF-8'e çevrilemez");
    n += c <= 0x7F ? 1 : (c <= 0x7FF ? 2 : (c <= 0xFFFF ? 3 : 4));
  }
  return BigInt(n);
}
function utf8Baytlari(m) {
  const b = [];
  for (const ch of m) {
    const c = ch.codePointAt(0);
    if (c >= 0xD800 && c <= 0xDFFF) ret("Yalnız surrogate karakter UTF-8'e çevrilemez");
    if (c <= 0x7F) b.push(BigInt(c));
    else if (c <= 0x7FF) b.push(BigInt(0xC0 | (c >> 6)), BigInt(0x80 | (c & 0x3F)));
    else if (c <= 0xFFFF) b.push(BigInt(0xE0 | (c >> 12)), BigInt(0x80 | ((c >> 6) & 0x3F)), BigInt(0x80 | (c & 0x3F)));
    else b.push(BigInt(0xF0 | (c >> 18)), BigInt(0x80 | ((c >> 12) & 0x3F)), BigInt(0x80 | ((c >> 6) & 0x3F)), BigInt(0x80 | (c & 0x3F)));
  }
  return b;
}
function metinSayisi(metin, aranan) {   // Python str.count
  if (aranan === "") return BigInt(metinUzunlugu(metin) + 1);
  let adet = 0n, konum = 0;
  for (;;) {
    const idx = metin.indexOf(aranan, konum);
    if (idx < 0) return adet;
    adet += 1n;
    konum = idx + aranan.length;
  }
}
function enUcBul(y, dizi, anahtar, islevAdi, enBuyukMu) {
  if (!Array.isArray(dizi) && anahtar !== null && !cagrilabilirMi(anahtar)) {
    return dogruMu(islem(dizi, enBuyukMu ? ">" : "<", anahtar)) ? dizi : anahtar;
  }
  const ogeler = diziOgeleri(dizi, islevAdi);
  if (!ogeler.length) throw czh(`Boş dizide '${islevAdi}' eleman bulunamaz.`);
  if (anahtar !== null) islevMiKontrol(anahtar, islevAdi, `${islevAdi}(öğrenciler, ö => ö["not"])`);
  const deger = o => anahtar !== null ? y.geriCagir(anahtar, [o]) : o;
  let enIyi = ogeler[0], enIyiDeger = deger(enIyi);
  for (const o of ogeler.slice(1)) {
    const d = deger(o);
    if (dogruMu(islem(d, enBuyukMu ? ">" : "<", enIyiDeger))) { enIyi = o; enIyiDeger = d; }
  }
  return enIyi;
}
function metinSayiMi(m) {      // yerlesik._metin_sayi_mi
  let s = pyStrip(m);
  if (/(?=[^\x00-\x7f])\p{N}/u.test(s)) ret("ASCII dışı rakamlar");
  if (s.startsWith("+") || s.startsWith("-")) s = s.slice(1);
  if (!s) return false;
  const p = s.split(".");
  if (p.length === 1) return /^[0-9]+$/.test(p[0]);
  if (p.length === 2) return /^[0-9]+$/.test(p[0]) && /^[0-9]+$/.test(p[1]);
  return false;
}
const BIRLER_SOZ = ["", "bir", "iki", "üç", "dört", "beş", "altı", "yedi", "sekiz", "dokuz"];
const ONLAR_SOZ = ["", "on", "yirmi", "otuz", "kırk", "elli", "altmış", "yetmiş", "seksen", "doksan"];
const BASAMAK_GRUPLARI = ["", "bin", "milyon", "milyar", "trilyon", "katrilyon"];
function tamsayiSonKelimesi(n) {
  if (n < 0n) n = -n;
  if (n === 0n) return "sıfır";
  const b = n % 10n; if (b !== 0n) return BIRLER_SOZ[Number(b)];
  const o = (n / 10n) % 10n; if (o !== 0n) return ONLAR_SOZ[Number(o)];
  const yz = (n / 100n) % 10n; if (yz !== 0n) return "yüz";
  let t = n / 1000n, idx = 1;
  while (t > 0n) {
    if (t % 1000n !== 0n) return idx < BASAMAK_GRUPLARI.length ? BASAMAK_GRUPLARI[idx] : "bin";
    t /= 1000n; idx += 1;
  }
  return "sıfır";
}
// sayı_yaz (calisma.sayiyi_yaziya_cevir)
const SAYI_OLCEKLERI = ["", "bin", "milyon", "milyar", "trilyon", "katrilyon", "kentilyon"];
const ONDALIK_OLCEKLERI = ["", "onda", "yüzde", "binde", "on binde", "yüz binde", "milyonda", "on milyonda", "yüz milyonda",
  "milyarda", "on milyarda", "yüz milyarda", "trilyonda", "on trilyonda", "yüz trilyonda", "katrilyonda"];
function ucluGrupYazisi(n) {   // _uclu_grubu_yaziya_cevir: 1..999
  const parcalar = [], yz = n / 100n, o = (n / 10n) % 10n, b = n % 10n;
  if (yz === 1n) parcalar.push("yüz");
  else if (yz > 1n) parcalar.push(BIRLER_SOZ[Number(yz)], "yüz");
  if (o > 0n) parcalar.push(ONLAR_SOZ[Number(o)]);
  if (b > 0n) parcalar.push(BIRLER_SOZ[Number(b)]);
  return parcalar.join(" ");
}
function pozitifTamYazisi(n) {   // _pozitif_tamsayi_yaziya_cevir
  if (n === 0n) return "sıfır";
  const gruplar = [];
  let idx = 0, t = n;
  while (t > 0n) {
    if (idx >= SAYI_OLCEKLERI.length) throw czh("Sayı okunuşu için basamak sınırı aşıldı.");
    const k = t % 1000n;
    if (k > 0n) {
      if (idx === 1 && k === 1n) gruplar.push("bin");
      else { const ok = ucluGrupYazisi(k), olcek = SAYI_OLCEKLERI[idx]; gruplar.push(olcek ? `${ok} ${olcek}` : ok); }
    }
    t /= 1000n; idx += 1;
  }
  return gruplar.reverse().join(" ");
}
function rakamlardanTam(m) {   // Python int(metin): yalnız rakam beklenir
  if (!/^[0-9]+$/.test(m)) ret("Sayı okunuşunda olağan dışı sayı yazımı");
  return BigInt(m);
}
function sayiYazisi(deger) {
  if (deger instanceof Kesir) {
    if (deger.q === 1n) deger = deger.p;
    else {   // paydasıyla okunur: 3/4 "dörtte üç"
      const payda = pozitifTamYazisi(deger.q);
      const son = kp(payda.split(" ").pop());
      const unlu = son.slice().reverse().find(c => "aeıioöuü".includes(c)) || "e";
      const ek = ("fstkçşhp".includes(son[son.length - 1]) ? "t" : "d") + ("aıou".includes(unlu) ? "a" : "e");
      const sonuc = `${payda}${ek} ${pozitifTamYazisi(deger.p < 0n ? -deger.p : deger.p)}`;
      return deger.p < 0n ? `eksi ${sonuc}` : sonuc;
    }
  }
  if (typeof deger === "boolean" || !(typeof deger === "bigint" || deger instanceof Ondalik)) {
    throw sayiBeklenir(`'sayı_okunuşu' işlevi bir sayı bekliyor, ${turAdi(deger)} verildi.`, deger);
  }
  const tam = tamsayiyaDonustur(deger);
  if (tam !== null) {
    if (tam === 0n) return "sıfır";
    const m = pozitifTamYazisi(tam < 0n ? -tam : tam);
    return tam < 0n ? `eksi ${m}` : m;
  }
  const negatif = sayiKarsilastir(deger, 0n) < 0;
  const mutlakMetin = sayiMetni(ondalikMutlak(deger));
  const nokta = mutlakMetin.indexOf(".");
  const tamStr = nokta < 0 ? mutlakMetin : mutlakMetin.slice(0, nokta);
  const kesirStr = nokta < 0 ? "" : mutlakMetin.slice(nokta + 1).replace(/0+$/, "");
  if (!kesirStr) {
    const tk = rakamlardanTam(tamStr), sonuc = pozitifTamYazisi(tk);
    return (negatif && tk !== 0n) ? `eksi ${sonuc}` : sonuc;
  }
  const bs = kp(kesirStr).length;
  if (bs > 15) throw czh("Ondalık basamak sayısı okunuş sınırını aşıyor.");
  const sonuc = `${pozitifTamYazisi(rakamlardanTam(tamStr))} tam ${ONDALIK_OLCEKLERI[bs]} ${pozitifTamYazisi(rakamlardanTam(kesirStr))}`;
  return negatif ? `eksi ${sonuc}` : sonuc;
}
const EK_GRUPLARI = {
  den: "ayrilma", dan: "ayrilma", ten: "ayrilma", tan: "ayrilma",
  de: "bulunma", da: "bulunma", te: "bulunma", ta: "bulunma",
  e: "yonelme", a: "yonelme", ye: "yonelme", ya: "yonelme",
  i: "belirtme", "ı": "belirtme", u: "belirtme", "ü": "belirtme",
  yi: "belirtme", "yı": "belirtme", yu: "belirtme", "yü": "belirtme",
  in: "ilgi", "ın": "ilgi", un: "ilgi", "ün": "ilgi",
  nin: "ilgi", "nın": "ilgi", nun: "ilgi", "nün": "ilgi",
  le: "vasita", la: "vasita", yle: "vasita", yla: "vasita",
  ler: "cogul", lar: "cogul",
  inci: "sira", "ıncı": "sira", uncu: "sira", "üncü": "sira",
  nci: "sira", "ncı": "sira", ncu: "sira", "ncü": "sira",
  er: "ulestirme", ar: "ulestirme", "şer": "ulestirme", "şar": "ulestirme",
  ser: "ulestirme", sar: "ulestirme",
  li: "nitelik", "lı": "nitelik", lu: "nitelik", "lü": "nitelik",
  siz: "yokluk", "sız": "yokluk", suz: "yokluk", "süz": "yokluk",
};
const KALIN_UNLULER = "aıouâû", INCE_UNLULER = "eiöüî", TUM_UNLULER = KALIN_UNLULER + INCE_UNLULER, SERT_UNSUZLER = "fstkçşhp";
// Ek tabloları yerlesik.py'dekilerle aynı olmalı (test_ogretici_motor sınar)
const YUMUSAMAYAN = new Set(["hukuk", "evrak", "ahlak", "merak", "ittifak", "tebrik", "tahrik", "tetkik", "tasdik", "teşvik",
  "tespit", "devlet", "millet", "sanat", "hayat", "saat", "hakikat", "dikkat", "şefkat", "ticaret",
  "seyahat", "cesaret", "adalet", "ziyaret", "kuvvet", "hareket", "hizmet", "memleket", "sohbet",
  "nöbet", "işaret", "fırsat", "cennet", "nimet", "şikayet", "cinayet", "vilayet", "emanet",
  "felaket", "nasihat", "itaat", "kanaat", "cemaat", "sıhhat", "teşkilat", "talimat", "ihracat",
  "ithalat",
  "sepet", "kaset", "paket", "bilet", "ceket", "tablet", "internet", "robot", "market", "pilot",
  "roket", "omlet", "tuvalet", "bisiklet", "etiket", "kravat", "komut", "format",
  "bulut", "anıt", "taşıt", "yapıt", "konut", "ölçüt", "yaşıt", "kanıt", "yakıt"]);
const YUMUSAYAN_TEK_HECELI = new Set(["kap", "dip", "cep", "kalp", "harp", "grup", "klip", "grip",
  "uç", "güç", "taç", "genç", "borç", "tunç",
  "tat", "but", "yurt", "kurt", "dert", "dört", "cilt", "art", "bant", "bent", "ant", "fert",
  "gök", "çok", "blok", "plak", "renk", "denk", "cenk"]);
const INCE_EK_ALAN = new Set(["kalp", "saat", "harf", "dikkat", "şefkat", "hakikat", "seyahat", "nasihat", "itaat", "kanaat",
  "cemaat", "sıhhat", "vaat",
  "alkol", "rol", "gol", "sembol", "kontrol", "petrol", "protokol",
  "normal", "kabul", "meşgul", "usul", "meçhul", "mahsul", "hayal", "ideal", "hal", "meal",
  "ihtimal", "istiklal", "istikbal", "misal", "emsal", "terminal", "sinyal", "metal", "final",
  "festival", "orijinal", "moral", "kristal", "lokal", "santral", "general"]);
const UNLU_DUSUREN = new Set(["isim", "resim", "şehir", "fikir", "akıl", "ağız", "burun", "oğul", "alın", "gönül", "beyin",
  "boyun", "omuz", "ömür", "sabır", "nehir", "zehir", "emir", "metin", "kısım", "kayıt", "kayıp",
  "vakit", "hüküm", "şekil", "asıl", "nesil", "keşif", "göğüs", "karın", "devir", "nabız"]);
const SOZCUK_SONU_UNSUZ_CIFTLERI = new Set(["rç", "rd", "rf", "rg", "rj", "rk", "rm", "rn", "rp", "rs", "rş", "rt", "rz",
  "lf", "lk", "lm", "lp", "ls", "lt", "nç", "nd", "ng", "nk", "ns", "nt", "nz",
  "sk", "sp", "st", "şk", "şt", "ft", "ht", "ks", "kt", "ps", "pt", "mp",
  "yb", "yh", "yt", "yz", "zk", "zm"]);
const KISALTMA_HARFLERI = new Set(kp("abcçdefgğhıijklmnoöprsştuüvyzqwx"));
const HARF_ADI_OZEL = { q: "kü", w: "ve", x: "iks" };
function heceSayisi(h) { let n = 0; for (const c of h) if (TUM_UNLULER.includes(c)) n++; return n; }
function kisaltmaMi(kelime) {  // yerlesik._kisaltma_mi: yalnız büyük harfler (TDK, ABD, NATO, B)
  const h = kp(kelime);
  if (!h.length) return false;
  for (const c of h) { const k = turkceKucuk(c); if (k === c || !KISALTMA_HARFLERI.has(k)) return false; }
  return true;
}
function harfHarfOkunurMu(h) {  // yerlesik._harf_harf_okunur_mu; h: küçük harfli kısaltmanın kod noktaları
  const n = h.length;
  if (TUM_UNLULER.includes(h[n - 1])) return false;
  if (n <= 2 || !h.some(c => TUM_UNLULER.includes(c))) return true;
  return !TUM_UNLULER.includes(h[n - 2]) && !SOZCUK_SONU_UNSUZ_CIFTLERI.has(h[n - 2] + h[n - 1]);
}
function yumusarMi(kelime, govde) {  // yerlesik._yumusar_mi; govde: ünlü düşmesinden sonraki kod noktaları
  if (YUMUSAYAN_TEK_HECELI.has(kelime)) return true;
  if (YUMUSAMAYAN.has(kelime) || heceSayisi(kp(kelime)) < 2) return false;
  if (kelime.endsWith("iyet") || kelime.endsWith("iyat")) return false;
  if (govde.length < 2) return true;
  const onceki = govde[govde.length - 2];
  if (SERT_UNSUZLER.includes(onceki)) return false;
  return !(govde[govde.length - 1] === "k" && !TUM_UNLULER.includes(onceki) && onceki !== "n");
}
function yerlesikEk(deger, ekAdi) {
  const ekStr = turkceKucuk(pyStrip(metne(ekAdi)));
  if (!sahip(EK_GRUPLARI, ekStr)) throw czh(`'${metne(ekAdi)}' tanınan bir ek değil.`, { ipucu: "Kullanılabilecek ekler: den, de, e, i, in, le, ler, inci, şer, li, siz" });
  const grup = EK_GRUPLARI[ekStr];
  let metinDeger, sayiMiF;
  if (typeof deger === "bigint" || deger instanceof Ondalik || deger instanceof Kesir) { metinDeger = metne(deger); sayiMiF = true; }
  else if (typeof deger === "string") { metinDeger = deger; sayiMiF = metinSayiMi(metinDeger); }
  else { metinDeger = metne(deger); sayiMiF = metinSayiMi(metinDeger); }  // doğru, boş, [1, 2]
  let sonKelime;
  if (deger instanceof Kesir) {
    sonKelime = tamsayiSonKelimesi(deger.p);  // kesir paydasıyla okunur ("dörtte üç"); ek paya uyar
  } else if (sayiMiF) {
    const s = pyStrip(metinDeger);
    if (s.includes(".")) {
      const ondalik = s.split(".")[1];
      sonKelime = BigInt(ondalik) === 0n ? "sıfır" : tamsayiSonKelimesi(BigInt(ondalik));
    } else {
      let t = s.replace(/^\++/, "");
      if (t.startsWith("+") || t.startsWith("-") && t.slice(1).startsWith("+")) ret("Olağan dışı işaretli sayı metni");
      sonKelime = tamsayiSonKelimesi(BigInt(t));
    }
  } else {
    const k = pyBosluklaBol(pyStrip(metinDeger));
    sonKelime = k.length ? k[k.length - 1] : "";
  }
  const sk = turkceKucuk(sonKelime);
  const kisaltma = !sayiMiF && kisaltmaMi(sonKelime);
  let okunus = sk;
  if (kisaltma && harfHarfOkunurMu(kp(sk))) {  // harf harf okunan kısaltma son harfin adına uyar: TDK'ye
    const h = kp(sk)[kp(sk).length - 1];
    okunus = sahip(HARF_ADI_OZEL, h) ? HARF_ADI_OZEL[h] : h + "e";
  }
  const skH = kp(okunus);
  let sonHarf = "";
  for (let i = skH.length - 1; i >= 0; i--) if (pyIsalpha(skH[i])) { sonHarf = skH[i]; break; }
  if (!sonHarf && skH.length) sonHarf = skH[skH.length - 1];
  let sonUnlu = "";
  for (let i = skH.length - 1; i >= 0; i--) if (TUM_UNLULER.includes(skH[i])) { sonUnlu = skH[i]; break; }
  if (!sonUnlu) sonUnlu = "e";
  else if (INCE_EK_ALAN.has(sk)) sonUnlu = "ouû".includes(sonUnlu) ? "ü" : "e";
  const sonHarfUnlu = TUM_UNLULER.includes(sonHarf);   // Python: "" in "..." doğrudur
  const sonHarfSert = SERT_UNSUZLER.includes(sonHarf);
  const kalin = KALIN_UNLULER.includes(sonUnlu);
  const dar = "aıâ".includes(sonUnlu) ? "ı" : "eiî".includes(sonUnlu) ? "i" : "ouû".includes(sonUnlu) ? "u" : "ü";
  let ek = "";
  if (grup === "ayrilma") ek = (sonHarfSert ? "t" : "d") + (kalin ? "a" : "e") + "n";
  else if (grup === "bulunma") ek = (sonHarfSert ? "t" : "d") + (kalin ? "a" : "e");
  else if (grup === "yonelme") ek = (sonHarfUnlu ? "y" : "") + (kalin ? "a" : "e");
  else if (grup === "belirtme") ek = (sonHarfUnlu ? "y" : "") + dar;
  else if (grup === "ilgi") ek = (sonHarfUnlu ? "n" : "") + dar + "n";
  else if (grup === "vasita") ek = (sonHarfUnlu ? "y" : "") + (kalin ? "la" : "le");
  else if (grup === "cogul") ek = kalin ? "lar" : "ler";
  else if (grup === "sira") ek = sonHarfUnlu ? `nc${dar}` : `${dar}nc${dar}`;
  else if (grup === "ulestirme") ek = (sonHarfUnlu ? "ş" : "") + (kalin ? "ar" : "er");
  else if (grup === "nitelik") ek = `l${dar}`;
  else if (grup === "yokluk") ek = `s${dar}z`;
  const mH = kp(metinDeger);
  const ozelAd = mH.length > 0 && HARF_RE.test(mH[0]) && mH[0] === turkceBuyuk(mH[0]);
  const yapimKesmesiz = grup === "ulestirme" || grup === "nitelik" || grup === "yokluk" || grup === "cogul";
  const kesme = (sayiMiF || kisaltma || (ozelAd && !yapimKesmesiz)) ? "'" : "";
  if (!sayiMiF && !ozelAd && !kisaltma && ["yonelme", "belirtme", "ilgi", "sira", "ulestirme"].includes(grup) && !sonHarfUnlu) {
    if (mH.length && turkceKucuk(mH[mH.length - 1]) === sonHarf) {
      let mG = mH, govde = kp(sk);
      if (["yonelme", "belirtme", "ilgi"].includes(grup) && UNLU_DUSUREN.has(sk)) {  // isim → ism-i
        mG = mH.slice(0, -2).concat(mH.slice(-1));
        govde = govde.slice(0, -2).concat(govde.slice(-1));
      }
      const son = govde[govde.length - 1];
      if (["p", "ç", "t", "k"].includes(son) && yumusarMi(sk, govde)) {
        const yumusak = (son === "k" && govde[govde.length - 2] === "n") ? "g" : { p: "b", "ç": "c", t: "d", k: "ğ" }[son];
        mG = mG.slice(0, -1).concat([yumusak]);
      }
      metinDeger = mG.join("");
    }
  }
  return `${metinDeger}${kesme}${ek}`;
}
function yerlesikSayi(v) {
  if (typeof v === "boolean") return v ? 1n : 0n;   // sayı(doğru) == 1 (yerlesik_sayi ile birebir)
  if (v instanceof Kesir) return kesirOndalik(v);
  if (typeof v === "bigint" || v instanceof Ondalik) return v;
  if (typeof v === "string") {
    let temiz = pyStrip(v);
    if (temiz.split(",").length - 1 === 1 && !temiz.includes(".")) temiz = temiz.replace(",", ".");
    if (/^[+-]?[0-9]+$/.test(temiz)) {
      return BigInt(temiz);
    }
    if (/^[+-]?([0-9]+\.[0-9]*|\.[0-9]+)$/.test(temiz)) return ondalikMetinden(temiz.replace(/^\+/, ""));
    // Python Decimal() noktalı sayıda üs de kabul eder
    if (/^[+-]?([0-9]+\.[0-9]*|\.[0-9]+)e[+-]?[0-9]+$/i.test(temiz)) ret("Bu sayı yazımı çevrimdışı motorda desteklenmiyor");
    try { return yazidanSayiyaCevir(v); }
    catch (e) {
      if (czhMi(e)) throw czh(`'${v}' bir sayıya dönüştürülemedi.`, { ipucu: "Metnin yalnızca rakamlardan oluştuğundan emin ol." });
      throw e;
    }
  }
  throw czh(`${turAdi(v)} türü sayıya dönüştürülemez.`);
}
function pyJsonMetinKacis(s) {
  let r = '"';
  for (let i = 0; i < s.length; i++) {
    const c = s.charCodeAt(i);
    if (c === 0x22) r += '\\"';
    else if (c === 0x5c) r += '\\\\';
    else if (c === 0x08) r += '\\b';
    else if (c === 0x0c) r += '\\f';
    else if (c === 0x0a) r += '\\n';
    else if (c === 0x0d) r += '\\r';
    else if (c === 0x09) r += '\\t';
    else if (c < 0x20) r += '\\u' + c.toString(16).padStart(4, '0');
    else r += s[i];
  }
  return r + '"';
}
function pyJsonDumps(deger, girinti) {
  let girintili = false, birim = "";
  if (girinti !== null && girinti !== undefined) {
    if (typeof girinti === "boolean") {
      throw czh("json_metin() girinti parametresi bir tam sayı veya metin olmalıdır.", { ipucu: "Örnek: json_metin(veri, 2)" });
    }
    if (girinti instanceof Ondalik) {
      const t = tamsayiyaDonustur(girinti);
      if (t === null) {
        throw czh("json_metin() girinti parametresi bir tam sayı veya metin olmalıdır.", { ipucu: "Örnek: json_metin(veri, 2)" });
      }
      girinti = t;
    } else if (typeof girinti !== "bigint" && typeof girinti !== "string") {
      throw czh("json_metin() girinti parametresi bir tam sayı veya metin olmalıdır.", { ipucu: "Örnek: json_metin(veri, 2)" });
    }
    girintili = true;
    if (typeof girinti === "bigint") {
      if (girinti > 1000n) ret("json_metin: çok büyük girinti");
      birim = girinti > 0n ? " ".repeat(Number(girinti)) : "";
    } else {
      if (girinti.length > 1000) ret("json_metin: çok uzun girinti metni");
      birim = girinti;
    }
  }
  const gorulen = new Set();
  function yaz(v, derinlik) {
    if (derinlik > 100) ret("json_metin: çok derin yapı");
    if (v === null) return "null";
    if (v === true) return "true";
    if (v === false) return "false";
    if (typeof v === "bigint") return tamMetni(v);
    if (v instanceof Ondalik) {
      if (ondalikTamMi(v)) return tamMetni(ondalikKesik(v));
      return pyFloatRepr(pyFloat(v));
    }
    if (typeof v === "string") return pyJsonMetinKacis(v);
    if (Array.isArray(v)) {
      if (!v.length) return "[]";
      if (gorulen.has(v)) throw czh("JSON metnine dönüştürme hatası: yapı kendini içeriyor (döngüsel başvuru).");
      gorulen.add(v);
      try {
        const ogeler = v.map(x => yaz(x, derinlik + 1));
        if (!girintili) return "[" + ogeler.join(", ") + "]";
        const ic = birim.repeat(derinlik + 1), dis = birim.repeat(derinlik);
        return "[\n" + ic + ogeler.join(",\n" + ic) + "\n" + dis + "]";
      } finally { gorulen.delete(v); }
    }
    if (v instanceof Sozluk && !v.modul) {
      if (v.boyut === 0) return "{}";
      if (gorulen.has(v)) throw czh("JSON metnine dönüştürme hatası: yapı kendini içeriyor (döngüsel başvuru).");
      gorulen.add(v);
      try {
        const ciftler = [];
        for (const [k, x] of v.m.values()) {
          let ks;
          if (typeof k === "string") ks = pyJsonMetinKacis(k);
          else if (typeof k === "bigint") ks = pyJsonMetinKacis(tamMetni(k));
          else if (k instanceof Ondalik && ondalikTamMi(k)) ks = pyJsonMetinKacis(tamMetni(ondalikKesik(k)));
          else if (k === true) ks = '"true"';
          else if (k === false) ks = '"false"';
          else if (k === null) ks = '"null"';
          else throw czh(`JSON metnine dönüştürme hatası: JSON'da sözlük anahtarı olarak '${turAdi(k)}' türü kullanılamaz.`);
          ciftler.push(`${ks}: ${yaz(x, derinlik + 1)}`);
        }
        if (!girintili) return "{" + ciftler.join(", ") + "}";
        const ic = birim.repeat(derinlik + 1), dis = birim.repeat(derinlik);
        return "{\n" + ic + ciftler.join(",\n" + ic) + "\n" + dis + "}";
      } finally { gorulen.delete(v); }
    }
    if (v instanceof Sozluk) ret("json_metin: modül");
    throw czh(`'${turAdi(v)}' türündeki değer JSON metnine dönüştürülemez.`);
  }
  return yaz(deger, 0);
}
function pyJsonLoads(metin) {
  if (typeof metin !== "string") throw czh(`JSON çözme işlemi için metin gereklidir, ${turAdi(metin)} verildi.`);
  const n = metin.length;
  let i = 0;
  const hata = () => ret("Geçersiz JSON metni (Python hata iletisi)");
  const boslukAtla = () => { while (i < n && (metin[i] === " " || metin[i] === "\t" || metin[i] === "\n" || metin[i] === "\r")) i++; };
  function metinOku() {
    if (metin[i] !== '"') hata();
    i++;
    let r = "";
    while (i < n) {
      const ch = metin[i++];
      const kod = ch.charCodeAt(0);
      if (ch === '"') return r;
      if (kod < 0x20) hata();
      if (ch === "\\") {
        if (i >= n) hata();
        const k = metin[i++];
        if (k === '"' || k === "\\" || k === "/") r += k;
        else if (k === "b") r += "\b";
        else if (k === "f") r += "\f";
        else if (k === "n") r += "\n";
        else if (k === "r") r += "\r";
        else if (k === "t") r += "\t";
        else if (k === "u") {
          const hex = metin.slice(i, i + 4);
          if (!/^[0-9a-fA-F]{4}$/.test(hex)) hata();
          i += 4;
          const u1 = parseInt(hex, 16);
          if (u1 >= 0xd800 && u1 <= 0xdbff) {
            if (metin.slice(i, i + 2) !== "\\u") hata();
            const hex2 = metin.slice(i + 2, i + 6);
            if (!/^[0-9a-fA-F]{4}$/.test(hex2)) hata();
            const u2 = parseInt(hex2, 16);
            if (u2 < 0xdc00 || u2 > 0xdfff) hata();
            i += 6;
            r += String.fromCharCode(u1, u2);
          } else if (u1 >= 0xdc00 && u1 <= 0xdfff) hata();
          else r += String.fromCharCode(u1);
        } else hata();
      } else r += ch;
    }
    hata();
  }
  function sayiOku() {
    const bas = i;
    if (metin[i] === "-") i++;
    if (i >= n) hata();
    if (metin[i] === "0") { i++; }
    else if (metin[i] >= "1" && metin[i] <= "9") { while (i < n && metin[i] >= "0" && metin[i] <= "9") i++; }
    else hata();
    let ondalik = false;
    if (i < n && metin[i] === ".") {
      ondalik = true; i++;
      if (i >= n || metin[i] < "0" || metin[i] > "9") hata();
      while (i < n && metin[i] >= "0" && metin[i] <= "9") i++;
    }
    if (i < n && (metin[i] === "e" || metin[i] === "E")) {
      ondalik = true; i++;
      if (i < n && (metin[i] === "+" || metin[i] === "-")) i++;
      if (i >= n || metin[i] < "0" || metin[i] > "9") hata();
      while (i < n && metin[i] >= "0" && metin[i] <= "9") i++;
    }
    const parca = metin.slice(bas, i);
    if (!ondalik) {
      return BigInt(parca);
    }
    const m = /^(-?)([0-9]+)(?:\.([0-9]+))?(?:[eE]([+-]?[0-9]+))?$/.exec(parca);
    if (!m) hata();
    const kesir = m[3] || "";
    const rakamlar = m[2] + kesir;
    if (rakamlar.length > 4000) ret("Çok uzun JSON ondalık sayısı");
    const eRaw = m[4] ? parseInt(m[4], 10) : 0;
    if (!Number.isSafeInteger(eRaw) || eRaw > EMAX || eRaw < EMIN) ret("JSON ondalık üs sınırı");
    return new Ondalik(m[1] ? 1 : 0, BigInt(rakamlar), eRaw - kesir.length);
  }
  function degerOku(derinlik) {
    if (derinlik > 100) ret("Çok derin JSON yapısı");
    boslukAtla();
    if (i >= n) hata();
    const ch = metin[i];
    if (ch === '"') return metinOku();
    if (ch === "{") {
      i++; boslukAtla();
      const s = new Sozluk(false);
      if (i < n && metin[i] === "}") { i++; return s; }
      for (;;) {
        boslukAtla();
        const k = metinOku();
        boslukAtla();
        if (i >= n || metin[i] !== ":") hata();
        i++;
        const v = degerOku(derinlik + 1);
        s.koy(k, v);
        boslukAtla();
        if (i < n && metin[i] === ",") { i++; continue; }
        if (i < n && metin[i] === "}") { i++; return s; }
        hata();
      }
    }
    if (ch === "[") {
      i++; boslukAtla();
      const l = [];
      if (i < n && metin[i] === "]") { i++; return l; }
      for (;;) {
        l.push(degerOku(derinlik + 1));
        boslukAtla();
        if (i < n && metin[i] === ",") { i++; continue; }
        if (i < n && metin[i] === "]") { i++; return l; }
        hata();
      }
    }
    if (ch === "t" && metin.startsWith("true", i)) { i += 4; return true; }
    if (ch === "f" && metin.startsWith("false", i)) { i += 5; return false; }
    if (ch === "n" && metin.startsWith("null", i)) { i += 4; return null; }
    if (ch === "-" || (ch >= "0" && ch <= "9")) return sayiOku();
    hata();
  }
  const sonuc = degerOku(0);
  boslukAtla();
  if (i !== n) hata();
  return sonuc;
}
function rastgeleTam(alt, ust) {
  const fark = ust - alt;
  if (fark > 9007199254740991n) ret("Çok geniş rastgele aralık");
  return alt + BigInt(Math.floor(Math.random() * (Number(fark) + 1)));
}
function beklemeSuresi(s) {   // beklenen arı işini bitirmiştir, uyku da sürmez: yalnız değerin türü denetlenir
  if (!sayiMi(s) && !(s instanceof Kesir)) throw sayiBeklenir("Bekleme süresi bir sayı olmalıdır.", s);
}
function nesneYontemi(adlar, parametreler, uygula) {   // arı görevinin ve kuyruğun yöntemi (yerlesik.py: _petek_bilgi, _petek_adlari)
  const f = new YerlesikIslev(adlar[0], uygula, [adlar[0], parametreler]);
  for (const ad of adlar) f.adlar.add(ad);
  return f;
}
function ariYontemi(g, ad) {
  if (ad === "bekle") {
    return nesneYontemi(["bekle"], [["zaman_aşımı", null]], (y, [sure]) => {
      if (sure !== null) beklemeSuresi(sure);
      if (g.hata) throw g.hata;
      return g.sonuc;
    });
  }
  if (ad === "bitti_mi" || ad === "bittiMi") return nesneYontemi(["bitti_mi", "bittiMi"], [], () => true);
  if (ad === "sonuç" || ad === "sonuc") return nesneYontemi(["sonuç", "sonuc"], [], () => g.sonuc);
  throw czh(`Arı görevinde '${ad}' özelliği bulunamadı. (Kullanılabilir: bekle, bitti_mi, sonuç)`);
}
function kuyrukYontemi(k, ad) {
  if (ad === "koy" || ad === "ekle") {
    return nesneYontemi(["koy", "ekle"], [["değer", { yok: true }]], (y, [deger]) => {
      if (k.kapasite > 0n && BigInt(k.q.length) >= k.kapasite) ret("Dolu kuyrukta bekleme (eşzamanlılık) çevrimdışı motorda desteklenmiyor");
      k.q.push(deger);
      return deger;
    });
  }
  if (ad === "al" || ad === "getir") {
    return nesneYontemi(["al", "getir"], [["bekle", true], ["zaman_aşımı", null]], (y, [bekle, sure]) => {
      if (sure !== null) beklemeSuresi(sure);
      if (k.q.length) return k.q.shift();
      if (sure === null && dogruMu(bekle)) ret("Boş kuyruktan okumada bekleme (eşzamanlılık) çevrimdışı motorda desteklenmiyor");
      return null;   // arılar işini bitirmiştir: süre dolana dek kuyruğa kimse bir şey koymaz
    });
  }
  if (ad === "boyut" || ad === "uzunluk") return nesneYontemi(["boyut", "uzunluk"], [], () => BigInt(k.q.length));
  if (["boş_mu", "bos_mu", "boşMu", "bosMu"].includes(ad)) return nesneYontemi(["boş_mu", "bos_mu", "boşMu", "bosMu"], [], () => k.q.length === 0);
  throw czh(`Petek kuyruğunda '${ad}' özelliği bulunamadı. (Kullanılabilir: koy, al, boyut, boş_mu)`);
}
function kapaliIslev(ad) {
  return new YerlesikIslev("kapali", () => {
    throw czh(`'${ad}' işlevi web oyun alanında güvenlik nedeniyle kapalıdır.`,
      { ipucu: "Dosya, klavye ve sistem işlevlerini bilgisayarında çalıştır: python3 ana.py program.bal" });
  }, null, { p: [], v: true });
}

function _trigDereceRadyan(derece) {
  let d;
  if (derece instanceof Kesir) d = Number(derece.p) / Number(derece.q);
  else if (typeof derece === "boolean") d = derece ? 1 : 0;
  else if (typeof derece === "bigint") d = Number(derece);
  else if (derece instanceof Ondalik) d = Number(ondalikStr(derece));
  else throw sayiBeklenir("Açı bir sayı olmalıdır.", derece);
  if (!Number.isFinite(d)) ret("Trigonometride sayısal taşma");
  return d * (Math.PI / 180);
}
function _trigSonuc(v) {
  if (!Number.isFinite(v)) ret("Trigonometride sayısal taşma");
  return ondalikMetinden(String(v));
}

// Sabit noktalı (128 ikilik basamaklı) matematik. Math.sin, Math.log gibi işlevlerin son basamağı tarayıcıya göre değişir;
// yorumlayıcının kullandığı C kitaplığı sonucu hemen her zaman doğru yuvarlar. Burada da doğru yuvarlanır: iki motor aynı
// basamakları yazar.
const _FP = 128n, _FONE = 1n << _FP;
const _F_KUCUK = 2 ** -27;   // bundan küçük x için sin x, tan x, asin x ve atan x'in doğru yuvarlanmışı x'tir
const _fdv = new DataView(new ArrayBuffer(8));
let _fpSabitler = null;
function _fmul(a, b) { const p = a * b; return p >= 0n ? (p >> _FP) : -((-p) >> _FP); }
function _fdiv(a, b) { return (a << _FP) / b; }
function _fsqrt(a) {
  if (a <= 0n) return 0n;
  const c = a << _FP, n = BigInt(c.toString(16).length * 4 - 104);   // Math.sqrt'un 52 basamağı, sonra iki Newton adımı
  let x = BigInt(Math.floor(Math.sqrt(Number(c >> n)))) << (n >> 1n);
  x = (x + c / x) >> 1n;
  return (x + c / x) >> 1n;
}
function _f64Parcala(x) {   // [eksi mi, m, e]: |x| = m * 2^e
  _fdv.setFloat64(0, x, false);
  const b = _fdv.getBigUint64(0, false);
  const e = Number((b >> 52n) & 0x7FFn), m = b & ((1n << 52n) - 1n);
  return e === 0 ? [x < 0, m, -1074] : [x < 0, (1n << 52n) | m, e - 1075];
}
function _f64Sabit(x, us = 0) {   // x * 2^us, sabit noktalı
  const [eksi, m, e] = _f64Parcala(x), n = BigInt(e + us) + _FP;
  const v = n >= 0n ? (m << n) : (m >> -n);
  return eksi ? -v : v;
}
function _sabitF64(v, us = 0) {   // v * 2^us, en yakın 64 bitlik sayıya (eşitlikte çifte) yuvarlanmış
  if (v === 0n) return 0;
  const eksi = v < 0n;
  if (eksi) v = -v;
  const bit = v.toString(2).length;
  let e = bit - 1 - Number(_FP) + us;
  if (e >= 1024) return eksi ? -Infinity : Infinity;
  if (e < -1075) return 0;
  const n = bit - 53 + Math.max(0, -1022 - e);   // 2^-1022'den küçükler daha az basamakla saklanır
  let m = n > 0 ? v >> BigInt(n) : v << BigInt(-n);
  if (n > 0) {
    const kalan = v - (m << BigInt(n)), yari = 1n << BigInt(n - 1);
    if (kalan > yari || (kalan === yari && (m & 1n))) m += 1n;
  }
  // m 2^53'e yuvarlandıysa taşan basamak üsse geçer
  _fdv.setBigUint64(0, (BigInt(Math.max(e, -1023) + 1023) << 52n) + (e < -1022 ? m : m - (1n << 52n)), false);
  const s = _fdv.getFloat64(0, false);
  return eksi ? -s : s;
}
function _fpSabit() {
  if (_fpSabitler) return _fpSabitler;
  const EK = 32n, bir = _FONE << EK;   // seri 32 basamak fazlasıyla toplanır, sonra kesilir
  const seri = (n, isaret) => {   // arctan(1/n) (isaret -1) ya da artanh(1/n) (isaret 1)
    let t = bir / n, s = 0n;
    for (let k = 1n; t !== 0n; k += 2n) { s += t / k; t = isaret * t / (n * n); }
    return s;
  };
  const piYari = (2n * (4n * seri(5n, -1n) - seri(239n, -1n))) >> EK;
  _fpSabitler = { piYari, ln2: (2n * seri(3n, 1n)) >> EK, kok2: _fsqrt(2n * _FONE) };
  return _fpSabitler;
}
function _fSinKos(a) {   // sabit noktalı açının (radyan) sinüsü ve kosinüsü
  const { piYari } = _fpSabit();
  const ceyrek = (a + (a >= 0n ? (piYari >> 1n) : -(piYari >> 1n))) / piYari;
  const r = a - ceyrek * piYari, r2 = _fmul(r, r);
  let ts = r, s = r, tk = _FONE, k = _FONE;
  for (let i = 2n; ts !== 0n || tk !== 0n; i += 2n) {
    tk = -_fmul(tk, r2) / ((i - 1n) * i); k += tk;
    ts = -_fmul(ts, r2) / (i * (i + 1n)); s += ts;
  }
  const q = Number(((ceyrek % 4n) + 4n) % 4n);
  return q === 0 ? [s, k] : q === 1 ? [k, -s] : q === 2 ? [-s, -k] : [-k, s];
}
function _trigF64(x, islev) {   // islev: "sin" | "cos" | "tan"
  const b = Math.abs(x);
  if (!(b <= 1e15)) return Math[islev](x);
  if (b < _F_KUCUK) return islev === "cos" ? 1 : x;
  const [s, k] = _fSinKos(_f64Sabit(x));
  return _sabitF64(islev === "sin" ? s : islev === "cos" ? k : _fdiv(s, k));
}
// Ters işlevlerde Math'in sonucu a ilk yaklaşımdır: gerçek açıyla farkı sin(gerçek - a)'dan çıkar (farkın küpü ~2^-156)
function _asinF64(x, kosinus) {   // arcsin x ya da arccos x
  if (kosinus ? x === 1 : Math.abs(x) < _F_KUCUK) return kosinus ? 0 : x;
  const xf = _f64Sabit(x), a = _f64Sabit(Math.asin(x)), [s, k] = _fSinKos(a);
  const aci = a + _fmul(xf, k) - _fmul(_fsqrt(_FONE - _fmul(xf, xf)), s);
  return _sabitF64(kosinus ? _fpSabit().piYari - aci : aci);
}
function _atan2F64(y, x) {
  const kaba = Math.atan2(y, x);
  if (y === 0 || x === 0 || Math.abs(kaba) < 2 ** -50) return kaba;   // küçük açı y / x'tir, bölme doğru yuvarlanır
  const us = -52 - Math.max(_f64Parcala(y)[2], _f64Parcala(x)[2]);   // büyüğü 1 ile 2 arasına gelir; oran değişmez
  const yf = _f64Sabit(y, us), xf = _f64Sabit(x, us), a = _f64Sabit(kaba), [s, k] = _fSinKos(a);
  return _sabitF64(a + _fdiv(yf * k - xf * s, xf * k + yf * s));
}
function _fLn(x) {   // x = 2^k * m, m (kök2/2, kök2] aralığında: [k, ln m]
  const { kok2 } = _fpSabit(), [, m64, e] = _f64Parcala(x), bit = m64.toString(2).length;
  let k = bit - 1 + e, m = m64 << (_FP - BigInt(bit - 1));
  if (m > kok2) { m >>= 1n; k += 1; }
  const y = _fdiv(m - _FONE, m + _FONE), y2 = _fmul(y, y);
  let t = y, s = 0n;
  for (let j = 1n; t !== 0n; j += 2n) { s += t / j; t = _fmul(t, y2); }
  return [k, s << 1n];
}
function _lnF64(x) {
  if (!(x > 0 && x < Infinity)) return Math.log(x);
  const [k, l] = _fLn(x);
  return _sabitF64(BigInt(k) * _fpSabit().ln2 + l);
}
function _log2F64(x) {
  if (!(x > 0 && x < Infinity)) return Math.log2(x);
  const [k, l] = _fLn(x);
  return _sabitF64((BigInt(k) << _FP) + _fdiv(l, _fpSabit().ln2));
}
function _log10F64(x) {   // C kitaplığının log10'u ln'den üç yuvarlamayla geçer; aynı basamaklar için aynı yol izlenir
  if (!(x > 0 && x < Infinity)) return Math.log10(x);
  const [, m64, e] = _f64Parcala(x), bit = m64.toString(2).length, k = bit - 1 + e, i = k < 0 ? 1 : 0;
  const m = Number(m64) / 2 ** (bit - 1 + i), n = k + i;
  return (n * 3.69423907715893078616e-13 + 4.34294481903251816668e-01 * _lnF64(m)) + n * 3.01029995663611771306e-01;
}
function _expF64(x) {
  if (!(x > -750 && x < 710)) return Math.exp(x);
  const { ln2 } = _fpSabit(), xf = _f64Sabit(x);
  const k = (xf + (xf >= 0n ? (ln2 >> 1n) : -(ln2 >> 1n))) / ln2, r = xf - k * ln2;
  let t = _FONE, s = _FONE;
  for (let i = 1n; t !== 0n; i += 1n) { t = _fmul(t, r) / i; s += t; }
  return _sabitF64(s, Number(k));
}

function _logSayisi(v, mesaj) {   // yerlesik._gercek_sayi_al
  let d;
  if (v instanceof Kesir) d = Number(v.p) / Number(v.q);
  else if (typeof v === "boolean") d = v ? 1 : 0;
  else if (typeof v === "bigint") d = Number(v);
  else if (v instanceof Ondalik) d = Number(ondalikStr(v));
  else throw sayiBeklenir(mesaj, v);
  if (!Number.isFinite(d)) throw czh("Sayı, gerçek sayıya çevrilemeyecek kadar büyük.");
  return d;
}
function _dereceyeCevir(radyan) {   // yerlesik._dereceye_cevir
  const derece = radyan * (180 / Math.PI), tam = Math.round(derece);
  return ondalikMetinden(String(Math.abs(derece - tam) < 1e-15 * Math.abs(tam) ? tam : derece));
}
function _birAraligi(x, ad) {
  if (!(x >= -1 && x <= 1)) throw czh(`${ad} yalnız -1 ile 1 arasındaki sayılar için hesaplanır.`);
  return x + 0;
}
function _logDenetle(v, x) {   // yerlesik._logaritmasi_alinabilir_mi
  const eksi = v instanceof Kesir ? v.p <= 0n : (typeof v === "boolean" ? !v : sayiKarsilastir(v, 0n) <= 0);
  if (eksi) throw czh("Sıfırın ve negatif sayıların logaritması alınamaz.");
  if (x === 0) throw czh("Sayı, gerçek sayıya çevrilemeyecek kadar küçük.");
}

function tamArgumanlar(ad, ...degerler) {   // calisma.tam_argumanlar
  const ipucu = "Argümanların tam sayı olduğundan emin ol.";
  for (const d of degerler) {
    if (typeof d === "boolean" || !kesirSayisiMi(d)) {
      throw czh(`'${ad}' yalnızca tam sayılarla çalışır, ${turAdi(d)} verildi.`, islenenIpucu([d]) || { ipucu });
    }
  }
  const tamlar = degerler.map(tamsayiyaDonustur);
  if (tamlar.includes(null)) throw czh(`'${ad}' yalnızca tam sayılarla çalışır, kesirli değer verildi.`, { ipucu });
  return tamlar;
}
function _bitKaydirma(ad, a, n) {   // calisma.egitim_sola_kaydir, egitim_saga_kaydir
  const [x, t] = tamArgumanlar(ad, a, n);
  if (t < 0n || t > 1024n) {
    throw czh(`Kaydırma miktarı 0 ile 1024 arasında olmalıdır (${t} verildi).`, { ipucu: "Geçerli bir kaydırma miktarı girin." });
  }
  return [x, t];
}

const UYGULAMALAR = {
  // BigInt işleçleri Python'unkiler gibi sınırsız uzunlukta iki tümleyenle çalışır
  egitim_bit_ve: (y, [a, b]) => { const [x, z] = tamArgumanlar("bit_ve", a, b); return x & z; },
  egitim_bit_veya: (y, [a, b]) => { const [x, z] = tamArgumanlar("bit_veya", a, b); return x | z; },
  egitim_bit_ozel_veya: (y, [a, b]) => { const [x, z] = tamArgumanlar("bit_özel_veya", a, b); return x ^ z; },
  egitim_bit_degil: (y, [a]) => ~tamArgumanlar("bit_değil", a)[0],
  egitim_sola_kaydir: (y, [a, n]) => { const [x, t] = _bitKaydirma("sola_kaydır", a, n); return x << t; },
  egitim_saga_kaydir: (y, [a, n]) => { const [x, t] = _bitKaydirma("sağa_kaydır", a, n); return x >> t; },
  yerlesik_yazdir: (y, a) => { y.yaz(a.map(metne).join(" ") + "\n"); return null; },
  yerlesik_tur: (y, [v]) => turAdi(v),
  yerlesik_metin: (y, [v]) => metne(v),
  yerlesik_mantik: (y, [v]) => dogruMu(v),
  yerlesik_kopya: (y, [v]) => kopya(v),
  yerlesik_sayi: (y, [v]) => yerlesikSayi(v),
  yerlesik_yazidan_sayi: (y, [m]) => yazidanSayiyaCevir(m),
  yerlesik_sayi_yaz: (y, [s]) => sayiYazisi(s),
  yerlesik_uzunluk: (y, [k]) => {
    if (Array.isArray(k)) return BigInt(k.length);
    if (typeof k === "string") return BigInt(metinUzunlugu(k));
    if (k instanceof Sozluk) return BigInt(k.boyut);
    if (k instanceof Kume) return BigInt(k.boyut);
    throw czh(`${turAdi(k)} türünün uzunluğu bulunamaz.`, { ipucu: "'uzunluk()' işlevi sadece metin, dizi, sözlük ve kümeler ile kullanılabilir." });
  },
  yerlesik_ekle: (y, [dz, e]) => {
    if (dz instanceof Kume) { dz.ekle(e); return dz; }
    if (!Array.isArray(dz)) throw czh(`İlk argüman dizi olmalı, ancak ${turAdi(dz)} verildi.`, { ipucu: "'ekle(dizi, eleman)' şeklinde kullan." });
    dz.push(e); return dz;
  },
  yerlesik_ekli: (y, [dz, e]) => {
    if (!Array.isArray(dz)) throw czh(`İlk argüman dizi olmalı, ancak ${turAdi(dz)} verildi.`, { ipucu: "'ekli(dizi, eleman)' veya 'dizi.ekli(eleman)' şeklinde kullan." });
    return [...dz, e];
  },
  yerlesik_terslen: (y, [dz]) => {
    if (!Array.isArray(dz)) throw czh(`'terslen' işlevi yalnızca dizi üzerinde çalışır, ${turAdi(dz)} verildi.`, { ipucu: "Metin gibi değişmez türler için 'ters()' kullanabilirsin." });
    dz.reverse(); return dz;
  },
  yerlesik_temizlen: (y, [k]) => {
    if (Array.isArray(k)) { k.length = 0; return k; }
    if (k instanceof Sozluk) { k.m.clear(); return k; }
    throw czh(`'temizlen' işlevi yalnızca dizi veya sözlük üzerinde çalışır, ${turAdi(k)} verildi.`);
  },
  yerlesik_cikar: (y, [k, indeks]) => {
    if (k instanceof Kume) {
      if (k.varMi(indeks)) { k.sil(indeks); return indeks; }
      throw czh(`Kümede '${metne(indeks)}' elemanı bulunamadı.`, { ipucu: `Mevcut elemanlar: ${metne(k)}` });
    }
    if (k instanceof Sozluk) {
      if (sozlukteVarMi(k, indeks)) return k.sil(indeks)[1];
      throw czh(`Sözlükte '${metne(indeks)}' anahtarı bulunamadı.`, { ipucu: `Mevcut anahtarlar: ${metne(k.anahtarlar())}` });
    }
    if (!Array.isArray(k)) throw czh("İlk argüman bir dizi veya sözlük olmalıdır.");
    const t = tamsayiyaDonustur(indeks);
    if (t === null) throw sayiBeklenir("Dizi indeksi bir tamsayı olmalıdır.", indeks);
    const n = BigInt(k.length);
    const idx = t >= 0n ? t : n + t;
    if (idx < 0n || idx >= n) throw czh(`Geçersiz dizi indeksi: ${t}`, { ipucu: siraHatasiIpucu(k.length, true) });
    return k.splice(Number(idx), 1)[0];
  },
  yerlesik_ters: (y, [k]) => {
    if (Array.isArray(k)) return k.slice().reverse();
    if (typeof k === "string") return kp(k).reverse().join("");
    throw czh(`${turAdi(k)} türü ters çevrilemez.`, { ipucu: "'ters' işlevi yalnızca dizi ve metinler için geçerlidir. Örnek: ters([1, 2, 3]) veya ters(\"abc\")" });
  },
  yerlesik_aralik: (y, [b, e, a]) => {
    const tb = tamsayiyaDonustur(b), te = tamsayiyaDonustur(e), ta = tamsayiyaDonustur(a);
    if (tb === null || te === null || ta === null) throw sayiBeklenir("Aralık parametreleri tamsayı olmalıdır.", b, e, a);
    if (ta === 0n) throw czh("Aralık adımı 0 olamaz.");
    const sonuc = [];
    const ekle = (v) => { sonuc.push(v); if (sonuc.length > 1000000) ret("Çok uzun aralık"); };
    if (tb <= te && ta > 0n) for (let i = tb; i <= te; i += ta) ekle(i);
    else if (tb >= te && ta < 0n) for (let i = tb; i >= te; i += ta) ekle(i);
    return sonuc;
  },
  yerlesik_dizi: (y, a) => (a.length === 1 && Array.isArray(a[0])) ? a[0].slice()
    : ((a.length === 1 && a[0] instanceof Kume) ? a[0].ogeler() : a.slice()),
  yerlesik_kume: (y, [kaynak]) => {   // yerlesik.yerlesik_kume
    const k = new Kume();
    if (kaynak === null) return k;
    if (Array.isArray(kaynak) || typeof kaynak === "string" || kaynak instanceof Sozluk || kaynak instanceof Kume) {
      for (const x of y.gezOgeleri(kaynak)()) k.ekle(x);
      return k;
    }
    throw czh(`'küme' işlevi dizi, metin, sözlük ya da küme bekler, ${turAdi(kaynak)} verildi.`, { ipucu: "Örnek: küme([1, 2, 2]) ya da {1, 2, 3}" });
  },
  yerlesik_birlesim: (y, [a, b]) => { ikiKume(a, b, "birleşim"); const k = new Kume(); for (const x of [...a.ogeler(), ...b.ogeler()]) k.ekle(x); return k; },
  yerlesik_kesisim: (y, [a, b]) => { ikiKume(a, b, "kesişim"); const k = new Kume(); for (const x of a.ogeler()) if (b.varMi(x)) k.ekle(x); return k; },
  yerlesik_fark: (y, [a, b]) => { ikiKume(a, b, "fark"); const k = new Kume(); for (const x of a.ogeler()) if (!b.varMi(x)) k.ekle(x); return k; },
  yerlesik_alt_kume_mi: (y, [a, b]) => { ikiKume(a, b, "alt_küme_mi"); return a.ogeler().every(x => b.varMi(x)); },
  yerlesik_kume_mi: (y, [d]) => d instanceof Kume,
  yerlesik_sozluk: () => new Sozluk(false),
  yerlesik_al: (y, [s, anahtar, varsayilan]) => {
    if (!(s instanceof Sozluk)) {
      throw czh(`İlk argüman sözlük olmalı, ancak ${turAdi(s)} verildi.`,
        { ipucu: 'Örnek: al(sözlük, "anahtar", 0)' });
    }
    try {
      return s.var(anahtar) ? s.al(anahtar) : (varsayilan === undefined ? null : varsayilan);
    } catch (e) {
      if (e instanceof HashlenemezHata) throw hashlenemezAnahtarHatasi(anahtar);
      throw e;
    }
  },
  yerlesik_anahtarlar: (y, [s]) => {
    if (!(s instanceof Sozluk)) throw czh(`İlk argüman sözlük olmalı, ancak ${turAdi(s)} verildi.`);
    return s.anahtarlar();
  },
  yerlesik_degerler: (y, [s]) => {
    if (!(s instanceof Sozluk)) throw czh(`İlk argüman sözlük olmalı, ancak ${turAdi(s)} verildi.`);
    return s.degerler();
  },
  yerlesik_sirala: (y, [kol, anahtar, ters]) => {
    if (typeof anahtar === "boolean" && ters === null) { ters = anahtar; anahtar = null; }
    const ogeler = diziOgeleri(kol, "sırala");
    if (anahtar !== null) islevMiKontrol(anahtar, "sırala", 'sırala(öğrenciler, ö => ö["not"])');
    const anahtarlar = anahtar !== null ? ogeler.map(o => y.geriCagir(anahtar, [o])) : ogeler;
    return siraliKopya(ogeler, dogruMu(ters === null ? false : ters), anahtarlar);
  },
  yerlesik_esle: (y, [kol, islev]) => {   // yerlesik.yerlesik_esle
    const ogeler = diziOgeleri(kol, "eşle");
    islevMiKontrol(islev, "eşle", "eşle(sayılar, n => n * 2)");
    return ogeler.map(o => y.geriCagir(islev, [o]));
  },
  yerlesik_suz: (y, [kol, islev]) => {    // yerlesik.yerlesik_suz
    const ogeler = diziOgeleri(kol, "süz");
    islevMiKontrol(islev, "süz", "süz(notlar, n => n >= 50)");
    return ogeler.filter(o => dogruMu(y.geriCagir(islev, [o])));
  },
  yerlesik_siralan: (y, [dizi, anahtar, ters]) => {   // yerlesik.yerlesik_siralan
    if (!Array.isArray(dizi)) {
      throw czh(`'sıralan' işlevi yalnızca dizi üzerinde çalışır, ${turAdi(dizi)} verildi.`,
        { ipucu: "Metin gibi değişmez türler için 'sırala()' kullanabilirsin." });
    }
    if (anahtar !== null && !(typeof anahtar === "boolean" && ters === null)) islevMiKontrol(anahtar, "sıralan", 'sıralan(öğrenciler, ö => ö["not"])');
    const sirali = UYGULAMALAR.yerlesik_sirala(y, [dizi, anahtar, ters]);
    dizi.length = sirali.length;
    for (let i = 0; i < sirali.length; i++) dizi[i] = sirali[i];
    return dizi;
  },
  yerlesik_suzul: (y, [dizi, islev]) => {   // yerlesik.yerlesik_suzul
    if (!Array.isArray(dizi)) {
      throw czh(`'süzül' işlevi yalnızca dizi üzerinde çalışır, ${turAdi(dizi)} verildi.`,
        { ipucu: "Metin gibi değişmez türler için 'süz()' kullanabilirsin." });
    }
    islevMiKontrol(islev, "süzül", "süzül(notlar, n => n >= 50)");
    const suzulen = UYGULAMALAR.yerlesik_suz(y, [dizi, islev]);
    dizi.length = suzulen.length;
    for (let i = 0; i < suzulen.length; i++) dizi[i] = suzulen[i];
    return dizi;
  },
  yerlesik_tekil: (y, [dizi]) => {   // yerlesik.yerlesik_tekil
    if (!Array.isArray(dizi)) throw czh(`'tekil' işlevi bir dizi bekliyor, ${turAdi(dizi)} verildi.`);
    const sonuc = [], gorulenKod = new Set(), gorulenNesne = new Set(), gorulenHashsiz = [];
    for (const oge of dizi) {
      if (typeof oge === "boolean") {
        const k = "B:" + (oge ? "1" : "0");
        if (!gorulenKod.has(k)) { gorulenKod.add(k); sonuc.push(oge); }
      } else if (kesirSayisiMi(oge)) {
        const k = "N:" + anahtarKodu(oge);
        if (!gorulenKod.has(k)) { gorulenKod.add(k); sonuc.push(oge); }
      } else if (oge === null) {
        if (!gorulenKod.has("null")) { gorulenKod.add("null"); sonuc.push(oge); }
      } else if (typeof oge === "string") {
        const k = "M:" + oge;
        if (!gorulenKod.has(k)) { gorulenKod.add(k); sonuc.push(oge); }
      } else if (Array.isArray(oge) || oge instanceof Sozluk || oge instanceof Kume || oge instanceof OrnekNesnesi) {
        const t = pyTur(oge);
        if (!gorulenHashsiz.some(x => pyTur(x) === t && pyEsit(x, oge))) {
          gorulenHashsiz.push(oge);
          sonuc.push(oge);
        }
      } else {
        if (!gorulenNesne.has(oge)) { gorulenNesne.add(oge); sonuc.push(oge); }
      }
    }
    return sonuc;
  },
  yerlesik_tekilles: (y, [dizi]) => {   // yerlesik.yerlesik_tekilles
    if (!Array.isArray(dizi)) throw czh(`'tekilleş' işlevi yalnızca dizi üzerinde çalışır, ${turAdi(dizi)} verildi.`);
    const t = UYGULAMALAR.yerlesik_tekil(y, [dizi]);
    dizi.length = t.length;
    for (let i = 0; i < t.length; i++) dizi[i] = t[i];
    return dizi;
  },
  yerlesik_say: (y, [dizi, olcut]) => {   // yerlesik.yerlesik_say
    if (olcut === undefined) {   // verilmedi; 'boş' sayılacak bir değerdir
      if (Array.isArray(dizi)) return BigInt(dizi.length);
      if (typeof dizi === "string") return BigInt(metinUzunlugu(dizi));
      if (dizi instanceof Sozluk || dizi instanceof Kume) return BigInt(dizi.boyut);
      throw czh(`'say' işlevi dizi, metin, sözlük veya küme bekliyor, ${turAdi(dizi)} verildi.`);
    }
    const ogeler = diziOgeleri(dizi, "say");
    if (cagrilabilirMi(olcut)) {
      let adet = 0n;
      for (const x of ogeler) if (dogruMu(y.geriCagir(olcut, [x]))) adet += 1n;
      return adet;
    }
    if (typeof dizi === "string" && typeof olcut === "string") return metinSayisi(dizi, olcut);
    let adet = 0n;
    const ob = typeof olcut === "boolean";
    for (const x of ogeler) if ((typeof x === "boolean") === ob && pyEsit(x, olcut)) adet += 1n;
    return adet;
  },
  yerlesik_grupla: (y, [dizi, anahtar]) => {   // yerlesik.yerlesik_grupla
    const ogeler = diziOgeleri(dizi, "grupla");
    islevMiKontrol(anahtar, "grupla", "grupla(sayılar, x => x % 2)");
    const sonuc = new Sozluk(false);
    for (const oge of ogeler) {
      const k = y.geriCagir(anahtar, [oge]);
      let liste;
      try {
        liste = sonuc.al(k);
        if (liste === undefined) { liste = []; sonuc.koy(k, liste); }
      } catch (e) {
        if (e instanceof HashlenemezHata) throw czh(`Gruplama anahtarı olarak ${turAdi(k)} türü kullanılamaz.`);
        throw e;
      }
      liste.push(oge);
    }
    return sonuc;
  },
  yerlesik_hepsi_mi: (y, [dizi, olcut]) => {   // yerlesik.yerlesik_hepsi_mi
    const ogeler = diziOgeleri(dizi, "hepsi_mi");
    if (olcut !== null) {
      islevMiKontrol(olcut, "hepsi_mi", "hepsi_mi(sayılar, x => x > 0)");
      for (const x of ogeler) if (!dogruMu(y.geriCagir(olcut, [x]))) return false;
      return true;
    }
    for (const x of ogeler) if (!dogruMu(x)) return false;
    return true;
  },
  yerlesik_herhangi_mi: (y, [dizi, olcut]) => {   // yerlesik.yerlesik_herhangi_mi
    const ogeler = diziOgeleri(dizi, "herhangi_mi");
    if (olcut !== null) {
      islevMiKontrol(olcut, "herhangi_mi", "herhangi_mi(sayılar, x => x > 0)");
      for (const x of ogeler) if (dogruMu(y.geriCagir(olcut, [x]))) return true;
      return false;
    }
    for (const x of ogeler) if (dogruMu(x)) return true;
    return false;
  },
  yerlesik_bayt_sayisi: (y, [m]) => {   // yerlesik.yerlesik_bayt_sayisi
    if (typeof m !== "string") throw czh(`'bayt_sayısı' bir metin bekliyor, ${turAdi(m)} verildi.`, { ipucu: "'bayt_sayısı(metin)' şeklinde kullan." });
    return utf8BaytSayisi(m);
  },
  yerlesik_baytlar: (y, [m]) => {   // yerlesik.yerlesik_baytlar
    if (typeof m !== "string") throw czh(`'baytlar' bir metin bekliyor, ${turAdi(m)} verildi.`, { ipucu: "'baytlar(metin)' şeklinde kullan." });
    return utf8Baytlari(m);
  },
  yerlesik_karakter_sayisi: (y, [m]) => {   // yerlesik.yerlesik_karakter_sayisi
    if (typeof m !== "string") throw czh(`'karakter_sayısı' bir metin bekliyor, ${turAdi(m)} verildi.`, { ipucu: "'karakter_sayısı(metin)' şeklinde kullan." });
    return BigInt(metinUzunlugu(m));
  },
  yerlesik_karakterler: (y, [m]) => {   // yerlesik.yerlesik_karakterler
    if (typeof m !== "string") throw czh(`'karakterler' bir metin bekliyor, ${turAdi(m)} verildi.`, { ipucu: "'karakterler(metin)' şeklinde kullan." });
    return kp(m).slice();
  },
  yerlesik_kes_bol: (y, [a, b]) => kesHesapla(a, b, "kes_böl")[0],
  yerlesik_kes_kalan: (y, [a, b]) => kesHesapla(a, b, "kes_kalan")[1],
  yerlesik_yakin_mi: (y, [a, b, tolerans]) => {   // yerlesik.yerlesik_yakin_mi
    kesirSayiKontrol(a, b, "yakın_mı");
    if (!kesirSayisiMi(tolerans)) throw sayiBeklenir(`'yakın_mı' toleransı bir sayı olmalıdır, ${turAdi(tolerans)} verildi.`, tolerans);
    const da = od(kesirOndalik(a)), db = od(kesirOndalik(b)), dtol = od(kesirOndalik(tolerans));
    const fark = ondalikMutlak(ondalikCikar(da, db));
    const ma = ondalikMutlak(da), mb = ondalikMutlak(db);
    let olcek = new Ondalik(0, 1n, 0);
    if (ondalikKarsilastir(ma, olcek) > 0) olcek = ma;
    if (ondalikKarsilastir(mb, olcek) > 0) olcek = mb;
    const esik = ondalikCarp(dtol, olcek);
    return ondalikKarsilastir(fark, esik) <= 0;
  },
  yerlesik_toplam: (y, [dz, b]) => {
    if (dz instanceof Kume) dz = dz.ogeler();
    if (!Array.isArray(dz)) throw czh(`'toplam' işlevi bir dizi bekliyor, ${turAdi(dz)} verildi.`);
    let s = sayiNormalize(b, "toplam");
    for (const e of dz) s = islem(s, "+", sayiNormalize(e, "toplam"));
    return s;
  },
  yerlesik_carpim: (y, [dz, b]) => {
    if (dz instanceof Kume) dz = dz.ogeler();
    if (!Array.isArray(dz)) throw czh(`'çarpım' işlevi bir dizi bekliyor, ${turAdi(dz)} verildi.`);
    let s = sayiNormalize(b, "çarpım");
    for (const e of dz) s = islem(s, "*", sayiNormalize(e, "çarpım"));
    return s;
  },
  yerlesik_ortalama: (y, [dz]) => {
    if (dz instanceof Kume) dz = dz.ogeler();
    if (!Array.isArray(dz)) throw czh(`'ortalama' işlevi bir dizi bekliyor, ${turAdi(dz)} verildi.`);
    if (!dz.length) throw czh("Boş dizinin ortalaması hesaplanamaz.");
    let s = 0n;
    for (const e of dz) s = islem(s, "+", sayiNormalize(e, "ortalama"));
    return islem(s, "/", BigInt(dz.length));
  },
  yerlesik_en_buyuk: (y, [dz, an]) => enUcBul(y, dz, an, "en_büyük", true),
  yerlesik_en_kucuk: (y, [dz, an]) => enUcBul(y, dz, an, "en_küçük", false),
  yerlesik_mutlak: (y, [s]) => {
    if (s instanceof Kesir) return new Kesir(s.p < 0n ? -s.p : s.p, s.q);
    if (!sayiMi(s)) throw sayiBeklenir("Mutlak değer için bir sayı gereklidir.", s);
    if (typeof s === "boolean") return s ? 1n : 0n;
    if (tamMi(s)) return s < 0n ? -s : s;
    return ondalikMutlak(s);
  },
  yerlesik_bicimle: (y, [d, b, g, h]) => {   // yerlesik.yerlesik_bicimle (aynı denetim sırası ve iletiler)
    const sayiMiF = typeof d === "bigint" || d instanceof Ondalik || d instanceof Kesir;
    let metin;
    if (b !== null) {
      const tb = tamsayiyaDonustur(b);
      if (tb === null || tb < 0n || tb > 100n) throw czh("'biçimle' işlevinde basamak 0 ile 100 arasında bir tam sayı olmalıdır.");
      if (!sayiMiF) {
        throw czh(`'biçimle' işlevinde basamak yalnız sayılarla kullanılabilir, ${turAdi(d)} verildi.`,
          { ipucu: "Metni hizalamak için yalnız genişlik ver: biçimle(ad, genişlik: 10)" });
      }
      const nb = Number(tb);
      metin = ondalikSabitMetin(quantizeYukari(od(kesirOndalik(d)), -nb), nb);
    } else metin = metne(d);
    const tg = tamsayiyaDonustur(g);
    if (tg === null || tg < 0n || tg > 1000n) throw czh("'biçimle' işlevinde genişlik 0 ile 1000 arasında bir tam sayı olmalıdır.");
    let yon;
    if (h === null) yon = sayiMiF ? "sağ" : "sol";
    else {
      const k = typeof h === "string" ? turkceKucuk(pyStrip(h)) : null;
      yon = k !== null && sahip(BICIMLE_HIZALAR, k) ? BICIMLE_HIZALAR[k] : undefined;
      if (yon === undefined) throw czh("'biçimle' işlevinde hizala \"sol\", \"sağ\" ya da \"orta\" olmalıdır.");
    }
    const eksik = Number(tg) - kpUzunluk(metin);
    if (eksik <= 0) return metin;
    if (yon === "sol") return metin + " ".repeat(eksik);
    if (yon === "sağ") return " ".repeat(eksik) + metin;
    const sol = Math.floor(eksik / 2);
    return " ".repeat(sol) + metin + " ".repeat(eksik - sol);
  },
  yerlesik_grafik_ciz: (y, [veri, g, baslik]) => {   // yerlesik.yerlesik_grafik_ciz (aynı denetim sırası ve iletiler)
    let ogeler;
    if (veri instanceof Sozluk && !veri.modul) ogeler = Array.from(veri.m.values(), ([k, v]) => [metne(k), `'${metne(k)}'`, v]);
    else if (Array.isArray(veri)) ogeler = veri.map((v, i) => [String(i), `[${i}]`, v]);
    else throw czh(`'grafik_çiz' işlevi sözlük ya da sayı dizisi bekler, ${turAdi(veri)} verildi.`, { ipucu: "Örnek: grafik_çiz({\"elma\": 12, \"armut\": 7})" });
    const tg = tamsayiyaDonustur(g);
    if (tg === null || tg < 1n || tg > 200n) throw czh("'grafik_çiz' işlevinde genişlik 1 ile 200 arasında bir tam sayı olmalıdır.");
    for (const [, yer, v] of ogeler) {
      if (!(typeof v === "bigint" || v instanceof Ondalik || v instanceof Kesir)) throw czh(`'grafik_çiz' yalnız sayıları çizer; ${yer} için ${turAdi(v)} verildi.`);
      if (sayiKarsilastir(v, 0n) < 0) throw czh(`'grafik_çiz' negatif değer çizemez; ${yer} için ${metne(v)} verildi.`);
    }
    if (!ogeler.length) throw czh("'grafik_çiz' için çizilecek değer yok (veri boş).");
    const kesirler = ogeler.map(([, , v]) => kesireCevir(v));
    const eb = kesirler.reduce((a, b) => (kesirKars(a, b) >= 0 ? a : b));
    const ew = Math.max(...ogeler.map(([e]) => kpUzunluk(e)));
    const satirlar = baslik === null ? [] : [metne(baslik)];
    ogeler.forEach(([etiket, , v], i) => {
      const f = kesirler[i];   // sekizde = taban(v / en_büyük * genişlik * 8 + 1/2), kesin (Python: Fraction)
      const sekizde = eb.p === 0n ? 0n : (16n * tg * f.p * eb.q + f.q * eb.p) / (2n * f.q * eb.p);
      const artan = Number(sekizde % 8n);
      satirlar.push(etiket + " ".repeat(ew - kpUzunluk(etiket)) + " │" + "█".repeat(Number(sekizde / 8n)) +
        (artan ? GRAFIK_PARCALARI[artan - 1] : "") + " " + metne(v));
    });
    y.yaz(satirlar.join("\n") + "\n");
    return null;
  },
  yerlesik_yuvarla: (y, [s, b]) => {
    if (s instanceof Kesir) s = kesirOndalik(s);
    if (!sayiMi(s)) throw sayiBeklenir("Yuvarlama için bir sayı gereklidir.", s);
    const tb = tamsayiyaDonustur(b);
    if (tb === null) throw sayiBeklenir("Yuvarlama basamağı tamsayı olmalıdır.", b);
    if (tb > 1000n || tb < -1000n) ret("Çok büyük yuvarlama basamağı");
    const nb = Number(tb);
    const q = quantizeYukari(od(s), -nb);
    return nb <= 0 ? ondalikKesik(q) : q;
  },
  yerlesik_karekok: (y, [s]) => {
    if (s instanceof Kesir) s = kesirOndalik(s);
    if (!sayiMi(s)) throw sayiBeklenir("Karekök için bir sayı gereklidir.", s);
    if (sayiKarsilastir(s, 0n) < 0) throw czh("Negatif sayıların karekökü alınamaz.");
    return ondalikSonucTamsa(ondalikKok(od(s)));
  },
  yerlesik_sinus: (y, [derece]) => {
    const r = _trigDereceRadyan(derece);
    return _trigSonuc(_trigF64(r, "sin"));
  },
  yerlesik_kosinus: (y, [derece]) => {
    const r = _trigDereceRadyan(derece);
    return _trigSonuc(_trigF64(r, "cos"));
  },
  yerlesik_tanjant: (y, [derece]) => {
    const r = _trigDereceRadyan(derece);
    return _trigSonuc(_trigF64(r, "tan"));
  },
  yerlesik_arksinus: (y, [s]) =>
    _dereceyeCevir(_asinF64(_birAraligi(_logSayisi(s, "Arksinüs için bir sayı gereklidir."), "Arksinüs"), false)),
  yerlesik_arkkosinus: (y, [s]) =>
    _dereceyeCevir(_asinF64(_birAraligi(_logSayisi(s, "Arkkosinüs için bir sayı gereklidir."), "Arkkosinüs"), true)),
  yerlesik_arktanjant: (y, [dikey, yatay]) => {
    const d = _logSayisi(dikey, "Arktanjant için bir sayı gereklidir.");
    return _dereceyeCevir(_atan2F64(d + 0, _logSayisi(yatay, "Arktanjant için bir sayı gereklidir.") + 0));
  },
  yerlesik_ln: (y, [s]) => {
    const x = _logSayisi(s, "Logaritma için bir sayı gereklidir.");
    _logDenetle(s, x);
    return ondalikMetinden(String(_lnF64(x)));
  },
  yerlesik_logaritma: (y, [s, taban]) => {
    const x = _logSayisi(s, "Logaritma için bir sayı gereklidir.");
    const t = _logSayisi(taban, "Logaritma tabanı bir sayı olmalıdır.");
    _logDenetle(s, x);
    if (t <= 0 || t === 1) throw czh("Logaritma tabanı 0'dan büyük ve 1'den farklı olmalıdır.");
    let r;
    if (t === 10) r = _log10F64(x);
    else if (t === 2) r = _log2F64(x);
    else {
      r = _lnF64(x) / _lnF64(t);
      const tam = Math.round(r);
      if (Math.abs(r - tam) < 1e-9 && Math.abs(tam) <= 1024 && t ** tam === x) r = tam;
    }
    return ondalikMetinden(String(r));
  },
  yerlesik_ustel: (y, [us]) => {
    const x = _logSayisi(us, "Üstel işlev için bir sayı gereklidir.");
    if (x > 709.782712893384) throw czh("Üstel işlevin sonucu çok büyük: üs en çok 709 olabilir.");
    return ondalikMetinden(String(_expF64(x)));
  },
  yerlesik_taban: (y, [s]) => {
    if (s instanceof Kesir) return pyTamBol(s.p, s.q);
    if (!sayiMi(s)) throw sayiBeklenir("Argüman bir sayı olmalıdır.", s);
    if (typeof s === "boolean") return s ? 1n : 0n;
    return tamMi(s) ? s : ondalikTaban(s);
  },
  yerlesik_tavan: (y, [s]) => {
    if (s instanceof Kesir) return -pyTamBol(-s.p, s.q);
    if (!sayiMi(s)) throw sayiBeklenir("Argüman bir sayı olmalıdır.", s);
    if (typeof s === "boolean") return s ? 1n : 0n;
    return tamMi(s) ? s : ondalikTavan(s);
  },
  yerlesik_kucuk_harf: (y, [m]) => { metinArgumaniDenetle(m, "küçük_harf"); return turkceKucuk(m); },
  yerlesik_buyuk_harf: (y, [m]) => { metinArgumaniDenetle(m, "büyük_harf"); return turkceBuyuk(m); },
  yerlesik_cift_mi: (y, [s]) => { sayiArgumanDenetle(s, "çift_mi"); const t = tamsayiyaDonustur(s); return t === null ? false : pyMod(t, 2n) === 0n; },
  yerlesik_tek_mi: (y, [s]) => { sayiArgumanDenetle(s, "tek_mi"); const t = tamsayiyaDonustur(s); return t === null ? false : pyMod(t, 2n) !== 0n; },
  yerlesik_asal_mi: (y, [s]) => {   // yerlesik.yerlesik_asal_mi: tek bölenler karekökü geçmeyene dek
    sayiArgumanDenetle(s, "asal_mı");
    const t = tamsayiyaDonustur(s);
    if (t === null || t < 2n) return false;
    if (t === 2n) return true;
    if (t % 2n === 0n) return false;
    if (t < 9007199254740992n) {   // 2^53 altı: Number ile kesin ve hızlı (fazladan denenen bölen sonucu değiştirmez)
      const n = Number(t), sinir = Math.floor(Math.sqrt(n));
      for (let b = 3; b <= sinir; b += 2) if (n % b === 0) return false;
      return true;
    }
    for (let b = 3n; b * b <= t; b += 2n) {
      if (t % b === 0n) return false;
      if (b > 10000000n) ret("Çok büyük sayının asallık denetimi çevrimdışı motorda desteklenmiyor");
    }
    return true;
  },
  yerlesik_pozitif_mi: (y, [s]) => { sayiArgumanDenetle(s, "pozitif_mi"); return sayiKarsilastir(s, 0n) > 0; },
  yerlesik_negatif_mi: (y, [s]) => { sayiArgumanDenetle(s, "negatif_mi"); return sayiKarsilastir(s, 0n) < 0; },
  yerlesik_tam_mi: (y, [v]) => tamsayiyaDonustur(v) !== null,
  yerlesik_bos_mu: (y, [v]) => v === null || ((typeof v === "string" || Array.isArray(v)) && v.length === 0) || ((v instanceof Sozluk || v instanceof Kume) && v.boyut === 0),
  yerlesik_sayi_mi: (y, [v]) => typeof v === "bigint" || v instanceof Ondalik || v instanceof Kesir,
  yerlesik_kesir_mi: (y, [v]) => v instanceof Kesir,
  yerlesik_kesir: (y, [pay, payda]) => {   // yerlesik.yerlesik_kesir
    if (payda === null) {
      if (pay instanceof Kesir) return pay;
      if (typeof pay === "bigint") return new Kesir(pay, 1n);
      if (pay instanceof Ondalik) return ondalikKesir(pay);
      if (typeof pay === "string") {
        const m = /^([+-]?[0-9]+)[ \t]*\/[ \t]*([+-]?[0-9]+)$/.exec(pyStrip(pay));
        if (m) {
          const q = BigInt(m[2].replace(/^\+/, ""));
          if (q === 0n) throw czh("Kesrin paydası sıfır olamaz.");
          return kesirYap(BigInt(m[1].replace(/^\+/, "")), q);
        }
        let s;
        try { s = yerlesikSayi(pay); }
        catch (e) {
          if (e instanceof PHata) throw czh(`'${pay}' bir kesre dönüştürülemedi.`, { ipucu: 'Örnek: kesir("3/4") ya da kesir(3, 4)' });
          throw e;
        }
        return typeof s === "bigint" ? new Kesir(s, 1n) : ondalikKesir(s);
      }
      throw czh(`'kesir' işlevi sayı ya da "3/4" biçiminde metin bekler, ${turAdi(pay)} verildi.`, { ipucu: "Örnek: kesir(3, 4)" });
    }
    const tp = tamsayiyaDonustur(pay), tq = tamsayiyaDonustur(payda);
    if (tp === null || tq === null) throw czh("'kesir(pay, payda)' için pay ve payda tam sayı olmalıdır.", { ipucu: "Örnek: kesir(3, 4)" });
    if (tq === 0n) throw czh("Kesrin paydası sıfır olamaz.");
    return kesirYap(tp, tq);
  },
  yerlesik_pay: (y, [s]) => {
    if (typeof s === "boolean" || !kesirSayisiMi(s)) throw sayiBeklenir(`'pay' işlevi bir sayı bekler, ${turAdi(s)} verildi.`, s);
    return kesireCevir(s).p;
  },
  yerlesik_payda: (y, [s]) => {
    if (typeof s === "boolean" || !kesirSayisiMi(s)) throw sayiBeklenir(`'payda' işlevi bir sayı bekler, ${turAdi(s)} verildi.`, s);
    return kesireCevir(s).q;
  },
  yerlesik_metin_mi: (y, [v]) => typeof v === "string",
  yerlesik_dizi_mi: (y, [v]) => Array.isArray(v),
  yerlesik_sozluk_mu: (y, [v]) => v instanceof Sozluk,
  yerlesik_mantik_mi: (y, [v]) => typeof v === "boolean",
  yerlesik_dogrula: (y, [kosul, mesaj]) => {
    if (dogruMu(kosul)) return null;
    const m = mesaj === null ? "Doğrulama başarısız." : (typeof mesaj === "string" ? mesaj : metne(mesaj));
    throw new PHata("DogrulamaHatasi", m);
  },
  yerlesik_hata_firlat: (y, [m]) => { throw czh(typeof m === "string" ? m : metne(m)); },
  yerlesik_ek: (y, [d, e]) => yerlesikEk(d, e),
  yerlesik_rastgele: (y, [a, u]) => {
    let ta = tamsayiyaDonustur(a), tu = tamsayiyaDonustur(u);
    if (ta === null || tu === null) throw sayiBeklenir("'rastgele' işlevinin sınırları tamsayı olmalıdır.", a, u);
    if (ta > tu) [ta, tu] = [tu, ta];
    y.rastgeleKullanildi = true;
    return rastgeleTam(ta, tu);
  },
  yerlesik_bol: (y, [m, ay]) => {
    if (typeof m !== "string") throw czh("İlk argüman bir metin olmalıdır.");
    if (ay === null || ay === "") return pyBosluklaBol(m);
    return m.split(typeof ay === "string" ? ay : metne(ay));  // yerlesik_bol: metne(ayırıcı)
  },
  yerlesik_birlestir: (y, [l, ay]) => {
    if (!Array.isArray(l)) throw czh("İlk argüman bir dizi olmalıdır.");
    return l.map(metne).join(typeof ay === "string" ? ay : metne(ay));
  },
  yerlesik_degistir: (y, [m, eski, yeni]) => {
    if (typeof m !== "string") throw czh("İlk argüman bir metin olmalıdır.");
    if (typeof eski !== "string") eski = metne(eski);
    if (typeof yeni !== "string") yeni = metne(yeni);
    if (eski === "") { const h = kp(m); return yeni + h.join(yeni) + (h.length ? yeni : ""); }
    return m.split(eski).join(yeni);
  },
  yerlesik_kirp: (y, [m]) => { if (typeof m !== "string") throw czh("Argüman bir metin olmalıdır."); return pyStrip(m); },
  yerlesik_baslar_mi: (y, [m, o]) => { if (typeof m !== "string") return false; return m.startsWith(typeof o === "string" ? o : metne(o)); },
  yerlesik_biter_mi: (y, [m, o]) => { if (typeof m !== "string") return false; return m.endsWith(typeof o === "string" ? o : metne(o)); },
  yerlesik_bul: (y, [h, a, b]) => {
    if (typeof h !== "string" && !Array.isArray(h)) throw czh(`'bul' işlevi bir metin ya da dizi bekliyor, ${turAdi(h)} verildi.`);
    if (typeof h === "string" && typeof a !== "string") throw czh(`'bul' bir metnin içinde yalnız metin arayabilir, ${turAdi(a)} verildi.`,
      { ipucu: "Sayıyı aramak için önce metne çevir: bul(m, metin(5))" });
    const bas = b === undefined ? 0n : tamsayiyaDonustur(b);
    if (bas === null || bas < 0n) throw czh("'bul' başlangıcı 0 ya da daha büyük bir tam sayı olmalıdır.");
    if (typeof h === "string") {
      const k = kp(h);
      if (bas > BigInt(k.length)) return null;
      const atlanan = k.slice(0, Number(bas)).join("").length, yer = h.indexOf(a, atlanan);
      return yer < 0 ? null : bas + BigInt(kpUzunluk(h.slice(atlanan, yer)));
    }
    if (bas < BigInt(h.length)) for (let i = Number(bas); i < h.length; i++) if (h[i] === a || pyEsit(h[i], a)) return BigInt(i);
    return null;
  },
  yerlesik_icerir_mi: (y, [h, a]) => {
    if (typeof h === "string") {
      if (typeof a !== "string") throw czh(`'içerir_mi' bir metnin içinde yalnız metin arayabilir, ${turAdi(a)} verildi.`,
        { ipucu: "Sayıyı aramak için önce metne çevir: içerir_mi(m, metin(5))" });
      return h.includes(a);
    }
    if (Array.isArray(h)) return listedeVarMi(h, a);
    if (h instanceof Sozluk) return sozlukteVarMi(h, a);
    if (h instanceof Kume) return h.varMi(a);
    return false;
  },
  sinirli_bekle: (y, [s]) => { beklemeSuresi(s); return null; },
  sinirli_ari: (y, [islev, ...args]) => {   // calisma.arinin_isi
    if (!cagrilabilirMi(islev)) {
      throw czh(`'arı_başlat' işlevinin ilk argümanı bir işlev olmalıdır, ${turAdi(islev)} verildi.`,
        { ipucu: "İşlevi parantezsiz ver, argümanlarını ardından yaz: arı_başlat(topla, 2, 3)" });
    }
    return y.ariBaslat(() => y.geriCagir(islev, args), "İşçi Arı");
  },
  sinirli_kuyruk: (y, [kapasite]) => {
    const goz = kapasite === undefined ? 0n : tamsayiyaDonustur(kapasite);
    if (goz === null) throw sayiBeklenir("Kuyruğun kapasitesi bir tam sayı olmalıdır.", kapasite);
    return new PetekKuyrugu(goz);
  },
  yerlesik_json_coz: (y, [m]) => pyJsonLoads(m),
  yerlesik_json_metin: (y, [d, g]) => pyJsonDumps(d, g === undefined ? null : g),
  ileri: (y, [m]) => y.cizim.ilerle(cizimSayisi(m === undefined ? 50n : m, "ileri"), "ileri"),
  geri: (y, [m]) => y.cizim.ilerle(-cizimSayisi(m === undefined ? 50n : m, "geri"), "geri"),
  saga_don: (y, [d]) => y.cizim.don(-cizimSayisi(d === undefined ? 60n : d, "sağa_dön")),
  sola_don: (y, [d]) => y.cizim.don(cizimSayisi(d === undefined ? 60n : d, "sola_dön")),
  petek_ciz: (y, [k]) => y.cizim.petekCiz(cizimSayisi(k === undefined ? 40n : k, "petek_çiz")),
  renk: (y, [r]) => y.cizim.renkAyarla(r),
  ekrana_ciz: (y, [g, u]) => { y.yaz(y.cizim.ekranaCiz(g === undefined ? 45n : g, u === undefined ? 18n : u)); return null; },
  kalem_kaldir: (y) => { y.cizim.kalem = false; return false; },
  kalem_indir: (y) => { y.cizim.kalem = true; return true; },
  git: (y, [a, b]) => y.cizim.git(a, b),
  konum: (y) => y.cizim.konum(),
  aci: (y) => petekSayisi(y.cizim.yon),
  cizim_temizle: (y) => { y.cizim.sifirla(); return null; },
  cizim_svg: (y) => y.cizim.svgUret(),
};
function ondalikSabitMetin(q, nb) {   // format(Decimal, "f"), nb ondalık basamak; eksi sıfır işaretsiz yazılır
  let k = q.k;
  if (q.us > -nb) k *= onK(q.us + nb);
  else if (q.us < -nb) ret("Beklenmeyen ondalık üssü");
  let s = k.toString();
  if (nb > 0) {
    if (s.length <= nb) s = "0".repeat(nb - s.length + 1) + s;
    s = s.slice(0, s.length - nb) + "." + s.slice(s.length - nb);
  }
  return (q.isaret && k !== 0n ? "-" : "") + s;
}
const BICIMLE_HIZALAR = { "sol": "sol", "sağ": "sağ", "sag": "sağ", "orta": "orta" };
const GRAFIK_PARCALARI = "▏▎▍▌▋▊▉";   // yerlesik._GRAFIK_PARCALARI: sekizde bir ... yedi sekizde bir
function quantizeYukari(d, us) {   // Decimal.quantize(1e{us}, ROUND_HALF_UP)
  if (us < ETINY || us > EMAX) ret("quantize üs sınırı");
  if (d.k === 0n) return duzelt(new Ondalik(d.isaret, 0n, us));
  const adj = basamak(d.k) + d.us - 1;
  if (adj > EMAX || adj - us + 1 > PREC) ret("quantize: sonuç 28 basamağa sığmıyor (Python InvalidOperation)");
  let k;
  if (d.us >= us) k = d.k * onK(d.us - us);
  else {
    let basamakS = basamak(d.k) + d.us - us, kk = d.k;
    if (basamakS < 0) { kk = 1n; basamakS = 0; }
    const at = basamak(kk) - basamakS;
    const bol = onK(at);
    k = kk / bol;
    if ((kk % bol) * 2n >= bol) k += 1n;
  }
  if (basamak(k) > PREC) ret("quantize: sonuç 28 basamağa sığmıyor (Python InvalidOperation)");
  return duzelt(new Ondalik(d.isaret, k, us));
}

function yerlesikIslevi(y, ad, kod) {
  if (kod.t === "kapali") return kapaliIslev(ad);
  const anahtar = kod.k;
  if (y.yerlesikOnbellek.has(anahtar)) return y.yerlesikOnbellek.get(anahtar);
  const f = new YerlesikIslev(anahtar, UYGULAMALAR[anahtar] || null, kod.b || null, kod.i || null);
  y.yerlesikOnbellek.set(anahtar, f);
  return f;
}
function yerlesikOrtamiKur(y) {
  y.yerlesikOnbellek = new Map();
  for (const [ad, kod] of VERI.yerlesikler) {
    let deger;
    if (kod.t === "ondalik") deger = ondalikMetinden(kod.v);
    else { deger = yerlesikIslevi(y, ad, kod); deger.adlar.add(ad); }
    y.anaOrtam.tanimla(ad, deger);
  }
  y.anaOrtam.yerlesikleriBelirle();
}
function cizimModulu(y) {
  const m = new Sozluk(true);
  for (const [ad, kod] of VERI.cizim_modulu) m.koy(ad, yerlesikIslevi(y, ad, kod));
  return m;
}

// ===========================================================================
// 11. Giriş noktası (web.py: petek_kodu_calistir karşılığı)
// ===========================================================================

const DESTEK_DISI_ON = "⚠️ Çevrimdışı motor bu programı çalıştıramıyor";
const DESTEK_DISI_SON = "Tam Petek için bilgisayarında 'petek ogretici' (ya da 'python3 ana.py ogretici') çalıştır.";

// Çağıran adım sınırını değiştirebilir: calistir(kod, { adimSiniri: 50000000 }) (Infinity: sınırsız); yoksa ADIM_SINIRI
function adimSiniriSec(secenekler) {
  const s = secenekler && secenekler.adimSiniri;
  return (typeof s === "number" && s > 0) ? s : ADIM_SINIRI;
}

// belirtec.py: _satir_ici_yorum_baslangici + kip_belirle ile birebir
function satirIciTirnakSonu(satir, baslangicTirnak) {
  let tirnak = baslangicTirnak;
  if (tirnak === null && !satir.includes("#") && !satir.includes('"') && !satir.includes("'")) return null;
  let kacis = false, idx = 0;
  const n = satir.length;
  while (idx < n) {
    const ch = satir[idx];
    if (tirnak !== null) {
      if (kacis) { kacis = false; idx += 1; }
      else if (ch === "\\") { kacis = true; idx += 1; }
      else if (tirnak.length === 3 && satir.slice(idx, idx + 3) === tirnak) { tirnak = null; idx += 3; }
      else if (tirnak.length === 1 && ch === tirnak) { tirnak = null; idx += 1; }
      else idx += 1;
    } else {
      if (ch === '"' || ch === "'") {
        if (satir.slice(idx, idx + 3) === ch.repeat(3)) { tirnak = ch.repeat(3); idx += 3; }
        else { tirnak = ch; idx += 1; }
      } else if (ch === "#") return null;
      else idx += 1;
    }
  }
  return tirnak;
}
function kipBelirle(kaynakKod, dosya) {
  if (!kaynakKod) return ["eğitim", 0];
  const satirlar = kaynakKod.split(/\r\n|\n|\r/);
  let kodGoruldu = false, blokYorumIci = false, metinTirnak = null;
  const bulunanlar = [];
  for (let i = 0; i < satirlar.length; i++) {
    const satirNo = i + 1, satir = satirlar[i];
    if (metinTirnak !== null) { metinTirnak = satirIciTirnakSonu(satir, metinTirnak); continue; }
    let s = pyStrip(satir);
    if (!s) continue;
    if (blokYorumIci) {
      const k = s.indexOf("*/");
      if (k < 0) continue;
      s = pyStrip(s.slice(k + 2));
      blokYorumIci = false;
    }
    while (s.startsWith("/*")) {
      const k = s.indexOf("*/", 2);
      if (k >= 0) s = pyStrip(s.slice(k + 2));
      else { blokYorumIci = true; s = ""; }
    }
    if (!s) continue;
    if (s.startsWith("#")) {
      if (/^\s/.test(satir)) continue;
      const m = /^#\s*kip\s*:\s*(.*)$/.exec(s);
      if (m) {
        const ham = pyStrip(m[1]);
        const kip = ham === "sistem" ? "sistem" : (ham === "eğitim" || ham === "egitim" ? "eğitim" : null);
        const sutun = satir.indexOf("#") + 1;
        if (kodGoruldu) {
          if (kip === null) continue;
          throw new PHata("SozcukHatasi", "Kip bildirimi dosyanın başında, ilk koddan önce olmalı.",
            { satir: satirNo, sutun, dosya, kaynak: kaynakKod, ipucu: "Kip bildirimini dosyanın ilk kod satırından öncesine taşı." });
        }
        if (kip === null) {
          const kucuk = ham.toLowerCase();
          let oneri = null, enIyi = 0.3;
          for (const aday of ["eğitim", "sistem"]) {
            const r = diffOran(kucuk, aday);
            if (r >= enIyi && (oneri === null || r > enIyi)) { enIyi = r; oneri = aday; }
          }
          const ipucu = oneri ? oneriCumlesi(oneri) : "Geçerli kipler: eğitim, sistem";
          throw new PHata("SozcukHatasi", `Bilinmeyen kip '${ham}'. Geçerli kipler: eğitim, sistem.`,
            { satir: satirNo, sutun, dosya, kaynak: kaynakKod, ipucu });
        }
        bulunanlar.push([kip, satirNo, ham, sutun]);
      }
    } else {
      kodGoruldu = true;
      metinTirnak = satirIciTirnakSonu(s, null);
    }
  }
  if (!bulunanlar.length) return ["eğitim", 0];
  const ilk = bulunanlar[0][0];
  for (let j = 1; j < bulunanlar.length; j++) {
    const [k, sat, , sut] = bulunanlar[j];
    if (k !== ilk) {
      throw new PHata("SozcukHatasi", `Başlıkta birbiriyle çelişen iki kip bildirimi var: '${ilk}' ve '${k}'.`,
        { satir: sat, sutun: sut, dosya, kaynak: kaynakKod, ipucu: "Dosya başında tek bir kip bildirimi kullanmalısın." });
    }
  }
  return [bulunanlar[0][0], bulunanlar[0][1]];
}

function calistir(kod, secenekler) {
  const destekDisi = (neden) => ({
    basarili: false, cikti: "", cizim_svg: "", destek: false, neden,
    hata: `${DESTEK_DISI_ON} (${neden}). ${DESTEK_DISI_SON}`,
  });
  esitDerinlik = 0; metneDerinlik = 0;
  try {
    if (typeof kod !== "string") ret("Kod metin değil");
    const cizim = new AriCizim();
    const sc = new SozcukCozumleyici(kod, DOSYA);
    let y = null, basarili = true, hata = "";
    try {
      const [kip] = kipBelirle(sc.kaynak, DOSYA);
      if (kip === "sistem") ret("kip bildirimi");
      const belirtecler = sc.belirtecleriAl();
      const ast = new SozdizimCozumleyici(belirtecler, DOSYA, sc.kaynak).ayristir();
      y = new Yorumlayici(sc.kaynak, cizim);
      y.adimSiniri = adimSiniriSec(secenekler);
      y.yorumla(ast);
    } catch (e) {
      if (e instanceof PHata) { basarili = false; hata = bicimlendir(e); }
      else if (e instanceof DonusIadesi) ret("İşlev dışında 'döndür'");
      else if (e instanceof ZamanAsimi) {
        const d = e.d || {};
        return {
          basarili: false, cikti: "", cizim_svg: "", destek: true, zaman_asimi: true,
          hata: `🐝 [Petek Zaman Aşımı] ${DOSYA}${d.satir ? ` - Satır ${d.satir}` : ""}\n` +
            "  Program çevrimdışı motorun çalışma sınırını aştı ve durduruldu.\n" +
            "  🍯 Petek İpucu: Sonsuz bir döngü olabilir mi? 'iken' döngüsünün koşulunun bir noktada yanlış olduğundan emin ol.",
        };
      } else throw e;
    }
    let cikti = y ? y.ciktiMetni() : "";
    const kp_ = kp(cikti);
    if (kp_.length > CIKTI_SINIRI) cikti = kp_.slice(0, CIKTI_SINIRI).join("") + "\n... (çıktı çok uzun olduğu için kesildi)";
    const svg = cizim.cizgiler.length ? cizim.svgUret() : "";
    return { basarili, cikti: pyRstrip(cikti), hata, cizim_svg: svg, destek: true, rastgele: !!(y && y.rastgeleKullanildi) };
  } catch (e) {
    if (e instanceof Desteklenmiyor) return destekDisi(e.neden);
    if (e instanceof RangeError) return destekDisi("yığın sınırı aşıldı");
    return destekDisi("iç motor hatası: " + (e && e.message ? e.message : String(e)));
  }
}

// Petek defteri (.defter): kod gözlerini aynı ortamda sırayla çalıştırır (Python: defter.gozleri_calistir ile birebir).
// Her göz kendi kaynağıyla ayrıştırılır ("göz N" adıyla); hata o gözü durdurur, sonraki gözler çalışmaya devam eder.
// Bir göz çevrimdışı motorda desteklenmiyorsa ya da adım sınırını aşarsa o göz ve sonrakiler çalıştırılmaz (destek: false).
// Dönüş (göz başına): { cikti: çıktı + uyarılar, hata: hata metni ("" yoksa), destek, zaman_asimi?, neden? }
function sondakiSatirSonlari(s) { return s.replace(/\n+$/, ""); }
const KLAVYE_ISLEVLERI = new Set(["oku", "girdi", "sayı_oku", "sayi_oku"]);
function defterIslevleriniKur(y) {
  for (const [ad, kod] of VERI.yerlesikler) {
    if (kod.t !== "kapali") continue;
    let f;
    if (ad === "temizle") {  // ekranı değil, gözün o ana kadarki çıktısını siler (Python: defter._defterde_temizle)
      f = new YerlesikIslev("temizle", (yy) => { yy.stdout = []; yy.stdoutUzunluk = 0; yy.stderr = []; return null; }, null, { p: [], v: false });
    } else if (KLAVYE_ISLEVLERI.has(ad)) {
      f = new YerlesikIslev("kapali", () => {
        throw czh(`Defterde klavyeden okunamaz: '${ad}' kullanılamıyor.`,
          { ipucu: "Değeri doğrudan yaz (ör. ad = \"Ayşe\") ya da programı 'petek dosya.bal' ile çalıştır." });
      }, null, { p: [], v: true });
    } else {
      f = new YerlesikIslev("kapali", () => {
        throw czh(`'${ad}' işlevi tarayıcıda çalışan defterde kullanılamaz.`,
          { ipucu: "Dosya kullanan defteri bilgisayarında çalıştır: petek defter dosya.defter" });
      }, null, { p: [], v: true });
    }
    y.anaOrtam.tanimla(ad, f);
  }
  y.anaOrtam.yerlesikleriBelirle();
}
function gozleriCalistir(kaynaklar, secenekler) {
  const sonuclar = [];
  let y = null, durdu = null;
  esitDerinlik = 0; metneDerinlik = 0;
  for (let i = 0; i < kaynaklar.length; i++) {
    if (durdu) { sonuclar.push({ cikti: "", hata: "", destek: false, neden: durdu }); continue; }
    const dosya = `göz ${i + 1}`;
    try {
      const kod = kaynaklar[i];
      if (typeof kod !== "string") ret("Kod metin değil");
      const sc = new SozcukCozumleyici(kod, dosya);
      if (!y) { y = new Yorumlayici(sc.kaynak, new AriCizim()); y.adimSiniri = adimSiniriSec(secenekler); defterIslevleriniKur(y); }
      y.kokenAyarla({ dosya, kaynak: sc.kaynak.normalize("NFC") });
      y.ortam = y.anaOrtam; y.derinlik = 0; y.adim = 0;
      y.stdout = []; y.stdoutUzunluk = 0; y.stderr = [];
      let hata = "", zamanAsimi = false;
      try {
        const [kip] = kipBelirle(sc.kaynak, dosya);
        if (kip === "sistem") ret("kip bildirimi");
        const ast = new SozdizimCozumleyici(sc.belirtecleriAl(), dosya, sc.kaynak).ayristir();
        y.yorumla(ast);
      } catch (e) {
        if (e instanceof PHata) hata = bicimlendir(e);
        else if (e instanceof DonusIadesi) ret("İşlev dışında 'döndür'");
        else if (e instanceof ZamanAsimi) {
          const d = e.d || {};
          zamanAsimi = true;
          hata = `🐝 [Petek Zaman Aşımı] ${dosya}${d.satir ? ` - Satır ${d.satir}` : ""}\n` +
            "  Program çevrimdışı motorun çalışma sınırını aştı ve durduruldu.\n" +
            "  🍯 Petek İpucu: Sonsuz bir döngü olabilir mi? 'iken' döngüsünün koşulunun bir noktada yanlış olduğundan emin ol.";
        } else throw e;
      }
      const parcalar = [sondakiSatirSonlari(y.stdout.join("")), sondakiSatirSonlari(ansiSil(y.stderr.join("")))];
      let cikti = parcalar.filter((p) => p !== "").join("\n");
      const kp_ = kp(cikti);
      if (kp_.length > CIKTI_SINIRI) cikti = kp_.slice(0, CIKTI_SINIRI).join("") + "\n... (çıktı çok uzun olduğu için kesildi)";
      sonuclar.push({ cikti, hata: sondakiSatirSonlari(hata), destek: true, zaman_asimi: zamanAsimi });
      if (zamanAsimi) durdu = "önceki göz çevrimdışı motorun çalışma sınırını aştı";
    } catch (e) {
      const neden = e instanceof Desteklenmiyor ? e.neden
        : (e instanceof RangeError ? "yığın sınırı aşıldı" : "iç motor hatası: " + (e && e.message ? e.message : String(e)));
      sonuclar.push({ cikti: "", hata: `⚠️ Çevrimdışı motor bu gözü çalıştıramıyor (${neden}). Tam Petek için defteri bilgisayarında çalıştır: petek defter dosya.defter`, destek: false, neden });
      durdu = "önceki göz çevrimdışı motorda çalıştırılamadı";
    }
  }
  return sonuclar;
}

function veriHazirla(veri) {
  veri.sert_kelimeler_kume = new Set(veri.sert_kelimeler);
  veri.yumusak_kelimeler_kume = new Set(veri.yumusak_kelimeler);
  return veri;
}
if (VERI) veriHazirla(VERI);

// AST'yi Python tarafıyla karşılaştırmak için JSON'a çevirir (testler)
function astJson(d) {
  if (d === null || d === undefined) return null;
  if (typeof d === "bigint") return { tam: d.toString() };
  if (d instanceof Ondalik) return { ondalik: ondalikStr(d) };
  if (Array.isArray(d)) return d.map(astJson);
  if (typeof d !== "object") return d;
  const o = {};
  for (const k of Object.keys(d)) {
    if (k === "tur") o._dugum = d.tur;
    else if (k === "tur_") o.tur = astJson(d.tur_);
    else o[k] = astJson(d[k]);
  }
  return o;
}
function ayristirJson(kod) {
  try {
    const sc = new SozcukCozumleyici(kod, DOSYA);
    const ast = new SozdizimCozumleyici(sc.belirtecleriAl(), DOSYA, sc.kaynak).ayristir();
    return { ast: astJson(ast) };
  } catch (e) {
    if (e instanceof PHata) return { hata: bicimlendir(e) };
    if (e instanceof Desteklenmiyor) return { destek_disi: e.neden };
    return { ic_hata: String(e && e.stack || e) };
  }
}

// Kalıcı tarayıcı oturumu: programı bir kez ayrıştırıp yükler; sonraki çağrılar yeniden ayrıştırmadan doğrudan işlev çağırır.
function jsToPetek(v) {
  if (v === null || v === undefined) return null;
  if (typeof v === "boolean" || typeof v === "string" || typeof v === "bigint") return v;
  if (v instanceof Ondalik || v instanceof Sozluk || v instanceof Kume || v instanceof OrnekNesnesi || cagrilabilirMi(v)) return v;
  if (typeof v === "number") {
    if (!Number.isFinite(v)) ret("Sonlu olmayan sayı");
    return Number.isInteger(v) ? BigInt(v) : pyJsonLoads(String(v));
  }
  if (Array.isArray(v)) return v.map(jsToPetek);
  if (typeof v === "object") {
    const s = new Sozluk(false);
    for (const k of Object.keys(v)) s.koy(k, jsToPetek(v[k]));
    return s;
  }
  ret("Desteklenmeyen JS değeri");
}
function petekToJs(v, derinlik = 0) {
  if (derinlik > 100) ret("Çok derin yapı");
  if (v === null || v === undefined || typeof v === "boolean" || typeof v === "string") return v ?? null;
  if (typeof v === "bigint") return (v >= -9007199254740991n && v <= 9007199254740991n) ? Number(v) : v.toString();
  if (v instanceof Ondalik) return parseFloat(ondalikStr(v));
  if (Array.isArray(v)) return v.map((x) => petekToJs(x, derinlik + 1));
  if (v instanceof Sozluk) {
    const o = {};
    for (const [k, val] of v.m.values()) o[String(k)] = petekToJs(val, derinlik + 1);
    return o;
  }
  if (v instanceof Kume) return Array.from(v.m.values(), (g) => petekToJs(g[0], derinlik + 1));
  return String(v);
}
function oturum(kod, secenekler) {
  const destekDisi = (neden) => ({
    basarili: false, cikti: "", hata: `${DESTEK_DISI_ON} (${neden}). ${DESTEK_DISI_SON}`, destek: false, neden,
  });
  const adimSiniri = adimSiniriSec(secenekler);
  esitDerinlik = 0; metneDerinlik = 0;
  let kaynak = "", ast = null, y = null, cizim = null;
  const kurVeYukle = () => {
    cizim = new AriCizim();
    y = new Yorumlayici(kaynak, cizim);
    y.adimSiniri = adimSiniri;
    y.yorumla(ast);
  };
  try {
    if (typeof kod !== "string") ret("Kod metin değil");
    const sc = new SozcukCozumleyici(kod, DOSYA);
    kaynak = sc.kaynak;
    const [kip] = kipBelirle(kaynak, DOSYA);
    if (kip === "sistem") ret("kip bildirimi");
    ast = new SozdizimCozumleyici(sc.belirtecleriAl(), DOSYA, kaynak).ayristir();
    try {
      kurVeYukle();
    } catch (e) {
      if (e instanceof PHata) return { basarili: false, cikti: pyRstrip(y ? y.ciktiMetni() : ""), hata: bicimlendir(e), destek: true };
      if (e instanceof DonusIadesi) ret("İşlev dışında 'döndür'");
      if (e instanceof ZamanAsimi) {
        const d = e.d || {};
        return {
          basarili: false, cikti: "", destek: true, zaman_asimi: true,
          hata: `🐝 [Petek Zaman Aşımı] ${DOSYA}${d.satir ? ` - Satır ${d.satir}` : ""}\n` +
            "  Program çevrimdışı motorun çalışma sınırını aştı ve durduruldu.\n" +
            "  🍯 Petek İpucu: Sonsuz bir döngü olabilir mi? 'iken' döngüsünün koşulunun bir noktada yanlış olduğundan emin ol.",
        };
      }
      throw e;
    }
  } catch (e) {
    if (e instanceof Desteklenmiyor) return destekDisi(e.neden);
    if (e instanceof RangeError) return destekDisi("yığın sınırı aşıldı");
    return destekDisi("iç motor hatası: " + (e && e.message ? e.message : String(e)));
  }
  const cagir = (ad, arglar = []) => {
    esitDerinlik = 0; metneDerinlik = 0;
    y.ortam = y.anaOrtam; y.derinlik = 0; y.adim = 0;
    y.stdout = []; y.stdoutUzunluk = 0; y.stderr = [];
    try {
      const b = y.anaOrtam.bul(ad);
      if (!b.var) return { basarili: false, cikti: "", hata: `'${ad}' adında bir işlev tanımlanmamış.`, destek: true };
      const f = b.deger;
      if (!cagrilabilirMi(f)) return { basarili: false, cikti: "", hata: `'${ad}' çağrılabilir bir işlev değil.`, destek: true };
      const pa = (arglar || []).map(jsToPetek);
      let sonuc;
      if (f instanceof KullaniciIslevi) sonuc = y.kullaniciCagir(f, pa, new Map(), 0, 0);
      else if (f instanceof BagliMetot) sonuc = y.bagliMetotCagir(f, pa, new Map(), 0, 0);
      else if (f instanceof YerlesikIslev) {
        if (!f.uygula) ret(`'${ad}' yerleşik işlevi çevrimdışı motorda desteklenmiyor`);
        sonuc = f.uygula(y, pa, ad);
      } else ret("Kalıp doğrudan oturum.cagir ile çağrılamaz");
      const cikti = pyRstrip(y.ciktiMetni());
      return { basarili: true, deger: sonuc, js: () => petekToJs(sonuc), json: () => pyJsonDumps(sonuc, null), cikti, hata: "", destek: true };
    } catch (e) {
      if (e instanceof PHata) return { basarili: false, cikti: pyRstrip(y.ciktiMetni()), hata: bicimlendir(e), destek: true };
      if (e instanceof ZamanAsimi) {
        const d = e.d || {};
        return {
          basarili: false, cikti: "", destek: true, zaman_asimi: true,
          hata: `🐝 [Petek Zaman Aşımı] ${DOSYA}${d.satir ? ` - Satır ${d.satir}` : ""}\n` +
            "  Program çevrimdışı motorun çalışma sınırını aştı ve durduruldu.\n" +
            "  🍯 Petek İpucu: Sonsuz bir döngü olabilir mi? 'iken' döngüsünün koşulunun bir noktada yanlış olduğundan emin ol.",
        };
      }
      if (e instanceof Desteklenmiyor) return destekDisi(e.neden);
      if (e instanceof RangeError) return destekDisi("yığın sınırı aşıldı");
      return destekDisi("iç motor hatası: " + (e && e.message ? e.message : String(e)));
    }
  };
  const sifirla = () => {
    esitDerinlik = 0; metneDerinlik = 0;
    try { kurVeYukle(); return { basarili: true, hata: "", destek: true }; }
    catch (e) { return e instanceof PHata ? { basarili: false, hata: bicimlendir(e), destek: true } : destekDisi(String(e)); }
  };
  return { basarili: true, cikti: pyRstrip(y.ciktiMetni()), hata: "", destek: true, cagir, sifirla };
}

const api = { calistir, gozleriCalistir, ayristirJson, oturum, surum: 1 };
kok.PetekMotoru = api;
if (typeof module !== "undefined" && module.exports) module.exports = api;
})(typeof window !== "undefined" ? window : globalThis);
