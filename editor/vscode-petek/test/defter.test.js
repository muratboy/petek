/**
 * Petek VS Code Eklentisi - Petek defteri (defter.js) test paketi
 * Biçim (ayrıştırma/yazma) birim testleri, sahte Notebook API ile serileştirici ve gerçek
 * `python3 ana.py defter --json` ile uçtan uca denetleyici testleri. Bağımlılıksız.
 */
'use strict';

const assert = require('assert');
const fs = require('fs');
const os = require('os');
const path = require('path');
const Module = require('module');

const {
    defterAyristir, defterYaz, hucreCiktisiMetni, jsonSonucuAyristir,
    PetekDefterSerilestirici, PetekDefterDenetleyicisi, defterBilesenleriniKur, DEFTER_TURU, DENETLEYICI_KIMLIGI
} = require('../defter');

const ANA_PY = path.resolve(__dirname, '..', '..', '..', 'ana.py');
const PYTHON = process.env.PETEK_PYTHON || 'python3';

// ---------------------------------------------------------------------------
// Sahte Notebook API
// ---------------------------------------------------------------------------
const STDOUT = 'application/vnd.code.notebook.stdout';
const STDERR = 'application/vnd.code.notebook.stderr';
const kodla = (s) => new TextEncoder().encode(s);
const coz = (b) => new TextDecoder().decode(b);

class SahteHucreVerisi {
    constructor(kind, value, languageId) { this.kind = kind; this.value = value; this.languageId = languageId; this.outputs = []; }
}
class SahteDefterVerisi {
    constructor(cells) { this.cells = cells; }
}
class SahteCikti {
    constructor(items) { this.items = items; }
}
const SahteCiktiOgesi = {
    stdout: (s) => ({ mime: STDOUT, data: kodla(s) }),
    stderr: (s) => ({ mime: STDERR, data: kodla(s) }),
    text: (s, mime) => ({ mime: mime || 'text/plain', data: kodla(s) }),
};

class SahteYurutme {
    constructor(hucre) { this.hucre = hucre; this.executionOrder = undefined; this.olaylar = []; this.ciktilar = null; this.basari = 'yok'; }
    start(t) { this.olaylar.push('start'); this.baslangic = t; }
    replaceOutput(c) {
        if (!this.olaylar.includes('start') || this.olaylar.includes('end')) throw new Error('durum dışı çıktı');
        this.olaylar.push('output'); this.ciktilar = c; return Promise.resolve();
    }
    end(basari) {
        if (this.olaylar.includes('end')) throw new Error('iki kez bitti');
        this.olaylar.push('end'); this.basari = basari;
    }
    metinler() {
        return (this.ciktilar || []).map((c) => [c.items[0].mime === STDERR ? 'stderr' : 'stdout', coz(c.items[0].data)]);
    }
}

function sahteApiKur() {
    const kayit = { denetleyiciler: [], serilestiriciler: [], komutlar: new Map(), kapanmaDinleyicileri: [], yurutmeler: [] };
    const api = {
        NotebookCellKind: { Markup: 1, Code: 2 },
        NotebookCellData: SahteHucreVerisi,
        NotebookData: SahteDefterVerisi,
        NotebookCellOutput: SahteCikti,
        NotebookCellOutputItem: SahteCiktiOgesi,
        notebooks: {
            createNotebookController(kimlik, tur, etiket) {
                const d = {
                    kimlik, tur, etiket, atildi: false,
                    createNotebookCellExecution(hucre) {
                        const y = new SahteYurutme(hucre);
                        kayit.yurutmeler.push(y);
                        return y;
                    },
                    dispose() { this.atildi = true; },
                };
                kayit.denetleyiciler.push(d);
                return d;
            },
        },
        workspace: {
            workspaceFolders: [],
            registerNotebookSerializer(tur, s, secenekler) {
                kayit.serilestiriciler.push({ tur, s, secenekler });
                return { dispose() {} };
            },
            onDidCloseNotebookDocument(f) { kayit.kapanmaDinleyicileri.push(f); return { dispose() {} }; },
        },
        commands: { registerCommand(ad, f) { kayit.komutlar.set(ad, f); return { dispose() {} }; } },
    };
    return { api, kayit };
}

