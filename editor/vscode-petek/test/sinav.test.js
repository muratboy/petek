/**
 * Petek VS Code Eklentisi - Test Gezgini (sinav.js) test paketi
 * Saf işlevlerin birim testleri + sahte Testing API ile gerçek `python3 ana.py test --json` uçtan uca testleri.
 * Bağımlılıksız; Node.js yerleşik modülleriyle çalışır.
 */
'use strict';

const assert = require('assert');
const fs = require('fs');
const os = require('os');
const path = require('path');

const {
    PetekSinavDenetleyicisi, sinavDosyasiMi, sinavIslevleriniBul, ornekleriBul, jsonKaydiAyristir, sonuclariUygula, surecHatasiMetni
} = require('../sinav');

const ANA_PY = path.resolve(__dirname, '..', '..', '..', 'ana.py');
const PYTHON = process.env.PETEK_PYTHON || 'python3';

// ---------------------------------------------------------------------------
// Sahte VS Code Testing API
// ---------------------------------------------------------------------------
class SahteUri {
    constructor(fsPath) { this.fsPath = fsPath; this.scheme = 'file'; }
    toString() { return 'file://' + this.fsPath; }
    static file(p) { return new SahteUri(p); }
}
class SahteRange {
    constructor(a, b, c, d) { this.start = { line: a, character: b }; this.end = { line: c, character: d }; }
}
class SahteLocation {
    constructor(uri, range) { this.uri = uri; this.range = range; }
}
class SahteTestMessage {
    constructor(message) { this.message = message; }
    static diff(message, expected, actual) {
        const m = new SahteTestMessage(message);
        m.expectedOutput = expected;
        m.actualOutput = actual;
        return m;
    }
}
class SahteKoleksiyon {
    constructor(sahip) { this.sahip = sahip; this.m = new Map(); }
    add(o) { o.parent = this.sahip; this.m.set(o.id, o); }
    delete(id) { this.m.delete(id); }
    get(id) { return this.m.get(id); }
    replace(liste) { this.m = new Map(); for (const o of liste) this.add(o); }
    forEach(f) { this.m.forEach((v) => f(v)); }
    get size() { return this.m.size; }
}
class SahteTestRun {
    constructor() { this.olaylar = []; this.cikti = ''; this.bitti = false; }
    started(o) { this.olaylar.push(['started', o.id]); }
    passed(o) { this.olaylar.push(['passed', o.id]); }
    failed(o, m) { this.olaylar.push(['failed', o.id, m]); }
    errored(o, m) { this.olaylar.push(['errored', o.id, m]); }
    skipped(o) { this.olaylar.push(['skipped', o.id]); }
    appendOutput(s) { this.cikti += s; }
    end() { this.bitti = true; }
    sonuc(id) {
        const s = this.olaylar.filter((x) => x[1] === id && x[0] !== 'started');
        return s.length ? s[s.length - 1] : null;
    }
}

function sahteApiKur(kokDizin) {
    const kayit = { profiller: [], kosular: [] };
    const denetleyici = {
        items: new SahteKoleksiyon(undefined),
        createTestItem: (id, label, uri) => {
            const o = { id, label, uri, range: undefined, parent: undefined };
            o.children = new SahteKoleksiyon(o);
            return o;
        },
        createRunProfile: (ad, tur, isleyici, varsayilan) => {
            const p = { ad, isleyici, varsayilan, dispose: () => {} };
            kayit.profiller.push(p);
            return p;
        },
        createTestRun: () => { const r = new SahteTestRun(); kayit.kosular.push(r); return r; },
        dispose: () => {}
    };
    const bos = () => ({ dispose: () => {} });
    const api = {
        Uri: SahteUri, Range: SahteRange, Location: SahteLocation, TestMessage: SahteTestMessage,
        TestRunProfileKind: { Run: 1 },
        tests: { createTestController: () => denetleyici },
        workspace: {
            textDocuments: [],
            findFiles: async () => fs.readdirSync(kokDizin).filter((a) => a.endsWith('.bal'))
                .map((a) => SahteUri.file(path.join(kokDizin, a))),
            asRelativePath: (uri) => path.relative(kokDizin, uri.fsPath),
            getWorkspaceFolder: () => ({ uri: SahteUri.file(kokDizin) }),
            createFileSystemWatcher: () => ({ onDidCreate: bos, onDidChange: bos, onDidDelete: bos, dispose: () => {} }),
            onDidOpenTextDocument: bos,
            onDidChangeTextDocument: bos
        }
    };
    return { api, denetleyici, kayit };
}

