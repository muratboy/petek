/**
 * Petek VS Code Eklentisi - Petek defteri (.defter) görünümü
 *
 * .defter düz Markdown'dur: satır başında ```petek ile açılan blok bir kod gözü, hemen ardından gelen ```çıktı
 * bloğu o gözün çıktısı, geri kalanı anlatımdır. Biçim işlevleri (defterAyristir / defterYaz) Python'daki
 * defter.ayristir / defter.yaz ile birebir aynıdır (test_defter.py ikisini karşılaştırır).
 *
 * Çalıştırma "yukarıdan sırayla"dır: bir gözü çalıştırmak, üstündeki bütün kod gözlerini aynı ortamda baştan
 * çalıştırmak demektir (gizli durum yok). Gözler tek `petek defter --json` çağrısıyla çalışır. Sıfır bağımlılık.
 */
'use strict';

const child_process = require('child_process');
const os = require('os');
const path = require('path');
const { surecHatasiMetni } = require('./sinav');

const DEFTER_TURU = 'petek-defter';
const DENETLEYICI_KIMLIGI = 'petek-defter-yorumlayici';
const STDOUT_MIME = 'application/vnd.code.notebook.stdout';
const STDERR_MIME = 'application/vnd.code.notebook.stderr';
const HATA_MIME = 'application/vnd.code.notebook.error';

// ---------------------------------------------------------------------------------------------
// Biçim: ayrıştırma ve yazma (defter.py ile birebir)
// ---------------------------------------------------------------------------------------------
const CIT_ACAN = /^( {0,3})(`{3,}|~{3,})([\s\S]*)$/;
const CIT_KAPAYAN = /^ {0,3}(`{3,}|~{3,})[ \t]*$/;

function kenarKirp(s) { return s.replace(/^[ \t]+|[ \t]+$/g, ''); }

function citAc(satir) {
    const m = CIT_ACAN.exec(satir);
    if (!m) return null;
    const cit = m[2];
    const bilgi = m[3];
    if (cit[0] === '`' && bilgi.includes('`')) return null; // ters tırnaklı çitin bilgi metninde ters tırnak olamaz
    return { girinti: m[1], cit, bilgi: kenarKirp(bilgi) };
}

function citKaparMi(satir, cit) {
    const m = CIT_KAPAYAN.exec(satir);
    return !!m && m[1][0] === cit[0] && m[1].length >= cit.length;
}

function bilgiSozcugu(bilgi) {
    return kenarKirp(bilgi).split(/[ \t]+/)[0].normalize('NFC');
}

function bosMu(satir) { return kenarKirp(satir) === ''; }

function blokSonu(satirlar, bas, cit) {
    let j = bas;
    while (j < satirlar.length && !citKaparMi(satirlar[j], cit)) j++;
    return j;
}

function bosKirp(satirlar) {
    let bas = 0;
    let son = satirlar.length;
    while (bas < son && bosMu(satirlar[bas])) bas++;
    while (son > bas && bosMu(satirlar[son - 1])) son--;
    return satirlar.slice(bas, son);
}

function satirSonlariniDuzelt(s) { return s.replace(/\r\n/g, '\n').replace(/\r/g, '\n'); }

function satirlaraBol(metin) {
    metin = satirSonlariniDuzelt(metin);
    if (metin.charCodeAt(0) === 0xFEFF) metin = metin.slice(1);
    if (metin.endsWith('\n')) metin = metin.slice(0, -1);
    return metin.split('\n');
}

