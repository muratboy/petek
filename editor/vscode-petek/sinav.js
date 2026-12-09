/**
 * Petek VS Code Eklentisi - Test Gezgini (Testing API) bütünleşmesi
 *
 * Çalışma alanındaki sınav dosyalarını (sinav_*.bal, test_*.bal, ... ya da yanında .beklenen olan, ya da
 * üst düzeyde test_/sına_/sina_ işlevi ya da işlev 'örnekler:' bloğu tanımlayan .bal dosyaları) ve içlerindeki
 * sınav işlevlerini ve örnekleri ("kare örneği 1") Test Gezgini'ne ekler; çalıştırma
 * `petek test --json dosya.bal[::işlev]` ile yapılır. Sıfır bağımlılık.
 */
'use strict';

const child_process = require('child_process');
const fs = require('fs');
const path = require('path');

// Node.js süreç hatalarının (spawn/execFile) Türkçe karşılığı; bilinmeyenlerde Node iletisi aynen verilir
const SUREC_HATA_KODLARI = {
    ENOENT: 'komut bulunamadı',
    EACCES: 'komutu çalıştırma izni yok',
    EPERM: 'işleme izin verilmedi',
    ENOTDIR: 'yolun bir parçası klasör değil',
    EISDIR: 'bu bir klasör, program değil',
    ETIMEDOUT: 'zaman aşımı',
    EMFILE: 'çok fazla açık dosya var',
    ENOMEM: 'bellek yetersiz',
};
function surecHatasiMetni(hata) {
    if (!hata) return 'bilinmeyen hata';
    if (hata.killed && hata.signal) return `süreç durduruldu (${hata.signal}; zaman aşımı olabilir)`;
    if (hata.code && SUREC_HATA_KODLARI[hata.code]) return SUREC_HATA_KODLARI[hata.code];
    return hata.message || String(hata);
}

// ana.py TEST_KALIPLARI ile aynı
const SINAV_DOSYA_KALIPLARI = [
    'test_*.bal', 'testler_*.bal', 'sinav_*.bal', 'sınav_*.bal', '*_test.bal', '*_sinav.bal', '*_sınav.bal'
];
// ana.py: sınav işlevi önekleri
const SINAV_ONEKLERI = ['test_', 'sına_', 'sina_'];
const ATLANACAK_DIZINLER = '**/{node_modules,.git,__pycache__,.venv,venv,build,dist}/**';

const KALIP_IFADELERI = SINAV_DOSYA_KALIPLARI.map((k) =>
    new RegExp('^' + k.replace(/[.+^${}()|[\]\\]/g, '\\$&').replace(/\*/g, '.*') + '$', 'u'));