// ---------------------------------------------------------------------------
async function testleriCalistir() {
    console.log('=== Petek Test Gezgini Testleri ===');

    // 1. Sınav dosyası adları (ana.py TEST_KALIPLARI)
    for (const ad of ['sinav_hesap.bal', 'sınav_çarpım.bal', 'test_a.bal', 'testler_b.bal', 'x_test.bal', 'y_sınav.bal', '/a/b/z_sinav.bal']) {
        assert.ok(sinavDosyasiMi(ad), ad);
    }
    for (const ad of ['hesap.bal', 'test_a.py', 'sinavlar.bal', 'testx.bal']) {
        assert.ok(!sinavDosyasiMi(ad), ad);
    }
    console.log('  ✓ sınav dosyası kalıpları');

    // 2. Sınav işlevlerini bulma: girintisiz tanımlar, Türkçe harfler, konum, yinelenen ad bir kez
    {
        const metin = [
            'işlev topla(a, b)',
            '    döndür a + b',
            'işlev test_topla()',
            '    doğrula(topla(1, 2) == 3)',
            'fonksiyon sına_çarpım ()',
            '    işlev test_iç()',
            'işlev sina_x(a)',
            'işlev test_topla()',
            '# işlev test_yorum()',
            'işlev testsiz()'
        ].join('\r\n');
        const bulunan = sinavIslevleriniBul(metin);
        assert.deepStrictEqual(bulunan.map((f) => f.ad), ['test_topla', 'sına_çarpım', 'sina_x']);
        assert.deepStrictEqual(bulunan[0], { ad: 'test_topla', satir: 2, sutun: 6, bitis: 16 });
        assert.strictEqual(bulunan[1].satir, 4);
        assert.strictEqual(bulunan[1].sutun, 10);
    }
    console.log('  ✓ sınav işlevlerini bulma');

    // 2b. İşlev örnekleri ('örnekler:' bloğu): ad petek test'teki gibi "işlev örneği N"; ';' ve çok satırlı örnek
    {
        const metin = [
            'işlev kare(x)',
            '    döndür x * x',
            'örnekler:',
            '    kare(3) == 9',
            '    # yorum satırı sayılmaz',
            '',
            '    kare(-2) == 4; kare(0) == 0',
            '    kare(',
            '        2) == 4',
            'işlev yarım(x) = x / 2',
            'örnekler   # iki nokta isteğe bağlı',
            '    yarım(4) == 2',
            'yazdır("örnekler; değil")',
            'örnekler:',
            '    kare(1) == 1'
        ].join('\n');
        const bulunan = ornekleriBul(metin);
        assert.deepStrictEqual(bulunan.map((o) => o.ad),
            ['kare örneği 1', 'kare örneği 2', 'kare örneği 3', 'kare örneği 4', 'yarım örneği 1']);
        assert.deepStrictEqual(bulunan[0], { ad: 'kare örneği 1', satir: 3, sutun: 4, bitis: 16 });
        assert.deepStrictEqual([bulunan[1].satir, bulunan[1].sutun, bulunan[2].satir, bulunan[2].sutun], [6, 4, 6, 19]);
        assert.strictEqual(bulunan[3].satir, 7, 'çok satırlı örnek ilk satırında');
        assert.strictEqual(bulunan[4].satir, 11);
    }
    console.log('  ✓ işlev örneklerini bulma');

    // 3. JSON kaydı: önceki satırlar (uyarı vb.) atlanır, bozuk JSON null
    {
        const k = jsonKaydiAyristir('uyarı satırı\n{"bozuk"\n{"surum": 1, "dosyalar": []}\n');
        assert.ok(k && Array.isArray(k.dosyalar));
        assert.strictEqual(jsonKaydiAyristir('Traceback ...\n'), null);
    }
    console.log('  ✓ JSON kaydı ayrıştırma');

    // 4. Sonuç uygulama: sonuçsuz kalan istenen işlev errored olur
    {
        const run = new SahteTestRun();
        const dosyaOgesi = { id: 'd', uri: SahteUri.file('/x/sinav_a.bal') };
        const f1 = { id: 'd::test_a' }, f2 = { id: 'd::test_b' };
        sonuclariUygula(
            { dosyalar: [{ dosya: '/x/sinav_a.bal', durum: 'gecti', sinavlar: [{ ad: 'test_a', durum: 'gecti', sure_ms: 1 }] }] },
            [{ dosya: '/x/sinav_a.bal', dosyaOgesi, islevOgeleri: new Map([['test_a', f1], ['test_b', f2]]) }],
            run, { TestMessage: SahteTestMessage, Uri: SahteUri, Location: SahteLocation, Range: SahteRange });
        assert.strictEqual(run.sonuc('d::test_a')[0], 'passed');
        assert.strictEqual(run.sonuc('d::test_b')[0], 'errored');
    }
    console.log('  ✓ sonuç uygulama');

    // 5. Uçtan uca: sahte Test Gezgini + gerçek `python3 ana.py test --json`
    const dizin = fs.mkdtempSync(path.join(os.tmpdir(), 'petek_sinav_'));
    try {
        fs.writeFileSync(path.join(dizin, 'sinav_hesap.bal'), [
            'işlev topla(a, b)',
            '    döndür a + b',
            '',
            'işlev test_topla()',
            '    doğrula(topla(2, 3) == 5, "2 + 3 beş olmalı")',
            '',
            'işlev test_yanlış()',
            '    yazdır("ara çıktı")',
            '    doğrula(topla(2, 2) == 5, "2 + 2 beş değil")',
            '',
            'işlev sına_bölme()',
            '    değişken x = 1 / 0',
            ''
        ].join('\n'));
        fs.writeFileSync(path.join(dizin, 'cikti.bal'), 'yazdır("merhaba")\n');
        fs.writeFileSync(path.join(dizin, 'cikti.beklenen'), 'merhaba dünya\n');
        fs.writeFileSync(path.join(dizin, 'test_duz.bal'), 'değişken a = 1\n');
        fs.writeFileSync(path.join(dizin, 'yardimci.bal'), 'işlev yardım()\n    döndür 1\n');
        fs.writeFileSync(path.join(dizin, 'kare.bal'), [
            'işlev kare(x)',
            '    döndür x * x',
            'örnekler:',
            '    kare(3) == 9',
            '    kare(-2) == 5',
            'işlev yarım(x) = x / 2',
            'örnekler',
            '    yarım(4) == 2; yarım(1) == 0.5',
            ''
        ].join('\n'));

        const { api, denetleyici, kayit } = sahteApiKur(dizin);
        const gunluk = [];
        const sd = new PetekSinavDenetleyicisi(api, () => [PYTHON, ANA_PY], (s) => gunluk.push(s));
        await denetleyici.resolveHandler(undefined);

        const kimlik = (ad) => SahteUri.file(path.join(dizin, ad)).toString();
        const hesap = denetleyici.items.get(kimlik('sinav_hesap.bal'));
        assert.ok(hesap, 'sinav_hesap.bal keşfedilmeli');
        assert.ok(denetleyici.items.get(kimlik('cikti.bal')), '.beklenen eşli dosya keşfedilmeli');
        assert.ok(denetleyici.items.get(kimlik('test_duz.bal')), 'kalıba uyan işlevsiz dosya keşfedilmeli');
        assert.ok(!denetleyici.items.get(kimlik('yardimci.bal')), 'sınav olmayan dosya eklenmemeli');
        const islevAdlari = [];
        hesap.children.forEach((c) => islevAdlari.push(c.label));
        assert.deepStrictEqual(islevAdlari, ['test_topla', 'test_yanlış', 'sına_bölme']);
        assert.strictEqual(hesap.children.get(kimlik('sinav_hesap.bal') + '::test_topla').range.start.line, 3);
        const kare = denetleyici.items.get(kimlik('kare.bal'));
        assert.ok(kare, 'örnekler bloğu olan dosya keşfedilmeli');
        const ornekAdlari = [];
        kare.children.forEach((c) => ornekAdlari.push(c.label));
        assert.deepStrictEqual(ornekAdlari, ['kare örneği 1', 'kare örneği 2', 'yarım örneği 1', 'yarım örneği 2']);
        console.log('  ✓ çalışma alanı keşfi (sınav işlevleri ve işlev örnekleri)');

        const varsayilan = kayit.profiller.find((p) => p.varsayilan);
        const hizliProfil = kayit.profiller.find((p) => !p.varsayilan);
        assert.ok(varsayilan && hizliProfil, 'iki çalıştırma profili olmalı');

        // 5a. Hepsini çalıştır
        await varsayilan.isleyici({ include: undefined, exclude: [] }, { isCancellationRequested: false, onCancellationRequested: () => ({ dispose: () => {} }) });
        let run = kayit.kosular[kayit.kosular.length - 1];
        assert.ok(run.bitti);
        const h = kimlik('sinav_hesap.bal');
        assert.strictEqual(run.sonuc(h + '::test_topla')[0], 'passed');
        const yanlis = run.sonuc(h + '::test_yanlış');
        assert.strictEqual(yanlis[0], 'failed');
        assert.ok(yanlis[2].message.includes('2 + 2 beş değil'), yanlis[2].message);
        assert.strictEqual(yanlis[2].location.range.start.line, 8, 'hata satırı (0 tabanlı)');
        assert.strictEqual(run.sonuc(h + '::sına_bölme')[0], 'failed');
        const cikti = run.sonuc(kimlik('cikti.bal'));
        assert.strictEqual(cikti[0], 'failed');
        assert.strictEqual(cikti[2].expectedOutput, 'merhaba dünya\n');
        assert.strictEqual(cikti[2].actualOutput, 'merhaba\n');
        assert.strictEqual(run.sonuc(kimlik('test_duz.bal'))[0], 'passed');
        assert.ok(run.cikti.includes('ara çıktı'), 'sınav çıktısı çıktı paneline yazılmalı');
        const k = kimlik('kare.bal');
        assert.strictEqual(run.sonuc(k + '::kare örneği 1')[0], 'passed');
        const kalanOrnek = run.sonuc(k + '::kare örneği 2');
        assert.strictEqual(kalanOrnek[0], 'failed');
        assert.ok(kalanOrnek[2].message.includes('beklenen 5, bulunan 4'), kalanOrnek[2].message);
        assert.strictEqual(kalanOrnek[2].location.range.start.line, 4, 'örneğin satırı (0 tabanlı)');
        assert.strictEqual(run.sonuc(k + '::yarım örneği 1')[0], 'passed');
        assert.strictEqual(run.sonuc(k + '::yarım örneği 2')[0], 'passed');
        console.log('  ✓ hepsini çalıştırma (geçen, kalan, hata konumu, .beklenen farkı, örnekler)');

        // 5a2. Tek örnek (dosya::işlev örneği N)
        await varsayilan.isleyici({ include: [kare.children.get(k + '::kare örneği 2')], exclude: [] },
            { isCancellationRequested: false, onCancellationRequested: () => ({ dispose: () => {} }) });
        run = kayit.kosular[kayit.kosular.length - 1];
        assert.strictEqual(run.sonuc(k + '::kare örneği 2')[0], 'failed');
        assert.strictEqual(run.sonuc(k + '::kare örneği 1'), null, 'istenmeyen örnek çalışmamalı');
        assert.ok(gunluk.some((s) => s.includes('kare.bal::kare örneği 2')), gunluk.join('\n'));
        console.log('  ✓ tek örnek çalıştırma');

        // 5b. Tek işlev (dosya::işlev) — yalnız o çalışır
        const tek = hesap.children.get(h + '::test_topla');
        await varsayilan.isleyici({ include: [tek], exclude: [] }, { isCancellationRequested: false, onCancellationRequested: () => ({ dispose: () => {} }) });
        run = kayit.kosular[kayit.kosular.length - 1];
        assert.strictEqual(run.sonuc(h + '::test_topla')[0], 'passed');
        assert.strictEqual(run.sonuc(h + '::test_yanlış'), null, 'istenmeyen işlev çalışmamalı');
        assert.ok(gunluk.some((s) => s.includes('sinav_hesap.bal::test_topla')), gunluk.join('\n'));
        console.log('  ✓ tek işlev çalıştırma');

        // 5c. Dosya istenip bir işlev dışlanınca dışlanan çalışmaz; hızlı profil --hızlı ile yürür
        await hizliProfil.isleyici({ include: [hesap], exclude: [hesap.children.get(h + '::sına_bölme')] },
            { isCancellationRequested: false, onCancellationRequested: () => ({ dispose: () => {} }) });
        run = kayit.kosular[kayit.kosular.length - 1];
        assert.strictEqual(run.sonuc(h + '::test_topla')[0], 'passed');
        assert.strictEqual(run.sonuc(h + '::test_yanlış')[0], 'failed');
        assert.strictEqual(run.sonuc(h + '::sına_bölme'), null);
        assert.ok(gunluk[gunluk.length - 1].includes('--hızlı'));
        console.log('  ✓ dışlama ve hızlı profil');

        // 5d. CLI bulunamazsa açık hata
        const { api: api2, denetleyici: d2, kayit: k2 } = sahteApiKur(dizin);
        new PetekSinavDenetleyicisi(api2, () => ['petek-olmayan-komut-xyz'], () => {});
        await d2.resolveHandler(undefined);
        await k2.profiller[0].isleyici({ include: undefined, exclude: [] }, { isCancellationRequested: false, onCancellationRequested: () => ({ dispose: () => {} }) });
        const r2 = k2.kosular[0];
        const hata = r2.sonuc(h + '::test_topla');
        assert.strictEqual(hata[0], 'errored');
        assert.ok(hata[2].message.includes('petek.sunucu.komut'), hata[2].message);
        // Node'un İngilizce 'spawn ... ENOENT' iletisi yerine Türkçe karşılık
        assert.ok(hata[2].message.includes('komut bulunamadı'), hata[2].message);
        assert.ok(!hata[2].message.includes('ENOENT'), hata[2].message);
        assert.strictEqual(surecHatasiMetni({ code: 'EACCES', message: 'spawn x EACCES' }), 'komutu çalıştırma izni yok');
        assert.ok(surecHatasiMetni({ killed: true, signal: 'SIGTERM', message: 'Command failed' }).startsWith('süreç durduruldu'));
        assert.strictEqual(surecHatasiMetni({ code: 'EBILINMEYEN', message: 'ham ileti' }), 'ham ileti');
        console.log('  ✓ komut bulunamadı iletisi (Türkçe süreç hataları)');
        sd.dispose();
    } finally {
        fs.rmSync(dizin, { recursive: true, force: true });
    }

    console.log('\n=== Test Gezgini testleri geçti ===');
}

testleriCalistir().then(() => process.exit(0)).catch((hata) => {
    console.error('TEST BAŞARISIZ:', hata && hata.stack ? hata.stack : hata);
    process.exit(1);
});