function sahteDefter(dosya, gozler) {
    // gozler: [['kod'|'anlatim', metin], ...]
    const hucreler = gozler.map(([tur, metin], index) => ({
        index, kind: tur === 'kod' ? 2 : 1, document: { getText: () => metin },
    }));
    return { uri: { scheme: 'file', fsPath: dosya, toString: () => 'file://' + dosya }, getCells: () => hucreler, hucreler };
}

// ---------------------------------------------------------------------------
// Testler
// ---------------------------------------------------------------------------
async function testleriCalistir() {
    console.log('=== Petek defteri (defter.js) testleri ===');

    // 1. Biçim: ayrıştırma
    const metin = [
        '# Başlık', '', 'Anlatım `kod`.', '',
        '```petek', 'x = 5', 'yazdır(x)', '```', '',
        '```çıktı', '5', '```', '',
        'Arada.', '',
        '````python', '```petek', 'göz değil', '```', '````', '',
        '~~~petek', 'y = 1', '~~~', '',
        '   ```petek', 'girintili: anlatım', '```', '',
        '```petek', '```',
    ].join('\n') + '\n';
    const gozler = defterAyristir(metin);
    assert.deepStrictEqual(gozler.map((g) => g.tur), ['anlatim', 'kod', 'anlatim', 'kod', 'anlatim', 'kod']);
    assert.deepStrictEqual(gozler[1], { tur: 'kod', kaynak: 'x = 5\nyazdır(x)', cikti: '5' });
    assert.ok(gozler[2].kaynak.includes('```petek\ngöz değil'), 'başka çitin içindeki ```petek göz değildir');
    assert.deepStrictEqual(gozler[3], { tur: 'kod', kaynak: 'y = 1', cikti: null });
    assert.ok(gozler[4].kaynak.startsWith('   ```petek'), 'girintili çit anlatımdır');
    assert.deepStrictEqual(gozler[5], { tur: 'kod', kaynak: '', cikti: null });
    // CRLF ve BOM
    assert.deepStrictEqual(defterAyristir('﻿```petek\r\na\r\n```\r\n'), [{ tur: 'kod', kaynak: 'a', cikti: null }]);
    // Kapanmamış göz dosya sonuna kadar sürer
    assert.deepStrictEqual(defterAyristir('```petek\na\nb'), [{ tur: 'kod', kaynak: 'a\nb', cikti: null }]);
    console.log('  ✓ ayrıştırma (göz, çıktı, başka çitler, girinti, CRLF/BOM, kapanmamış çit)');

    // 2. Biçim: yazma ve gidiş-dönüş
    const ornek = [
        { tur: 'anlatim', kaynak: '\n\nÖrnek:\n\n```petek\nx = 1\n```\n\n', cikti: null },
        { tur: 'kod', kaynak: 'a = 1', cikti: '' },
        { tur: 'anlatim', kaynak: '```çıktı\nsahte\n```', cikti: null },
        { tur: 'kod', kaynak: 'b\n```\nc', cikti: '````x' },
        { tur: 'anlatim', kaynak: 'kapanmamış\n```bal\nkod', cikti: null },
        { tur: 'kod', kaynak: 'son\r\n', cikti: null },
    ];
    const yazili = defterYaz(ornek);
    assert.strictEqual(yazili, [
        'Örnek:', '', ' ```petek', 'x = 1', '```', '',
        '```petek', 'a = 1', '```', '',
        ' ```çıktı', 'sahte', '```', '',
        '````petek', 'b', '```', 'c', '````', '', '`````çıktı', '````x', '`````', '',
        'kapanmamış', '```bal', 'kod', '```', '',
        '```petek', 'son', '', '```', '',
    ].join('\n'));
    const geri = defterAyristir(yazili);
    assert.deepStrictEqual(geri.map((g) => g.tur), ['anlatim', 'kod', 'anlatim', 'kod', 'anlatim', 'kod']);
    assert.strictEqual(defterYaz(geri), yazili, 'yazma -> ayrıştırma -> yazma sabit');
    assert.strictEqual(defterYaz([]), '');
    console.log('  ✓ yazma (değişken uzunlukta çit, anlatımdaki ```petek, kapanmamış çit) ve gidiş-dönüş');

    // 3. Serileştirici
    const { api, kayit } = sahteApiKur();
    const ser = new PetekDefterSerilestirici(api);
    const veri = ser.deserializeNotebook(kodla(metin));
    assert.deepStrictEqual(veri.cells.map((h) => [h.kind, h.languageId]),
        [[1, 'markdown'], [2, 'petek'], [1, 'markdown'], [2, 'petek'], [1, 'markdown'], [2, 'petek']]);
    assert.strictEqual(veri.cells[1].outputs.length, 1);
    assert.strictEqual(coz(veri.cells[1].outputs[0].items[0].data), '5');
    assert.strictEqual(veri.cells[3].outputs.length, 0);
    // Çalıştırma sonrası: stdout + stderr çıktıları tek ```çıktı bloğunda birleşir
    veri.cells[3].outputs = [new SahteCikti([SahteCiktiOgesi.stdout('bir\n')]), new SahteCikti([SahteCiktiOgesi.stderr('hata')])];
    const kaydedilen = coz(ser.serializeNotebook(veri));
    assert.deepStrictEqual(defterAyristir(kaydedilen)[3], { tur: 'kod', kaynak: 'y = 1', cikti: 'bir\nhata' });
    assert.strictEqual(hucreCiktisiMetni([new SahteCikti([SahteCiktiOgesi.text('düz', 'text/plain')])]), 'düz');
    assert.strictEqual(hucreCiktisiMetni([new SahteCikti([{ mime: 'image/png', data: new Uint8Array([1]) }])]), null);
    assert.strictEqual(hucreCiktisiMetni([]), null);
    console.log('  ✓ serileştirici (Markdown/Petek hücreleri, çıktıların birleşmesi)');

    // 4. Bileşen kaydı
    const atilacaklar = defterBilesenleriniKur(api, () => [PYTHON, ANA_PY], () => {});
    assert.strictEqual(kayit.serilestiriciler[0].tur, DEFTER_TURU);
    assert.deepStrictEqual(kayit.serilestiriciler[0].secenekler, { transientOutputs: false });
    const d = kayit.denetleyiciler[0];
    assert.strictEqual(d.kimlik, DENETLEYICI_KIMLIGI);
    assert.strictEqual(d.tur, DEFTER_TURU);
    assert.deepStrictEqual(d.supportedLanguages, ['petek']);
    assert.strictEqual(d.supportsExecutionOrder, true);
    assert.ok(kayit.komutlar.has('petek.defterOlustur'));
    atilacaklar[1].dispose();
    assert.ok(d.atildi);
    console.log('  ✓ serileştirici, denetleyici ve komut kaydı');

    // 5. Uçtan uca: gerçek petek defter --json
    const dizin = fs.mkdtempSync(path.join(os.tmpdir(), 'petek-defter-'));
    try {
        fs.writeFileSync(path.join(dizin, 'veri.txt'), 'dosyadan merhaba', 'utf8');
        const gunluk = [];
        const { api: api2, kayit: k2 } = sahteApiKur();
        const den = new PetekDefterDenetleyicisi(api2, () => [PYTHON, ANA_PY], (s) => gunluk.push(s));
        const defter = sahteDefter(path.join(dizin, 'ders.defter'), [
            ['anlatim', '# Ders'],
            ['kod', 'x = 5\nyazdır("x:", x)'],
            ['anlatim', 'ara'],
            ['kod', 'işlev böl(a, b)\n    döndür a / b\nyazdır(dosya_oku("veri.txt"))'],
            ['kod', 'yazdır(böl(x, 0))'],
            ['kod', 'yazdır("burası çalışmaz")'],
        ]);
        const h = defter.hucreler;
        // Üçüncü kod gözünü çalıştırmak 1. ve 2. kod gözlerini de çalıştırır; 4. kod gözü çalışmaz
        await d2Calistir(den, [h[4]], defter);
        const y = k2.yurutmeler;
        assert.strictEqual(y.length, 3);
        assert.deepStrictEqual(y.map((e) => e.hucre.index), [1, 3, 4]);
        assert.deepStrictEqual(y.map((e) => e.executionOrder), [1, 2, 3]);
        assert.deepStrictEqual(y[0].metinler(), [['stdout', 'x: 5']]);
        assert.deepStrictEqual(y[1].metinler(), [['stdout', 'dosyadan merhaba']], 'çalışma klasörü defterin klasörü');
        assert.strictEqual(y[2].metinler()[0][0], 'stderr');
        assert.ok(y[2].metinler()[0][1].includes('göz 2 - Satır 2'), y[2].metinler()[0][1]);
        assert.ok(y[2].metinler()[0][1].includes('Sıfıra bölme'), y[2].metinler()[0][1]);
        assert.deepStrictEqual(y.map((e) => e.basari), [true, true, false]);
        assert.ok(gunluk[0].includes('defter --json'));
        console.log('  ✓ yukarıdan sırayla çalıştırma (sıra numarası, stdout/stderr, hata konumu, çalışma klasörü)');

        // 5b. Birden çok hücre (Tümünü Çalıştır): en alttakine kadar hepsi, bir kez
        k2.yurutmeler.length = 0;
        await d2Calistir(den, [h[1], h[5], h[3]], defter);
        assert.strictEqual(k2.yurutmeler.length, 4);
        assert.deepStrictEqual(k2.yurutmeler[3].metinler(), [['stdout', 'burası çalışmaz']]);
        console.log('  ✓ tümünü çalıştırma tek koşu');

        // 5c. Durdurma: sonsuz döngü kesilir, yürütmeler sonuçsuz biter, eski çıktılar korunur
        k2.yurutmeler.length = 0;
        const sonsuz = sahteDefter(path.join(dizin, 'sonsuz.defter'), [['kod', 'yazdır(1)'], ['kod', 'iken doğru\n    boş']]);
        const bitis = den.calistir([sonsuz.hucreler[1]], sonsuz);
        await new Promise((r) => setTimeout(r, 400));
        den.denetleyici.interruptHandler(sonsuz);
        await bitis;
        assert.deepStrictEqual(k2.yurutmeler.map((e) => [e.basari, e.ciktilar]), [[undefined, null], [undefined, null]]);
        console.log('  ✓ durdurma');

        // 5d. Komut bulunamazsa çalıştırılan gözde Türkçe ileti
        const { api: api3, kayit: k3 } = sahteApiKur();
        const den3 = new PetekDefterDenetleyicisi(api3, () => ['petek-olmayan-komut-xyz'], () => {});
        await den3.calistir([h[3]], defter);
        assert.deepStrictEqual(k3.yurutmeler.map((e) => e.basari), [undefined, false]);
        const ileti = k3.yurutmeler[1].metinler()[0][1];
        assert.ok(ileti.includes('komut bulunamadı') && ileti.includes('petek.sunucu.komut') && !ileti.includes('ENOENT'), ileti);
        assert.strictEqual(k3.yurutmeler[0].ciktilar, null, 'öteki gözlerin çıktısı silinmez');
        console.log('  ✓ komut bulunamadı iletisi');
        den.dispose();
    } finally {
        fs.rmSync(dizin, { recursive: true, force: true });
    }

    // 6. JSON sonucu: son JSON satırı alınır (öncesine sızan çıktı önemsenmez)
    assert.deepStrictEqual(jsonSonucuAyristir('gürültü\n{"surum": 1, "gozler": []}\n'), { surum: 1, gozler: [] });
    assert.strictEqual(jsonSonucuAyristir('{"baska": 1}'), null);
    assert.strictEqual(jsonSonucuAyristir(''), null);
    console.log('  ✓ JSON sonucu ayrıştırma');

    // 7. Dil sunucusu defter gözlerini almaz (yanlış "tanımsız" tanılamaları olmasın)
    const eskiYukle = Module._load;
    Module._load = function (istek) {
        if (istek === 'vscode') return {};
        return eskiYukle.apply(this, arguments);
    };
    try {
        const { lspBelgesiMi } = require('../extension');
        assert.strictEqual(lspBelgesiMi({ languageId: 'petek', uri: { scheme: 'file' } }), true);
        assert.strictEqual(lspBelgesiMi({ languageId: 'petek', uri: { scheme: 'untitled' } }), true);
        assert.strictEqual(lspBelgesiMi({ languageId: 'petek', uri: { scheme: 'vscode-notebook-cell' } }), false);
        assert.strictEqual(lspBelgesiMi({ languageId: 'markdown', uri: { scheme: 'file' } }), false);
        assert.strictEqual(lspBelgesiMi(null), false);
    } finally {
        Module._load = eskiYukle;
    }
    console.log('  ✓ defter gözleri dil sunucusuna gönderilmez');

    console.log('\n=== Defter testleri geçti ===');
}

async function d2Calistir(denetleyici, hucreler, defter) {
    await denetleyici.denetleyici.executeHandler(hucreler, defter, denetleyici.denetleyici);
}

testleriCalistir().then(() => process.exit(0)).catch((hata) => {
    console.error('TEST BAŞARISIZ:', hata && hata.stack ? hata.stack : hata);
    process.exit(1);
});