const ISLEV_TANIMI = /^(?:işlev|fonksiyon)[ \t]+([\p{L}_][\p{L}\p{N}_]*)[ \t]*\(/u;
// ana.py _ORNEK_BLOGU_RE ile aynı: girintisiz 'örnekler:' satırı (iki nokta ve satır sonu yorumu isteğe bağlı)
const ORNEK_BLOGU = /^(?:örnekler|ornekler)[ \t]*:?[ \t]*(?:#.*)?$/u;

function sinavDosyasiMi(dosyaAdi) {
    const ad = path.basename(dosyaAdi).normalize('NFC');
    return KALIP_IFADELERI.some((r) => r.test(ad));
}

/**
 * Metindeki üst düzey sınav işlevlerini bulur: [{ad, satir, sutun, bitis}] (0 tabanlı satır/sütun).
 * Yalnız girintisiz `işlev test_...(` tanımları sayılır (yorumlayıcı küresel ortamdaki işlevlere bakar).
 */
function sinavIslevleriniBul(metin) {
    const sonuc = [];
    const gorulen = new Set();
    const satirlar = String(metin || '').split(/\r?\n/);
    for (let i = 0; i < satirlar.length; i++) {
        const m = ISLEV_TANIMI.exec(satirlar[i].normalize('NFC'));
        if (!m) continue;
        const ad = m[1];
        if (!SINAV_ONEKLERI.some((o) => ad.startsWith(o)) || gorulen.has(ad)) continue;
        gorulen.add(ad);
        const sutun = m[0].indexOf(ad);
        sonuc.push({ ad, satir: i, sutun, bitis: sutun + ad.length });
    }
    return sonuc;
}

/**
 * Satırdaki parantez derinliği farkı: metin değişmezleri ("..." / '...', kaçışlarla) ve '#' yorumu sayılmaz.
 */
function parantezFarki(satir) {
    let fark = 0;
    let tirnak = null;
    for (let i = 0; i < satir.length; i++) {
        const c = satir[i];
        if (tirnak) {
            if (c === '\\') i++;
            else if (c === tirnak) tirnak = null;
        } else if (c === '"' || c === "'") tirnak = c;
        else if (c === '#') break;
        else if (c === '(' || c === '[' || c === '{') fark++;
        else if (c === ')' || c === ']' || c === '}') fark--;
    }
    return fark;
}

/**
 * Satırı en dış düzeydeki ';' işaretlerinden ifadelere böler (metin, parantez ve '#' yorumu içindekiler sayılmaz):
 * [[başlangıç sütunu, bitiş sütunu]] — boş parçalar atlanır.
 */
function ifadeParcalari(satir) {
    const parcalar = [];
    let derinlik = 0;
    let tirnak = null;
    let bas = 0;
    let son = satir.length;
    const ekle = (a, b) => {
        const parca = satir.slice(a, b);
        if (parca.trim()) parcalar.push([a + (parca.length - parca.trimStart().length), a + parca.trimEnd().length]);
    };
    for (let i = 0; i < satir.length; i++) {
        const c = satir[i];
        if (tirnak) {
            if (c === '\\') i++;
            else if (c === tirnak) tirnak = null;
        } else if (c === '"' || c === "'") tirnak = c;
        else if (c === '#') { son = i; break; }
        else if (c === '(' || c === '[' || c === '{') derinlik++;
        else if (c === ')' || c === ']' || c === '}') derinlik = Math.max(0, derinlik - 1);
        else if (c === ';' && derinlik === 0) { ekle(bas, i); bas = i + 1; }
    }
    ekle(bas, son);
    return parcalar;
}

/**
 * İşlevlerin 'örnekler:' bloklarındaki örnekleri bulur: [{ad: "kare örneği 1", satir, sutun, bitis}] (0 tabanlı).
 * Ad, `petek test`in verdiği addır: bloğun ait olduğu (kendisinden önceki son girintisiz) işlev ve bloktaki sırası.
 * Birden çok satıra yayılan örnek (açık parantezle devam eden) tek örnek sayılır.
 */
function ornekleriBul(metin) {
    const sonuc = [];
    const satirlar = String(metin || '').split(/\r?\n/);
    let sonIslev = null;
    for (let i = 0; i < satirlar.length; i++) {
        const satir = satirlar[i].normalize('NFC');
        const m = ISLEV_TANIMI.exec(satir);
        if (m) { sonIslev = m[1]; continue; }
        if (!sonIslev || !ORNEK_BLOGU.test(satir)) continue;
        let sira = 0;
        let derinlik = 0;
        for (let j = i + 1; j < satirlar.length; j++) {
            const s = satirlar[j].normalize('NFC');
            const govde = s.trim();
            if (derinlik === 0) {
                if (!govde || govde.startsWith('#')) continue;   // boş satır ya da yorum
                if (!/^[ \t]/.test(s)) break;                     // girintisiz satır: blok bitti
                // Aynı satırda ';' ile ayrılmış her ifade ayrı bir örnektir
                for (const [bas, son] of ifadeParcalari(s)) {
                    sira++;
                    sonuc.push({ ad: `${sonIslev} örneği ${sira}`, satir: j, sutun: bas, bitis: son });
                }
            }
            derinlik = Math.max(0, derinlik + parantezFarki(s));
        }
        sonIslev = null;   // blok yalnız kendinden önceki işleve aittir
    }
    return sonuc;
}

function yolAnahtari(p) {
    return path.normalize(String(p || '')).normalize('NFC');
}

function ciktiSatirlari(metin) {
    return String(metin || '').replace(/\r?\n/g, '\r\n');
}

/**
 * `petek test --json` kaydını Test Gezgini çalıştırmasına uygular.
 * istenenler: [{ dosya, dosyaOgesi, islevOgeleri: Map(ad -> öğe) | null (bütün dosya) }]
 * run: TestRun benzeri ({ passed, failed, errored, skipped, appendOutput }).
 * Sonuç bulunamayan öğeler errored olarak işaretlenir.
 */
function sonuclariUygula(kayit, istenenler, run, api) {
    const dosyaKayitlari = new Map();
    for (const d of (kayit && Array.isArray(kayit.dosyalar)) ? kayit.dosyalar : []) {
        dosyaKayitlari.set(yolAnahtari(d.dosya), d);
    }

    const mesajUret = (hata, varsayilanUri) => {
        const metin = hata ? (hata.metin || hata.ileti || 'Sınav kaldı.') : 'Sınav kaldı.';
        const mesaj = new api.TestMessage(metin);
        if (hata && hata.satir) {
            const uri = hata.dosya ? api.Uri.file(hata.dosya) : varsayilanUri;
            const satir = Math.max(0, hata.satir - 1);
            const sutun = Math.max(0, (hata.sutun || 1) - 1);
            mesaj.location = new api.Location(uri, new api.Range(satir, sutun, satir, sutun));
        }
        return mesaj;
    };

    const beklenenMesaji = (beklenen, uri) => {
        const ileti = 'Çıktı .beklenen dosyasıyla uyuşmuyor.';
        let mesaj;
        if (api.TestMessage && typeof api.TestMessage.diff === 'function') {
            mesaj = api.TestMessage.diff(ileti, beklenen.beklenen, beklenen.alinan);
        } else {
            mesaj = new api.TestMessage(ileti);
            mesaj.expectedOutput = beklenen.beklenen;
            mesaj.actualOutput = beklenen.alinan;
        }
        mesaj.location = new api.Location(uri, new api.Range(0, 0, 0, 0));
        return mesaj;
    };

    for (const istek of istenenler) {
        const d = dosyaKayitlari.get(yolAnahtari(istek.dosya));
        const uri = istek.dosyaOgesi.uri;
        const islevler = istek.islevOgeleri || istek.tumIslevler || new Map();
        if (!d) {
            const m = new api.TestMessage((kayit && kayit.hata) || 'Bu dosya için sınav sonucu alınamadı.');
            run.errored(istek.dosyaOgesi, m);
            continue;
        }
        if (d.cikti) {
            run.appendOutput(ciktiSatirlari(d.cikti), undefined, istek.dosyaOgesi);
        }

        // Dosya düzeyinde kalış (üst düzey hata ya da .beklenen farkı): işlevler hiç çalışmadı
        if (d.durum !== 'gecti' && (d.hata || d.beklenen) && (!d.sinavlar || d.sinavlar.length === 0)) {
            const mesaj = d.beklenen ? beklenenMesaji(d.beklenen, uri) : mesajUret(d.hata, uri);
            if (d.hata && d.hata.metin) run.appendOutput(ciktiSatirlari(d.hata.metin + '\n'), undefined, istek.dosyaOgesi);
            run.failed(istek.dosyaOgesi, mesaj, d.sure_ms);
            for (const oge of islevler.values()) run.skipped(oge);
            continue;
        }

        const gorulen = new Set();
        for (const s of d.sinavlar || []) {
            const oge = islevler.get(s.ad);
            if (!oge) continue;
            gorulen.add(s.ad);
            if (s.cikti) run.appendOutput(ciktiSatirlari(s.cikti), undefined, oge);
            if (s.durum === 'gecti') {
                run.passed(oge, s.sure_ms);
            } else {
                if (s.hata && s.hata.metin) run.appendOutput(ciktiSatirlari(s.hata.metin + '\n'), undefined, oge);
                run.failed(oge, mesajUret(s.hata, uri), s.sure_ms);
            }
        }
        for (const [ad, oge] of islevler.entries()) {
            if (!gorulen.has(ad)) {
                run.errored(oge, new api.TestMessage(/ örneği \d+$/u.test(ad)
                    ? `'${ad}' çalıştırılamadı (yorumlayıcı bu örneği bulmadı; dosyayı kaydedip yeniden dene).`
                    : `'${ad}' sınav işlevi çalıştırılamadı (yorumlayıcı onu sınav olarak görmedi).`));
            }
        }
        if (!istek.islevOgeleri) {
            // Bütün dosya istendi: işlevsiz dosya kendisi tek sınavdır
            if (!d.sinavlar || d.sinavlar.length === 0) {
                if (d.durum === 'gecti') run.passed(istek.dosyaOgesi, d.sure_ms);
                else run.failed(istek.dosyaOgesi, mesajUret(d.hata, uri), d.sure_ms);
            }
        }
    }
}

/**
 * `petek test --json` çıktısının son JSON satırını ayrıştırır (önceki satırlar uyarı olabilir).
 */
function jsonKaydiAyristir(stdout) {
    const satirlar = String(stdout || '').split(/\r?\n/).filter((s) => s.trim().startsWith('{'));
    for (let i = satirlar.length - 1; i >= 0; i--) {
        try {
            const kayit = JSON.parse(satirlar[i]);
            if (kayit && Array.isArray(kayit.dosyalar)) return kayit;
        } catch (e) { /* sonraki adaya bak */ }
    }
    return null;
}

class PetekSinavDenetleyicisi {
    /**
     * @param api vscode modülü
     * @param cliKomutuCoz () => ['petek'] gibi CLI taban komutu
     * @param gunlukYaz (satır) => void
     */
    constructor(api, cliKomutuCoz, gunlukYaz) {
        this.api = api;
        this.cliKomutuCoz = cliKomutuCoz;
        this.gunlukYaz = gunlukYaz || (() => {});
        this.abonelikler = [];
        this.denetleyici = api.tests.createTestController('petekSinavlari', 'Petek Sınavları');
        this.abonelikler.push(this.denetleyici);

        this.denetleyici.resolveHandler = async (oge) => {
            if (!oge) await this.calismaAlaniniTara();
        };
        this.denetleyici.refreshHandler = async () => { await this.calismaAlaniniTara(); };

        const calistir = api.TestRunProfileKind ? api.TestRunProfileKind.Run : 1;
        this.abonelikler.push(
            this.denetleyici.createRunProfile('Çalıştır', calistir, (istek, belirtec) => this.calistir(istek, belirtec, false), true),
            this.denetleyici.createRunProfile('Hızlı çalıştır (--hızlı)', calistir, (istek, belirtec) => this.calistir(istek, belirtec, true), false)
        );

        if (api.workspace && typeof api.workspace.createFileSystemWatcher === 'function') {
            const izleyici = api.workspace.createFileSystemWatcher('**/*.{bal,beklenen}');
            this.abonelikler.push(
                izleyici,
                izleyici.onDidCreate((uri) => this.yoldanGuncelle(uri)),
                izleyici.onDidChange((uri) => this.yoldanGuncelle(uri)),
                izleyici.onDidDelete((uri) => this.yoldanGuncelle(uri))
            );
        }
        if (api.workspace && typeof api.workspace.onDidChangeTextDocument === 'function') {
            this.abonelikler.push(
                api.workspace.onDidOpenTextDocument((b) => this.belgedenGuncelle(b)),
                api.workspace.onDidChangeTextDocument((e) => this.belgedenGuncelle(e.document))
            );
        }
    }

    dispose() {
        for (const a of this.abonelikler) {
            try { if (a && typeof a.dispose === 'function') a.dispose(); } catch (e) {}
        }
        this.abonelikler = [];
    }

    async calismaAlaniniTara() {
        if (!this.api.workspace || typeof this.api.workspace.findFiles !== 'function') return;
        const uriler = await this.api.workspace.findFiles('**/*.bal', ATLANACAK_DIZINLER, 5000);
        for (const uri of uriler) {
            await this.yoldanGuncelle(uri);
        }
    }

    acikBelge(uri) {
        const belgeler = (this.api.workspace && this.api.workspace.textDocuments) || [];
        return belgeler.find((b) => b.uri && b.uri.toString() === uri.toString());
    }

    async yoldanGuncelle(uri) {
        let balUri = uri;
        if (uri.fsPath.endsWith('.beklenen')) {
            balUri = this.api.Uri.file(uri.fsPath.slice(0, -'.beklenen'.length) + '.bal');
        }
        if (!balUri.fsPath.endsWith('.bal')) return;
        const acik = this.acikBelge(balUri);
        if (acik) return this.ogeGuncelle(balUri, acik.getText());
        let metin = null;
        try {
            metin = await fs.promises.readFile(balUri.fsPath, 'utf8');
        } catch (e) {
            metin = null; // silinmiş
        }
        this.ogeGuncelle(balUri, metin);
    }

    belgedenGuncelle(belge) {
        if (!belge || belge.languageId !== 'petek' || !belge.uri || belge.uri.scheme !== 'file') return;
        this.ogeGuncelle(belge.uri, belge.getText());
    }

    /**
     * Bir .bal dosyasının Test Gezgini öğesini kurar ya da siler (metin null: dosya yok).
     */
    ogeGuncelle(uri, metin) {
        const kimlik = uri.toString();
        const islevler = metin === null ? [] : sinavIslevleriniBul(metin).concat(ornekleriBul(metin));
        const beklenenVar = fs.existsSync(uri.fsPath.replace(/\.bal$/, '.beklenen'));
        const sinavMi = metin !== null && (sinavDosyasiMi(uri.fsPath) || beklenenVar || islevler.length > 0);
        if (!sinavMi) {
            this.denetleyici.items.delete(kimlik);
            return;
        }
        let oge = this.denetleyici.items.get(kimlik);
        if (!oge) {
            const etiket = (this.api.workspace && typeof this.api.workspace.asRelativePath === 'function')
                ? this.api.workspace.asRelativePath(uri, false)
                : path.basename(uri.fsPath);
            oge = this.denetleyici.createTestItem(kimlik, etiket, uri);
            this.denetleyici.items.add(oge);
        }
        const cocuklar = islevler.map((f) => {
            const c = this.denetleyici.createTestItem(`${kimlik}::${f.ad}`, f.ad, uri);
            c.range = new this.api.Range(f.satir, f.sutun, f.satir, f.bitis);
            return c;
        });
        oge.children.replace(cocuklar);
    }

    /**
     * Çalıştırma isteğini dosyalara göre gruplayıp tek `petek test --json` çağrısıyla yürütür.
     */
    async calistir(istek, iptal, hizli) {
        const run = this.denetleyici.createTestRun(istek);
        const dislanan = new Set((istek.exclude || []).map((o) => o.id));
        const kokler = istek.include && istek.include.length > 0 ? istek.include : [];
        if (kokler.length === 0) this.denetleyici.items.forEach((o) => kokler.push(o));

        const dosyaya = new Map(); // dosya yolu -> istenen
        for (const oge of kokler) {
            if (dislanan.has(oge.id)) continue;
            const dosyaOgesi = oge.parent || oge;
            const dosya = dosyaOgesi.uri.fsPath;
            let kayit = dosyaya.get(dosya);
            if (!kayit) {
                const tumIslevler = new Map();
                dosyaOgesi.children.forEach((c) => { if (!dislanan.has(c.id)) tumIslevler.set(c.label, c); });
                kayit = { dosya, dosyaOgesi, islevOgeleri: new Map(), tumIslevler, butun: false };
                dosyaya.set(dosya, kayit);
            }
            if (oge.parent) kayit.islevOgeleri.set(oge.label, oge);
            else kayit.butun = true;
        }

        const istenenler = [];
        const hedefler = [];
        for (const k of dosyaya.values()) {
            const dislananVar = k.tumIslevler.size !== k.dosyaOgesi.children.size;
            if (k.butun && !dislananVar) {
                istenenler.push({ dosya: k.dosya, dosyaOgesi: k.dosyaOgesi, islevOgeleri: null, tumIslevler: k.tumIslevler });
                hedefler.push(k.dosya);
                if (k.dosyaOgesi.children.size === 0) run.started(k.dosyaOgesi);
                else k.tumIslevler.forEach((c) => run.started(c));
            } else {
                const secilen = k.butun ? k.tumIslevler : k.islevOgeleri;
                if (secilen.size === 0) continue;
                istenenler.push({ dosya: k.dosya, dosyaOgesi: k.dosyaOgesi, islevOgeleri: secilen });
                for (const ad of secilen.keys()) hedefler.push(`${k.dosya}::${ad}`);
                secilen.forEach((c) => run.started(c));
            }
        }
        if (hedefler.length === 0) {
            run.end();
            return;
        }

        // Kaydedilmemiş sınav dosyalarını önce kaydet (CLI diskteki dosyayı çalıştırır)
        for (const k of istenenler) {
            const acik = this.acikBelge(k.dosyaOgesi.uri);
            if (acik && acik.isDirty && typeof acik.save === 'function') await acik.save();
        }

        const taban = this.cliKomutuCoz();
        const argumanlar = [...taban.slice(1), 'test', '--json', ...(hizli ? ['--hızlı'] : []), ...hedefler];
        const klasor = this.api.workspace && typeof this.api.workspace.getWorkspaceFolder === 'function'
            ? this.api.workspace.getWorkspaceFolder(istenenler[0].dosyaOgesi.uri) : null;
        const cwd = klasor ? klasor.uri.fsPath : path.dirname(istenenler[0].dosya);
        this.gunlukYaz(`[Petek Sınav] ${[taban[0], ...argumanlar].join(' ')}`);

        await new Promise((coz) => {
            let stdout = '';
            let stderr = '';
            let surec;
            try {
                surec = child_process.spawn(taban[0], argumanlar, { cwd, stdio: ['ignore', 'pipe', 'pipe'] });
            } catch (hata) {
                this.hepsiniHatali(istenenler, run, `Petek çalıştırılamadı: ${surecHatasiMetni(hata)}`);
                return coz();
            }
            const iptalAbonelik = iptal && typeof iptal.onCancellationRequested === 'function'
                ? iptal.onCancellationRequested(() => { try { surec.kill(); } catch (e) {} })
                : null;
            surec.stdout.on('data', (p) => { stdout += p.toString('utf8'); });
            surec.stderr.on('data', (p) => { stderr += p.toString('utf8'); });
            surec.on('error', (hata) => {
                this.hepsiniHatali(istenenler, run, `Petek çalıştırılamadı (${taban[0]}): ${surecHatasiMetni(hata)}. Ayar: petek.sunucu.komut`);
                if (iptalAbonelik) iptalAbonelik.dispose();
                coz();
            });
            surec.on('close', () => {
                if (iptalAbonelik) iptalAbonelik.dispose();
                if (iptal && iptal.isCancellationRequested) return coz();
                const kayit = jsonKaydiAyristir(stdout);
                if (!kayit) {
                    this.hepsiniHatali(istenenler, run,
                        'Sınav sonucu okunamadı (petek test --json desteklenmiyor olabilir).\n' + (stderr || stdout).slice(0, 2000));
                } else {
                    if (stderr.trim()) run.appendOutput(ciktiSatirlari(stderr));
                    sonuclariUygula(kayit, istenenler, run, this.api);
                }
                coz();
            });
        });
        run.end();
    }

    hepsiniHatali(istenenler, run, ileti) {
        for (const k of istenenler) {
            const ogeler = k.islevOgeleri || k.tumIslevler;
            if (ogeler && ogeler.size > 0) ogeler.forEach((o) => run.errored(o, new this.api.TestMessage(ileti)));
            else run.errored(k.dosyaOgesi, new this.api.TestMessage(ileti));
        }
    }
}

module.exports = {
    PetekSinavDenetleyicisi,
    surecHatasiMetni,
    SINAV_DOSYA_KALIPLARI,
    sinavDosyasiMi,
    sinavIslevleriniBul,
    ornekleriBul,
    sonuclariUygula,
    jsonKaydiAyristir
};