/** .defter metnini gözlere ayırır: [{tur: 'anlatim'|'kod', kaynak, cikti}] (cikti yoksa null). */
function defterAyristir(metin) {
    const satirlar = satirlaraBol(String(metin));
    const gozler = [];
    let anlatim = [];
    const anlatimiKapat = () => {
        const kirpik = bosKirp(anlatim);
        if (kirpik.length) gozler.push({ tur: 'anlatim', kaynak: kirpik.join('\n'), cikti: null });
        anlatim = [];
    };
    const n = satirlar.length;
    let i = 0;
    while (i < n) {
        const ac = citAc(satirlar[i]);
        if (ac === null) {
            anlatim.push(satirlar[i]);
            i++;
            continue;
        }
        const j = blokSonu(satirlar, i + 1, ac.cit);
        if (ac.girinti === '' && bilgiSozcugu(ac.bilgi) === 'petek') {
            anlatimiKapat();
            const kaynak = satirlar.slice(i + 1, j).join('\n');
            i = j + 1;
            let k = i;
            while (k < n && bosMu(satirlar[k])) k++;
            let cikti = null;
            const ac2 = k < n ? citAc(satirlar[k]) : null;
            if (ac2 !== null && ac2.girinti === '' && bilgiSozcugu(ac2.bilgi) === 'çıktı') {
                const m = blokSonu(satirlar, k + 1, ac2.cit);
                cikti = satirlar.slice(k + 1, m).join('\n');
                i = m + 1;
            }
            gozler.push({ tur: 'kod', kaynak, cikti });
        } else { // başka bir çitli blok anlatımın parçasıdır; içindeki ```petek göz sayılmaz
            anlatim.push(...satirlar.slice(i, j + 1));
            i = j + 1;
        }
    }
    anlatimiKapat();
    return gozler;
}

function citSec(icerik) {
    let enUzun = 0;
    for (const satir of icerik.split('\n')) {
        const m = /^ {0,3}(`+)/.exec(satir);
        if (m) enUzun = Math.max(enUzun, m[1].length);
    }
    return '`'.repeat(Math.max(3, enUzun + 1));
}

function blok(bilgi, icerik) {
    const cit = citSec(icerik);
    return icerik !== '' ? `${cit}${bilgi}\n${icerik}\n${cit}` : `${cit}${bilgi}\n${cit}`;
}

function anlatimMetni(kaynak) {
    const satirlar = bosKirp(satirlaraBol(kaynak));
    let acik = null;
    for (let i = 0; i < satirlar.length; i++) {
        const satir = satirlar[i];
        if (acik === null) {
            const ac = citAc(satir);
            if (ac !== null) {
                acik = ac.cit;
                const sozcuk = bilgiSozcugu(ac.bilgi);
                if (ac.girinti === '' && (sozcuk === 'petek' || sozcuk === 'çıktı')) satirlar[i] = ' ' + satir;
            }
        } else if (citKaparMi(satir, acik)) {
            acik = null;
        }
    }
    if (acik !== null) satirlar.push(acik);
    return satirlar.join('\n');
}

/** Gözleri .defter metnine çevirir (gözler arasında bir boş satır; boş çıktı yazılmaz). */
function defterYaz(gozler) {
    const parcalar = [];
    for (const g of gozler) {
        if (g.tur === 'anlatim') {
            const metin = anlatimMetni(g.kaynak);
            if (metin) parcalar.push(metin);
            continue;
        }
        let b = blok('petek', satirSonlariniDuzelt(g.kaynak));
        if (g.cikti) b += '\n\n' + blok('çıktı', satirSonlariniDuzelt(g.cikti));
        parcalar.push(b);
    }
    return parcalar.length ? parcalar.join('\n\n') + '\n' : '';
}

// ---------------------------------------------------------------------------------------------
// VS Code defter serileştiricisi
// ---------------------------------------------------------------------------------------------
function sondakiSatirSonlari(s) { return s.replace(/\n+$/, ''); }

/** Bir hücrenin çıktılarını deftere yazılacak tek metne çevirir (yoksa null). */
function hucreCiktisiMetni(ciktilar) {
    const parcalar = [];
    for (const cikti of ciktilar || []) {
        const ogeler = (cikti && cikti.items) || [];
        const oge = ogeler.find((o) => o.mime === STDOUT_MIME || o.mime === STDERR_MIME || o.mime === 'text/plain')
            || ogeler.find((o) => o.mime === HATA_MIME);
        if (!oge) continue;
        let metin = new TextDecoder('utf-8').decode(oge.data);
        if (oge.mime === HATA_MIME) {
            try {
                const h = JSON.parse(metin);
                metin = h.message || h.name || '';
            } catch (e) { /* olduğu gibi */ }
        }
        metin = sondakiSatirSonlari(satirSonlariniDuzelt(metin));
        if (metin) parcalar.push(metin);
    }
    return parcalar.length ? parcalar.join('\n') : null;
}

class PetekDefterSerilestirici {
    constructor(api) { this.api = api; }

    deserializeNotebook(icerik) {
        const api = this.api;
        const gozler = defterAyristir(new TextDecoder('utf-8').decode(icerik));
        const hucreler = gozler.map((g) => {
            if (g.tur === 'anlatim') return new api.NotebookCellData(api.NotebookCellKind.Markup, g.kaynak, 'markdown');
            const h = new api.NotebookCellData(api.NotebookCellKind.Code, g.kaynak, 'petek');
            if (g.cikti) h.outputs = [new api.NotebookCellOutput([api.NotebookCellOutputItem.stdout(g.cikti)])];
            return h;
        });
        return new api.NotebookData(hucreler);
    }

    serializeNotebook(veri) {
        const markup = this.api.NotebookCellKind.Markup;
        const gozler = (veri.cells || []).map((h) => (h.kind === markup
            ? { tur: 'anlatim', kaynak: h.value, cikti: null }
            : { tur: 'kod', kaynak: h.value, cikti: hucreCiktisiMetni(h.outputs) }));
        return new TextEncoder().encode(defterYaz(gozler));
    }
}

// ---------------------------------------------------------------------------------------------
// VS Code defter denetleyicisi (çalıştırma): petek defter --json
// ---------------------------------------------------------------------------------------------
function jsonSonucuAyristir(metin) {
    const satirlar = String(metin || '').trim().split(/\r?\n/);
    for (let i = satirlar.length - 1; i >= 0; i--) {
        const s = satirlar[i].trim();
        if (!s.startsWith('{')) continue;
        try {
            const v = JSON.parse(s);
            if (v && Array.isArray(v.gozler)) return v;
        } catch (e) { /* önceki satıra bak */ }
    }
    return null;
}

class PetekDefterDenetleyicisi {
    /**
     * @param api vscode modülü
     * @param cliKomutuCoz () => ['petek'] gibi CLI taban komutu
     * @param gunlukYaz (satır) => void
     */
    constructor(api, cliKomutuCoz, gunlukYaz) {
        this.api = api;
        this.cliKomutuCoz = cliKomutuCoz;
        this.gunlukYaz = gunlukYaz || (() => {});
        this.kosular = new Map(); // defter uri -> { surec, yurutmeler, bitti }
        this.abonelikler = [];
        this.denetleyici = api.notebooks.createNotebookController(DENETLEYICI_KIMLIGI, DEFTER_TURU, 'Petek');
        this.denetleyici.supportedLanguages = ['petek'];
        this.denetleyici.supportsExecutionOrder = true;
        this.denetleyici.description = 'Gözler yukarıdan sırayla çalışır';
        this.denetleyici.executeHandler = (hucreler, defter) => this.calistir(hucreler, defter);
        this.denetleyici.interruptHandler = (defter) => this.durdur(defter);
        this.abonelikler.push(this.denetleyici);
        if (api.workspace && typeof api.workspace.onDidCloseNotebookDocument === 'function') {
            this.abonelikler.push(api.workspace.onDidCloseNotebookDocument((d) => this.durdur(d)));
        }
    }

    dispose() {
        for (const kosu of this.kosular.values()) this.kosuyuBitir(kosu);
        this.kosular.clear();
        for (const a of this.abonelikler) {
            try { if (a && typeof a.dispose === 'function') a.dispose(); } catch (e) { /* yoksay */ }
        }
        this.abonelikler = [];
    }

    calismaKlasoru(defter) {
        if (defter.uri && defter.uri.scheme === 'file') return path.dirname(defter.uri.fsPath);
        const klasorler = this.api.workspace && this.api.workspace.workspaceFolders;
        if (klasorler && klasorler.length && klasorler[0].uri.scheme === 'file') return klasorler[0].uri.fsPath;
        return os.homedir();
    }

    /** Çalışan koşuyu durdurur; çıktıları değişmemiş gözlerin yürütmeleri sonuçsuz biter. */
    durdur(defter) {
        const anahtar = defter && defter.uri ? defter.uri.toString() : '';
        const kosu = this.kosular.get(anahtar);
        if (!kosu) return;
        this.kosular.delete(anahtar);
        this.kosuyuBitir(kosu);
    }

    kosuyuBitir(kosu) {
        if (kosu.bitti) return;
        kosu.bitti = true;
        if (kosu.surec) {
            try { kosu.surec.kill(); } catch (e) { /* zaten bitti */ }
        }
        for (const y of kosu.yurutmeler) {
            try { y.end(undefined, Date.now()); } catch (e) { /* zaten bitti */ }
        }
    }

    /** İstenen en alttaki kod gözüne kadar bütün kod gözlerini baştan çalıştırır. */
    calistir(hucreler, defter) {
        const api = this.api;
        const kodlar = defter.getCells().filter((h) => h.kind === api.NotebookCellKind.Code);
        const sira = new Map(kodlar.map((h, i) => [h.index, i])); // defterdeki konum -> kod gözü sırası
        let son = -1;
        for (const h of hucreler) if (sira.has(h.index)) son = Math.max(son, sira.get(h.index));
        if (son < 0) return Promise.resolve();
        const calisacak = kodlar.slice(0, son + 1);
        this.durdur(defter);

        const anahtar = defter.uri.toString();
        const kosu = { surec: null, yurutmeler: [], bitti: false };
        this.kosular.set(anahtar, kosu);
        const baslangic = Date.now();
        kosu.yurutmeler = calisacak.map((h, i) => {
            const y = this.denetleyici.createNotebookCellExecution(h);
            y.executionOrder = i + 1;
            y.start(baslangic);
            return y;
        });
        const sonYurutme = kosu.yurutmeler[kosu.yurutmeler.length - 1];
        const metinCiktisi = (mime, metin) => new api.NotebookCellOutput([mime === STDERR_MIME
            ? api.NotebookCellOutputItem.stderr(metin) : api.NotebookCellOutputItem.stdout(metin)]);
        const hepsiniBitir = (ileti) => {
            if (kosu.bitti) return;
            kosu.bitti = true;
            if (this.kosular.get(anahtar) === kosu) this.kosular.delete(anahtar);
            const simdi = Date.now();
            for (const y of kosu.yurutmeler) {
                try { // çalışırken silinen göz ötekileri engellemesin
                    if (y === sonYurutme) {
                        y.replaceOutput([metinCiktisi(STDERR_MIME, ileti)]);
                        y.end(false, simdi);
                    } else {
                        y.end(undefined, simdi);
                    }
                } catch (e) { /* göz artık yok */ }
            }
        };

        const taban = this.cliKomutuCoz();
        const argumanlar = [...taban.slice(1), 'defter', '--json'];
        const dizin = this.calismaKlasoru(defter);
        const istek = JSON.stringify({ gozler: calisacak.map((h) => h.document.getText()), dizin });
        this.gunlukYaz(`[Petek Defter] ${[taban[0], ...argumanlar].join(' ')} (${calisacak.length} göz)`);

        return new Promise((coz) => {
            let surec;
            try {
                surec = child_process.spawn(taban[0], argumanlar, { cwd: dizin, stdio: ['pipe', 'pipe', 'pipe'] });
            } catch (hata) {
                hepsiniBitir(`Petek çalıştırılamadı: ${surecHatasiMetni(hata)}. Ayar: petek.sunucu.komut`);
                return coz();
            }
            kosu.surec = surec;
            const stdout = [];
            const stderr = [];
            surec.stdout.on('data', (p) => stdout.push(p));
            surec.stderr.on('data', (p) => stderr.push(p));
            surec.stdin.on('error', () => { /* süreç erken kapandı; 'close' ya da 'error' bildirir */ });
            surec.on('error', (hata) => {
                hepsiniBitir(`Petek çalıştırılamadı (${taban[0]}): ${surecHatasiMetni(hata)}. Ayar: petek.sunucu.komut`);
                coz();
            });
            surec.on('close', () => {
                if (kosu.bitti) return coz(); // durduruldu ya da başlatılamadı
                const cikti = Buffer.concat(stdout).toString('utf8');
                const hataMetni = Buffer.concat(stderr).toString('utf8');
                const sonuc = jsonSonucuAyristir(cikti);
                if (!sonuc || sonuc.gozler.length !== calisacak.length) {
                    hepsiniBitir('Defter sonucu okunamadı (petek defter --json desteklenmiyor olabilir).\n'
                        + (hataMetni || cikti).slice(0, 2000));
                    return coz();
                }
                kosu.bitti = true;
                if (this.kosular.get(anahtar) === kosu) this.kosular.delete(anahtar);
                const simdi = Date.now();
                kosu.yurutmeler.forEach((y, i) => {
                    const g = sonuc.gozler[i] || {};
                    const ciktilar = [];
                    if (g.cikti) ciktilar.push(metinCiktisi(STDOUT_MIME, g.cikti));
                    if (g.hata) ciktilar.push(metinCiktisi(STDERR_MIME, g.hata));
                    try { // çalışırken silinen göz ötekileri engellemesin
                        y.replaceOutput(ciktilar);
                        y.end(!g.hata, simdi);
                    } catch (e) { /* göz artık yok */ }
                });
                if (hataMetni.trim()) this.gunlukYaz(`[Petek Defter] ${hataMetni.trim()}`);
                coz();
            });
            surec.stdin.end(istek, 'utf8');
        });
    }
}

const YENI_DEFTER_ANLATIMI = '# Yeni defter\n\nAnlatımı Markdown gözlerine, kodu Petek gözlerine yaz. Bir gözü çalıştırmak '
    + 'üstündeki bütün kod gözlerini de sırayla yeniden çalıştırır.';
const YENI_DEFTER_KODU = 'yazdır("Merhaba, defter!")';

/** Yeni, adsız bir Petek defteri açar. */
async function yeniDefterAc(api) {
    const veri = new api.NotebookData([
        new api.NotebookCellData(api.NotebookCellKind.Markup, YENI_DEFTER_ANLATIMI, 'markdown'),
        new api.NotebookCellData(api.NotebookCellKind.Code, YENI_DEFTER_KODU, 'petek'),
    ]);
    const belge = await api.workspace.openNotebookDocument(DEFTER_TURU, veri);
    await api.window.showNotebookDocument(belge);
    return belge;
}

/** Serileştiriciyi, denetleyiciyi ve 'Petek: Yeni Defter' komutunu kaydeder; atılacak nesneleri döndürür. */
function defterBilesenleriniKur(api, cliKomutuCoz, gunlukYaz) {
    const atilacaklar = [
        api.workspace.registerNotebookSerializer(DEFTER_TURU, new PetekDefterSerilestirici(api), { transientOutputs: false }),
        new PetekDefterDenetleyicisi(api, cliKomutuCoz, gunlukYaz),
    ];
    if (api.commands && typeof api.commands.registerCommand === 'function') {
        atilacaklar.push(api.commands.registerCommand('petek.defterOlustur', () => yeniDefterAc(api)));
    }
    return atilacaklar;
}

module.exports = {
    DEFTER_TURU,
    DENETLEYICI_KIMLIGI,
    defterAyristir,
    defterYaz,
    hucreCiktisiMetni,
    jsonSonucuAyristir,
    PetekDefterSerilestirici,
    PetekDefterDenetleyicisi,
    yeniDefterAc,
    defterBilesenleriniKur
};
