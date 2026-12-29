/**
 * Petek VS Code Eklentisi - LSP İstemcisi Bağımsız Test Paketi
 * Bağımlılık gerektirmeyen, Node.js yerleşik modülleri ile çalışan testler.
 */

const assert = require('assert');
const path = require('path');
const Module = require('module');

// -------------------------------------------------------------
// 1. Sahte VS Code Ortamı (Mocking)
// -------------------------------------------------------------

class SahteUri {
    constructor(str) {
        this._str = str;
        this.fsPath = str.replace(/^file:\/\//, '');
    }
    toString() {
        return this._str;
    }
    static parse(str) {
        return new SahteUri(str);
    }
    static file(p) {
        return new SahteUri('file://' + p);
    }
}

class SahteRange {
    constructor(startLine, startChar, endLine, endChar) {
        this.start = { line: startLine, character: startChar };
        this.end = { line: endLine, character: endChar };
    }
}

class SahtePosition {
    constructor(line, character) {
        this.line = line;
        this.character = character;
    }
}

class SahteDiagnostic {
    constructor(range, message, severity) {
        this.range = range;
        this.message = message;
        this.severity = severity;
        this.source = undefined;
        this.code = undefined;
    }
}

class SahteCompletionItem {
    constructor(label, kind) {
        this.label = label;
        this.kind = kind;
        this.detail = undefined;
        this.documentation = undefined;
        this.insertText = undefined;
    }
}

class SahteHover {
    constructor(contents, range) {
        this.contents = contents;
        this.range = range;
    }
}

class SahteDocumentSymbol {
    constructor(name, detail, kind, range, selectionRange) {
        this.name = name;
        this.detail = detail;
        this.kind = kind;
        this.range = range;
        this.selectionRange = selectionRange;
        this.children = [];
    }
}

class SahteMarkdownString {
    constructor(value = '') {
        this.value = value;
    }
}

class SahteDiagnosticCollection {
    constructor(name) {
        this.name = name;
        this.kayitlar = new Map(); // uriStr -> Array<Diagnostic>
    }
    set(uri, list) {
        this.kayitlar.set(uri.toString(), list || []);
    }
    get(uri) {
        return this.kayitlar.get(uri.toString()) || [];
    }
    delete(uri) {
        this.kayitlar.delete(uri.toString());
    }
    clear() {
        this.kayitlar.clear();
    }
}

const gosterilenMesajlar = {
    info: [],
    warning: [],
    error: []
};

let dinamikAyarlar = {};

const sahteVscode = {
    Uri: SahteUri,
    Range: SahteRange,
    Position: SahtePosition,
    Diagnostic: SahteDiagnostic,
    CompletionItem: SahteCompletionItem,
    Hover: SahteHover,
    DocumentSymbol: SahteDocumentSymbol,
    MarkdownString: SahteMarkdownString,
    DiagnosticSeverity: {
        Error: 0,
        Warning: 1,
        Information: 2,
        Hint: 3
    },
    CompletionItemKind: {
        Text: 0,
        Method: 1,
        Function: 2,
        Constructor: 3,
        Field: 4,
        Variable: 5,
        Class: 6,
        Interface: 7,
        Module: 8,
        Property: 9,
        Keyword: 13,
        Constant: 14
    },
    SymbolKind: {
        File: 0,
        Module: 1,
        Namespace: 2,
        Package: 3,
        Class: 4,
        Method: 5,
        Property: 6,
        Field: 7,
        Constructor: 8,
        Enum: 9,
        Interface: 10,
        Function: 11,
        Variable: 12,
        Constant: 13,
        String: 14,
        Number: 15,
        Boolean: 16,
        Array: 17,
        Object: 18,
        Key: 19,
        Null: 20,
        EnumMember: 21,
        Struct: 22,
        Event: 23,
        Operator: 24,
        TypeParameter: 25
    },
    languages: {
        createDiagnosticCollection: (ad) => new SahteDiagnosticCollection(ad),
        registerCompletionItemProvider: () => ({ dispose: () => {} }),
        registerHoverProvider: () => ({ dispose: () => {} }),
        registerDocumentSymbolProvider: () => ({ dispose: () => {} })
    },
    workspace: {
        workspaceFolders: [],
        textDocuments: [],
        getConfiguration: (alan) => ({
            get: (anahtar, varsayilan) => {
                const tamAd = alan + '.' + anahtar;
                if (dinamikAyarlar[tamAd] !== undefined) {
                    return dinamikAyarlar[tamAd];
                }
                return varsayilan;
            }
        }),
        onDidOpenTextDocument: () => ({ dispose: () => {} }),
        onDidChangeTextDocument: () => ({ dispose: () => {} }),
        onDidCloseTextDocument: () => ({ dispose: () => {} }),
        onDidChangeConfiguration: () => ({ dispose: () => {} })
    },
    window: {
        showInformationMessage: (m) => { gosterilenMesajlar.info.push(m); },
        showWarningMessage: (m) => { gosterilenMesajlar.warning.push(m); },
        showErrorMessage: (m) => { gosterilenMesajlar.error.push(m); }
    }
};

// vscode modülü için require kancası (hook)
const originalLoad = Module._load;
Module._load = function (request, parent, isMain) {
    if (request === 'vscode') {
        return sahteVscode;
    }
    return originalLoad.apply(this, arguments);
};

// Eklenti modülünü yükle
const { PetekIstemci, RpcFraming } = require('../extension');

// Sahte Petek Belgesi Sınıfı
class SahteMetinBelgesi {
    constructor(uriStr, metin) {
        this.uri = SahteUri.parse(uriStr);
        this.languageId = 'petek';
        this.version = 1;
        this.metin = metin;
    }
    getText() {
        return this.metin;
    }
    metinGuncelle(yeniMetin) {
        this.version++;
        this.metin = yeniMetin;
    }
}

// Zaman aşımı destekli koşul bekleme yardımcısı
function kosulBekle(fn, zamanAsimiMs = 6000, adimMs = 50) {
    const baslangic = Date.now();
    return new Promise((resolve, reject) => {
        function kontrol() {
            try {
                const sonuc = fn();
                if (sonuc) {
                    return resolve(sonuc);
                }
            } catch (e) {
                return reject(e);
            }
            if (Date.now() - baslangic > zamanAsimiMs) {
                return reject(new Error(`Zaman aşımı (${zamanAsimiMs} ms): Beklenen durum gerçekleşmedi.`));
            }
            setTimeout(kontrol, adimMs);
        }
        kontrol();
    });
}

// -------------------------------------------------------------
// Test Süiti
// -------------------------------------------------------------

async function testleriCalistir() {
    console.log("=== Petek LSP İstemci Testleri Başlatılıyor ===");

    // ---------------------------------------------------------
    // (a) Çerçeveleme Birim Testleri (RpcFraming)
    // ---------------------------------------------------------
    console.log("\n[1/3] Çerçeveleme Birim Testleri:");

    // Test a.1: Türkçe içerikli iletinin bayt uzunluğu
    {
        const turkceNesne = {
            jsonrpc: "2.0",
            method: "tanim",
            params: { ad: "şeker_sayısı", tur: "tam32", deger: "çörek_üret" }
        };
        const cerceveliBuffer = RpcFraming.cercevele(turkceNesne);
        const metinGovde = JSON.stringify(turkceNesne);
        const gercekBaytUzunlugu = Buffer.byteLength(metinGovde, 'utf8');

        // JS karakter uzunluğu (length) ile UTF-8 bayt sayısı farklı olmalı
        assert.notStrictEqual(
            metinGovde.length,
            gercekBaytUzunlugu,
            "Türkçe metin UTF-8 bayt uzunluğu ile JS dizgi uzunluğu farklı olmalıdır."
        );

        const baslik = `Content-Length: ${gercekBaytUzunlugu}\r\n\r\n`;
        assert.strictEqual(
            cerceveliBuffer.slice(0, baslik.length).toString('latin1'),
            baslik,
            "Başlık tam olarak hesaplanan UTF-8 bayt uzunluğunu içermelidir."
        );
        console.log("  ✓ Türkçe içerikli iletinin bayt uzunluğu doğrulaması başarılı.");
    }

    // Test a.2: Bölünmüş parça (chunked delivery) testi
    {
        const framing = new RpcFraming();
        const mesaj = { jsonrpc: "2.0", id: 101, method: "test_bolunmus", params: { metin: "bal_arısı" } };
        const tamBuf = RpcFraming.cercevele(mesaj);

        const parca1 = tamBuf.slice(0, 18); // Başlığın bir kısmı
        const parca2 = tamBuf.slice(18, 35); // Başlığın kalanı ve gövdenin başı
        const parca3 = tamBuf.slice(35); // Gövdenin sonu

        assert.deepStrictEqual(framing.besle(parca1), [], "İlk eksik parçada ileti dönmemeli.");
        assert.deepStrictEqual(framing.besle(parca2), [], "İkinci eksik parçada ileti dönmemeli.");

        const sonIletiler = framing.besle(parca3);
        assert.strictEqual(sonIletiler.length, 1, "Son parçayla birlikte tam ileti dönmelidir.");
        assert.deepStrictEqual(sonIletiler[0], mesaj, "Çözümlenen nesne orijinal mesajla birebir eşleşmelidir.");
        console.log("  ✓ Bölünmüş parça (3 parça halinde) işleme doğrulaması başarılı.");
    }

    // Test a.3: Birleşik parçalar (multiple messages in single chunk) testi
    {
        const framing = new RpcFraming();
        const m1 = { jsonrpc: "2.0", id: 1, method: "m1", params: { sayi: 42 } };
        const m2 = { jsonrpc: "2.0", id: 2, method: "m2", params: { mesaj: "petek" } };
        const birlesikBuf = Buffer.concat([RpcFraming.cercevele(m1), RpcFraming.cercevele(m2)]);

        const iletiler = framing.besle(birlesikBuf);
        assert.strictEqual(iletiler.length, 2, "Tek parçadan iki ayrı ileti çıkarılmalıdır.");
        assert.deepStrictEqual(iletiler[0], m1, "İlk ileti doğru çözümlenmelidir.");
        assert.deepStrictEqual(iletiler[1], m2, "İkinci ileti doğru çözümlenmelidir.");
        console.log("  ✓ Birleşik parçalardan çoklu ileti ayrıştırma başarılı.");
    }

    // ---------------------------------------------------------
    // (b) Gerçek Sunucuyla Tümleşik Test (Integration Test)
    // ---------------------------------------------------------
    console.log("\n[2/4] Gerçek Sunucuyla Tümleşik Test (python3 ana.py lsp):");

    const depoKoku = path.resolve(__dirname, '../../../');
    const anaPyYolu = path.join(depoKoku, 'ana.py');

    // Sunucu komutunu ana.py'ye yönlendir
    dinamikAyarlar['petek.sunucu.komut'] = ['python3', anaPyYolu, 'lsp'];
    dinamikAyarlar['petek.sunucu.etkin'] = true;
    dinamikAyarlar['petek.denetim'] = true;

    const istemci = new PetekIstemci({ subscriptions: [] }, sahteVscode);
    istemci.baslat();

    try {
        // Sunucunun initialize olup hazır hale gelmesini bekle
        await kosulBekle(() => istemci.sunucuHazir, 8000);
        console.log("  ✓ Sunucu başarıyla başlatıldı ve initialize tamamlandı.");

        // Yeniden başlatma tek bir sunucu başlatır ve eskisini kapatır: durdurulan eski sürecin gecikmeli 'exit'
        // olayı çökme sayılıp bir sunucu daha başlatmamalı (önceden her yeniden başlatma bir sunucuyu sahipsiz bırakıyordu)
        {
            const cp = require('child_process');
            const asilSpawn = cp.spawn;
            const baslatilanlar = [];
            cp.spawn = function (...argumanlar) {
                const s = asilSpawn.apply(this, argumanlar);
                baslatilanlar.push(s);
                return s;
            };
            const eskiSurec = istemci.altSurec;
            try {
                await istemci.yenidenBaslat();
                await kosulBekle(() => istemci.sunucuHazir, 8000);
                await new Promise((r) => setTimeout(r, 1500));  // eski 'exit' olayı + çökme yolundaki 500 ms gecikme
            } finally {
                cp.spawn = asilSpawn;
                for (const s of baslatilanlar) {
                    if (s !== istemci.altSurec && s.exitCode === null && s.signalCode === null) s.kill();
                }
            }
            assert.strictEqual(baslatilanlar.length, 1, "Yeniden başlatma tek bir sunucu başlatmalı.");
            assert.strictEqual(istemci.altSurec, baslatilanlar[0], "Güncel sunucu yeni başlatılan olmalı.");
            assert.ok(eskiSurec.exitCode !== null || eskiSurec.signalCode !== null, "Eski sunucu kapanmalı.");
            assert.strictEqual(istemci.cokmeSayisi, 0, "Durdurulan eski sunucu çökme sayılmamalı.");
            assert.ok(istemci.sunucuHazir, "Yeni sunucu hazır kalmalı.");
            console.log("  ✓ Yeniden başlatma tek sunucu başlatır, eskisi kapanır (sahipsiz sunucu kalmaz).");
        }

        // Sunucu Python kaynak dizinini bildirir; istemci Petek güncellenince yeniden başlatmak için onu izler
        assert.ok(istemci.kaynakIzleyici, "Sunucunun kaynak dizini izlenmelidir.");
        assert.strictEqual(require('fs').realpathSync(istemci.izlenenKaynakDizini), require('fs').realpathSync(depoKoku));
        console.log("  ✓ Sunucunun bildirdiği kaynak dizini (depo kökü) izleniyor.");

        // Hatalı belgeyi aç: değişken şeker_sayısı: tam32 = "a"
        const testUriStr = "file:///test_belge.bal";
        const belge = new SahteMetinBelgesi(testUriStr, 'değişken şeker_sayısı: tam32 = "a"');
        istemci.belgeAcildi(belge);

        // Tanılama gelmesini bekle
        const tanilar1 = await kosulBekle(() => {
            const list = istemci.tanilamaKoleksiyonu.get(belge.uri);
            return list && list.length > 0 ? list : false;
        }, 8000);

        assert(tanilar1.length > 0, "En az bir tanılama gelmelidir.");
        const hataTanisi = tanilar1.find(t => t.severity === sahteVscode.DiagnosticSeverity.Error);
        assert(hataTanisi, "Severity Error olan bir tanılama bulunmalıdır.");
        assert.strictEqual(hataTanisi.source, "petek denetle", "Tanılama kaynağı 'petek denetle' olmalıdır.");
        assert(
            hataTanisi.message.includes("fakat 'metin' türünde değer atıyorsun") ||
            hataTanisi.message.includes("türünde değer atıyorsun") ||
            hataTanisi.message.includes("uyuşmazlığı"),
            `Hata mesajı beklenen tür uyuşmazlığı bildirimini içermelidir: ${hataTanisi.message}`
        );
        assert.strictEqual(hataTanisi.range.start.line, 0, "Hata satırı 0 olmalıdır.");
        console.log("  ✓ Hatalı kodda doğru tanılama (Error, aralık, 'petek denetle') alındı.");

        // Belgeyi düzelt ve didChange tetikle: değişken şeker_sayısı: tam32 = 42
        belge.metinGuncelle('değişken şeker_sayısı: tam32 = 42');
        istemci.belgeDegisti(belge);

        // Tanılamaların temizlenmesini bekle (300 ms debounce + sunucu yanıtı)
        await kosulBekle(() => {
            const list = istemci.tanilamaKoleksiyonu.get(belge.uri);
            return list && list.length === 0;
        }, 8000);
        console.log("  ✓ Belge düzeltildiğinde tanılamalar temizlendi.");

        // Tamamlama (Completion) İsteği: "yazdır" yerleşiğini içermeli
        const tamamlamaSonuc = await istemci.provideCompletionItems(belge, new SahtePosition(0, 0));
        assert(tamamlamaSonuc && Array.isArray(tamamlamaSonuc), "Tamamlama geçerli bir dizi döndürmelidir.");
        const yazdirVarMi = tamamlamaSonuc.some(item => item.label === "yazdır");
        assert(yazdirVarMi, "Tamamlama önerileri arasında 'yazdır' yerleşik fonksiyonu bulunmalıdır.");
        console.log("  ✓ Tamamlama isteği 'yazdır' önerisini başarıyla getirdi.");

        // Bilgi Balonu (Hover) İsteği: 'şeker_sayısı' değişkeni veya 'değişken' kelimesi üzerinde
        const hoverSonuc = await istemci.provideHover(belge, new SahtePosition(0, 10));
        assert(hoverSonuc, "Hover bir sonuç nesnesi döndürmelidir.");
        assert(hoverSonuc.contents && hoverSonuc.contents.length > 0, "Hover içeriği boş olmamalıdır.");
        console.log("  ✓ Hover isteği başarıyla sonuç döndürdü.");

        // Belge Sembolleri (DocumentSymbol) İsteği: 'şeker_sayısı' değişkeni bulunmalı
        const sembolSonuc = await istemci.provideDocumentSymbols(belge);
        assert(sembolSonuc && Array.isArray(sembolSonuc), "Belge sembolleri bir dizi döndürmelidir.");
        const sekerSembol = sembolSonuc.find(s => s.name === "şeker_sayısı");
        assert(sekerSembol, "'şeker_sayısı' sembolü bulunmalıdır.");
        assert.strictEqual(sekerSembol.name, "şeker_sayısı");
        console.log("  ✓ DocumentSymbol isteği 'şeker_sayısı' sembolünü başarıyla getirdi.");

        // Anlamsal Renklendirme, Tanıma Git ve İmza Yardımı (SemanticTokens / Definition / SignatureHelp)
        const gelismisKod = [
            'sabit ORAN = 2',
            'işlev carp(sayi, kat = ORAN):',
            '    döndür sayi * kat',
            'yazdır(carp(5, 3))'
        ].join('\n');
        belge.metinGuncelle(gelismisKod);
        istemci.belgeDegisti(belge);

        // Debounce beklemeden doğrudan semantik token isteği: bekleyenDegisikligiGonder hemen iletmeli
        const semSonuc = await istemci.provideDocumentSemanticTokens(belge);
        assert(semSonuc && semSonuc.data && semSonuc.data.length >= 5, "SemanticTokens verisi dönmelidir.");
        assert.strictEqual(semSonuc.data.length % 5, 0, "SemanticTokens dizisi 5'in katı olmalıdır.");
        console.log("  ✓ SemanticTokens (anlamsal renklendirme) isteği başarıyla çalıştı.");

        const defSonuc = await istemci.provideDefinition(belge, new SahtePosition(3, 8));
        assert(defSonuc && defSonuc.range && defSonuc.range.start.line === 1, "carp tanımına (satır 1) gitmelidir.");
        console.log("  ✓ Definition (tanıma git) isteği 'carp' tanımını buldu.");

        const sigSonuc = await istemci.provideSignatureHelp(belge, new SahtePosition(3, 15));
        assert(sigSonuc && sigSonuc.signatures && sigSonuc.signatures.length > 0, "SignatureHelp imzası dönmelidir.");
        assert.strictEqual(sigSonuc.activeParameter, 1, "İkinci parametre aktif olmalıdır.");
        console.log("  ✓ SignatureHelp (imza yardımı) isteği aktif parametreyi doğru gösterdi.");

        // Belge Vurgulama, Başvurular ve Yeniden Adlandırma (DocumentHighlight / References / Rename)
        const hlSonuc = await istemci.provideDocumentHighlights(belge, new SahtePosition(1, 7));
        assert(Array.isArray(hlSonuc) && hlSonuc.length === 2, "carp için 2 belge vurgusu dönmelidir.");
        const refSonuc = await istemci.provideReferences(belge, new SahtePosition(3, 8), { includeDeclaration: true });
        assert(Array.isArray(refSonuc) && refSonuc.length === 2, "carp için 2 başvuru dönmelidir.");
        const prepSonuc = await istemci.prepareRename(belge, new SahtePosition(3, 8));
        assert(prepSonuc && prepSonuc.placeholder === 'carp', "prepareRename 'carp' döndürmelidir.");
        const renSonuc = await istemci.provideRenameEdits(belge, new SahtePosition(3, 8), 'carpim');
        assert(renSonuc && renSonuc.changes && renSonuc.changes[testUriStr].length === 2, "Rename 2 değişiklik üretmelidir.");
        console.log("  ✓ DocumentHighlight, References ve Rename istekleri canlı sunucuyla çalıştı.");

        // Satır İçi İpuçları (Inlay Hints) ve ayar kapatma kontrolü
        const ipucuSonuc = await istemci.provideInlayHints(belge, new SahteRange(0, 0, 10, 0));
        assert(Array.isArray(ipucuSonuc) && ipucuSonuc.some(h => h.label === 'sayi:'), "InlayHints 'sayi:' parametresini göstermelidir.");
        dinamikAyarlar['petek.satirIciIpuclari'] = false;
        const kapaliIpucu = await istemci.provideInlayHints(belge, new SahteRange(0, 0, 10, 0));
        assert.deepStrictEqual(kapaliIpucu, [], "petek.satirIciIpuclari=false iken boş dizi dönmelidir.");
        dinamikAyarlar['petek.satirIciIpuclari'] = true;
        console.log("  ✓ InlayHints (satır içi ipuçları) ve kapatma ayarı doğrulandı.");

        // Hızlı Düzeltmeler (Code Actions)
        belge.metinGuncelle('eklen(d, 1)\n');
        istemci.belgeDegisti(belge);
        const sahteTani = new SahteDiagnostic(
            new SahteRange(0, 0, 0, 5),
            "'eklen' işlevi 0.7.0 sürümünde kaldırıldı. Yerinde eklemek için 'ekle', yeni dizi için 'ekli' kullan.",
            sahteVscode.DiagnosticSeverity.Error
        );
        const eylemler = await istemci.provideCodeActions(belge, new SahteRange(0, 0, 0, 5), { diagnostics: [sahteTani] });
        assert(Array.isArray(eylemler) && eylemler.length === 2, "eklen için 2 hızlı düzeltme (ekle/ekli) dönmelidir.");
        console.log("  ✓ CodeActions (hızlı düzeltmeler) canlı sunucuyla çalıştı.");

        // Belge Biçimlendirme (Formatting)
        belge.metinGuncelle('değişken x=1  \n');
        istemci.belgeDegisti(belge);
        const bicimSonuc = await istemci.provideDocumentFormattingEdits(belge, { tabSize: 4, insertSpaces: true });
        assert(Array.isArray(bicimSonuc) && bicimSonuc.length === 1 && bicimSonuc[0].newText === 'değişken x = 1\n', "Formatting kodu temizlemelidir.");
        console.log("  ✓ Formatting (belge biçimlendirme) canlı sunucuyla çalıştı.");

        // CLI taban komutu çözümü kontrolü
        assert.deepStrictEqual(istemci.cliKomutuCoz(), ['python3', anaPyYolu]);
        console.log("  ✓ cliKomutuCoz() LSP ayarından çalıştırma komutunu doğru türetti.");

    } finally {
        await istemci.durdur();
        console.log("  ✓ Sunucu ve istemci temiz bir şekilde kapatıldı.");
    }

    // ---------------------------------------------------------
    // (c) Erken Açılan Belge Kuyruğu ve Tek didOpen Testi
    // ---------------------------------------------------------
    console.log("\n[3/4] Erken Açılan Belge Kuyruğu ve Tek didOpen Testi:");

    dinamikAyarlar['petek.sunucu.komut'] = ['python3', anaPyYolu, 'lsp'];
    dinamikAyarlar['petek.sunucu.etkin'] = true;
    dinamikAyarlar['petek.denetim'] = true;

    const kuyrukIstemci = new PetekIstemci({ subscriptions: [] }, sahteVscode);

    // Sunucu henüz başlatılmadan / hazır olmadan belgeler açılıyor
    const b1 = new SahteMetinBelgesi("file:///erken1.bal", "değişken x = 1");
    const b2 = new SahteMetinBelgesi("file:///erken2.bal", "değişken y = 2");
    const b3 = new SahteMetinBelgesi("file:///erken3.bal", "değişken z = 3");

    kuyrukIstemci.belgeAcildi(b1);
    kuyrukIstemci.belgeAcildi(b2);
    kuyrukIstemci.belgeAcildi(b3);

    // b2 üzerinde değişiklik yapılıyor
    b2.metinGuncelle("değişken y = 20");
    kuyrukIstemci.belgeDegisti(b2);

    // b3 kapatılıyor (sunucu hazır olmadan önce kapandı)
    kuyrukIstemci.belgeKapandi(b3);

    // Gönderilen bildirimleri yakalamak için bildirimGonder metodunu sarmalayalım
    const gonderilenBildirimler = [];
    const orijinalBildirimGonder = kuyrukIstemci.bildirimGonder.bind(kuyrukIstemci);
    kuyrukIstemci.bildirimGonder = function (yontem, params) {
        gonderilenBildirimler.push({ yontem, params });
        return orijinalBildirimGonder(yontem, params);
    };

    assert.strictEqual(
        gonderilenBildirimler.length,
        0,
        "Sunucu hazır olmadan önce hiçbir didOpen, didChange veya didClose gitmemelidir."
    );

    // Şimdi sunucuyu başlatalım
    kuyrukIstemci.baslat();

    try {
        // Sunucunun initialize olup hazır hale gelmesini bekle
        await kosulBekle(() => kuyrukIstemci.sunucuHazir, 8000);

        // initialize tamamlanınca bekleyen açık belgeler gönderilmeli
        const didOpenlar = gonderilenBildirimler.filter(b => b.yontem === 'textDocument/didOpen');
        const didOpenUriler = didOpenlar.map(b => b.params.textDocument.uri);

        // b1 ve b2 için TEK bir didOpen gitmeli, b3 için gitmemeli
        assert.strictEqual(didOpenlar.length, 2, "Hazır olunca tam olarak 2 didOpen gitmelidir (b1 ve b2).");
        assert(didOpenUriler.includes(b1.uri.toString()), "b1 için didOpen gitmelidir.");
        assert(didOpenUriler.includes(b2.uri.toString()), "b2 için didOpen gitmelidir.");
        assert(!didOpenUriler.includes(b3.uri.toString()), "Kapatılan b3 için didOpen gitmemelidir.");

        // Çift didOpen kontrolü: her uri yalnız bir kez geçmiş olmalı
        const tekilUriler = new Set(didOpenUriler);
        assert.strictEqual(tekilUriler.size, didOpenUriler.length, "Çift didOpen olmamalıdır.");

        // b2 içeriğinin son güncel halinin ("değişken y = 20") gönderildiğini doğrula
        const b2Open = didOpenlar.find(b => b.params.textDocument.uri === b2.uri.toString());
        assert.strictEqual(b2Open.params.textDocument.text, "değişken y = 20");

        console.log("  ✓ Erken açılan belgeler kuyrukta bekletildi ve initialize sonrası her biri için TEK didOpen gitti.");

    } finally {
        await kuyrukIstemci.durdur();
        console.log("  ✓ Kuyruk test istemcisi temiz bir şekilde kapatıldı.");
    }

    // ---------------------------------------------------------
    // (d) Sunucu Komutu Bulunamayınca Davranış Testi
    // ---------------------------------------------------------
    console.log("\n[4/4] Sunucu Komutu Bulunamayınca Davranış Testi:");

    gosterilenMesajlar.info = [];
    dinamikAyarlar['petek.sunucu.komut'] = ['gecersiz_olmayan_komut_12345'];

    const hataliIstemci = new PetekIstemci({ subscriptions: [] }, sahteVscode);
    hataliIstemci.baslat();

    // Hata olayının tetiklenmesi için kısa bekleme
    await new Promise(r => setTimeout(r, 600));

    assert.strictEqual(
        gosterilenMesajlar.info.length,
        1,
        "Sunucu bulunamadığında TEK bir bilgi iletisi gösterilmelidir."
    );
    const beklenenMesaj = "Petek dil sunucusu bulunamadı; renklendirme çalışıyor. Ayar: petek.sunucu.komut";
    assert.strictEqual(
        gosterilenMesajlar.info[0],
        beklenenMesaj,
        `Gösterilen mesaj beklenen metin olmalıdır: '${gosterilenMesajlar.info[0]}'`
    );

    await hataliIstemci.durdur();
    console.log("  ✓ Bulunamayan sunucu komutunda tek bilgi mesajı gösterildi ve çökme olmadı.");

    // ---------------------------------------------------------
    // (e) Modül bağlantıları, derlenebilirlik göstergesi, kabuk ve öğretici komutları
    // ---------------------------------------------------------
    console.log("\n[5/5] Modül Bağlantıları, Derlenebilirlik Göstergesi, Kabuk ve Öğretici:");
    {
        const fs = require('fs');
        const os = require('os');
        const { modulDosyasiBul } = require('../extension');
        const anaPy = path.join(__dirname, '..', '..', '..', 'ana.py');
        const geciciDizin = fs.mkdtempSync(path.join(os.tmpdir(), 'petek_istemci_'));
        try {
            // e.1 kullan "modül" bağlantıları (yorumlayıcının arama kuralı: ad, ad.bal, ad/ad.bal; belge klasörü ve PETEK_YOL)
            fs.writeFileSync(path.join(geciciDizin, 'araclar.bal'), 'işlev iki_kat(x)\n    döndür x * 2\n');
            fs.mkdirSync(path.join(geciciDizin, 'alt'));
            fs.writeFileSync(path.join(geciciDizin, 'alt', 'hesap.bal'), 'değişken a = 1\n');
            const kutupDizin = fs.mkdtempSync(path.join(os.tmpdir(), 'petek_yol_istemci_'));
            const paketDizin = path.join(kutupDizin, 'rastgele');
            fs.mkdirSync(paketDizin);
            const paketBal = path.join(paketDizin, 'rastgele.bal');
            fs.writeFileSync(paketBal, 'işlev sonraki()\n    döndür 1\n');
            const eskiPetekYol = process.env.PETEK_YOL;
            process.env.PETEK_YOL = kutupDizin;
            try {
                assert.strictEqual(modulDosyasiBul(geciciDizin, 'araclar'), path.join(geciciDizin, 'araclar.bal'));
                assert.strictEqual(modulDosyasiBul(geciciDizin, 'alt/hesap.bal'), path.join(geciciDizin, 'alt', 'hesap.bal'));
                assert.strictEqual(modulDosyasiBul(geciciDizin, 'rastgele'), paketBal);
                assert.strictEqual(modulDosyasiBul(geciciDizin, 'yok'), null);
                assert.strictEqual(modulDosyasiBul(geciciDizin, 'çizim'), null);
            } finally {
                if (eskiPetekYol === undefined) delete process.env.PETEK_YOL;
                else process.env.PETEK_YOL = eskiPetekYol;
                fs.rmSync(kutupDizin, { recursive: true, force: true });
            }

            sahteVscode.DocumentLink = class { constructor(range, target) { this.range = range; this.target = target; } };
            const baglantiIstemci = new PetekIstemci({ subscriptions: [] }, sahteVscode);
            const anaBelge = new SahteMetinBelgesi('file://' + path.join(geciciDizin, 'ana.bal'),
                'kullan "araclar"\n    kullan \'alt/hesap\' h olarak\nkullan "alt/hesap" olarak h2\nkullan "yok"\nkullan "çizim"\nyazdır(iki_kat(2))\n');
            anaBelge.uri.scheme = 'file';
            const baglantilar = baglantiIstemci.provideDocumentLinks(anaBelge);
            assert.strictEqual(baglantilar.length, 3, "yalnız bulunan üç modül satırı bağlantı olmalı");
            assert.deepStrictEqual([baglantilar[0].range.start, baglantilar[0].range.end],
                [{ line: 0, character: 8 }, { line: 0, character: 15 }]);
            assert.strictEqual(baglantilar[0].target.fsPath, path.join(geciciDizin, 'araclar.bal'));
            assert.strictEqual(baglantilar[1].range.start.line, 1);
            assert.strictEqual(baglantilar[1].target.fsPath, path.join(geciciDizin, 'alt', 'hesap.bal'));
            assert.strictEqual(baglantilar[2].range.start.line, 2);
            assert.strictEqual(baglantilar[2].target.fsPath, path.join(geciciDizin, 'alt', 'hesap.bal'));
            console.log('  ✓ kullan "modül" satırları dosyaya bağlantı oldu (bulunamayan ve dahili kovan atlandı).');

            // e.2 Derlenebilirlik göstergesi (gerçek sunucu: petek/derlenebilirlik)
            dinamikAyarlar['petek.sunucu.komut'] = ['python3', anaPy, 'lsp'];
            dinamikAyarlar['petek.sunucu.etkin'] = true;
            const di = new PetekIstemci({ subscriptions: [] }, sahteVscode);
            const oge = { gorunur: false, text: '', tooltip: '' };
            di.derlemeOgesi = {
                show() { oge.gorunur = true; }, hide() { oge.gorunur = false; },
                set text(v) { oge.text = v; }, set tooltip(v) { oge.tooltip = v; }
            };
            di.baslat();
            await kosulBekle(() => di.sunucuHazir, 15000);
            const belge = new SahteMetinBelgesi('file://' + path.join(geciciDizin, 'hiz.bal'),
                'değişken t = 0\n1 .. 10 arası her i için:\n    t += i\nyazdır(t)\n');
            sahteVscode.window.activeTextEditor = { document: belge };
            di.belgeAcildi(belge);
            await di.derlenebilirlikGuncelle();
            assert.strictEqual(oge.text, '$(zap) Derlenebilir');
            assert.ok(oge.gorunur);
            belge.metinGuncelle('yazdır(1)\ndeğişken s = {"a": 1, "b": küme([1])}\n');
            di.belgeDegisti(belge);
            await di.derlenebilirlikGuncelle(); // bekleyen didChange önce iletilir
            assert.strictEqual(oge.text, '$(circle-slash) Derlenemez');
            assert.ok(oge.tooltip.includes('(Satır 2)'), oge.tooltip);
            // Neden 'kullan' ile yüklenen dosyadaysa ipucu o dosyayı söyler, 'Satıra Git' onu açar; dosya düzelince gösterge de düzelir
            const kovanYolu = path.join(geciciDizin, 'kovan.bal');
            fs.writeFileSync(kovanYolu, 'işlev f(x)\n    döndür x\ndeğişken s = {"a": 1, "b": küme([1])}\n');
            belge.metinGuncelle('kullan "kovan"\nyazdır(f(1))\n');
            di.belgeDegisti(belge);
            await di.derlenebilirlikGuncelle();
            assert.strictEqual(oge.text, '$(circle-slash) Derlenemez');
            assert.ok(oge.tooltip.includes('(kovan.bal - Satır 3)'), oge.tooltip);
            const eskiMesaj = sahteVscode.window.showInformationMessage;
            const secimler = [];
            sahteVscode.window.showInformationMessage = async (m, ...secenekler) => { secimler.push(m); return secenekler[0]; };
            sahteVscode.Selection = class { constructor(sabitUc, etkinUc) { this.active = etkinUc; } };
            sahteVscode.workspace.openTextDocument = async (uri) => ({ uri });
            const kovanDuzenleyici = { revealRange() {} };
            sahteVscode.window.showTextDocument = async (b) => { kovanDuzenleyici.document = b; return kovanDuzenleyici; };
            await di.derlenebilirlikAyrinti();
            sahteVscode.window.showInformationMessage = eskiMesaj;
            assert.ok(secimler[0].includes('(kovan.bal - Satır 3). Yorumlayıcıda'), secimler[0]);
            assert.strictEqual(kovanDuzenleyici.document.uri.fsPath, kovanYolu);
            assert.strictEqual(kovanDuzenleyici.selection.active.line, 2);
            fs.writeFileSync(kovanYolu, 'işlev f(x)\n    döndür x\n');
            await di.derlenebilirlikGuncelle();
            assert.strictEqual(oge.text, '$(zap) Derlenebilir');
            sahteVscode.window.activeTextEditor = { document: { languageId: 'python', uri: SahteUri.parse('file:///x.py') } };
            await di.derlenebilirlikGuncelle();
            assert.ok(!oge.gorunur, 'Petek dışı belgede gösterge gizlenmeli');
            sahteVscode.window.activeTextEditor = { document: belge };
            dinamikAyarlar['petek.derlenebilirlikGostergesi'] = false;
            await di.derlenebilirlikGuncelle();
            assert.ok(!oge.gorunur, 'ayar kapalıyken gösterge gizlenmeli');
            delete dinamikAyarlar['petek.derlenebilirlikGostergesi'];
            await di.durdur();
            sahteVscode.window.activeTextEditor = undefined;
            console.log("  ✓ Derlenebilirlik göstergesi: derlenebilir → derlenemez (ret satırıyla, yüklenen dosyadaysa o dosyayla), petek dışı belge ve ayar kapalıyken gizli.");

            // e.3 Kabuk (REPL) kendi terminalinde CLI ile açılır
            const terminaller = [];
            sahteVscode.window.createTerminal = (secenek) => {
                const t = { secenek, gosterildi: false, show() { this.gosterildi = true; } };
                terminaller.push(t);
                return t;
            };
            di.kabukAc();
            assert.strictEqual(terminaller[0].secenek.shellPath, 'python3');
            assert.deepStrictEqual(terminaller[0].secenek.shellArgs, [anaPy]);
            assert.ok(terminaller[0].gosterildi);
            console.log("  ✓ Kabuk komutu CLI'yi kendi terminalinde başlatıyor.");

            // e.4 Öğretici: tek dosya HTML eklenti deposuna üretilir ve tarayıcıda açılır
            const acilan = [];
            sahteVscode.env = { openExternal: async (u) => { acilan.push(u); return true; } };
            const depo = path.join(geciciDizin, 'depo');
            const oi = new PetekIstemci({ subscriptions: [], globalStorageUri: SahteUri.file(depo) }, sahteVscode);
            assert.ok(await oi.ogreticiAc());
            const html = path.join(depo, 'petek-ogretici.html');
            assert.ok(fs.existsSync(html) && fs.statSync(html).size > 10000, 'öğretici HTML üretilmeli');
            assert.strictEqual(acilan[0].fsPath, html);
            dinamikAyarlar['petek.sunucu.komut'] = ['petek-olmayan-komut-xyz', 'lsp'];
            const onceki = gosterilenMesajlar.error.length;
            assert.strictEqual(await oi.ogreticiAc(), false);
            assert.ok(gosterilenMesajlar.error.slice(onceki).some((m) => m.includes('petek.sunucu.komut')));
            console.log("  ✓ Öğretici HTML üretilip tarayıcıda açılıyor; komut yoksa açık hata.");
        } finally {
            fs.rmSync(geciciDizin, { recursive: true, force: true });
        }
    }

    // ---------------------------------------------------------
    // (f) Sunucu kaynağı değişince kendiliğinden yeniden başlatma
    // ---------------------------------------------------------
    console.log("\n[6/6] Sunucu Kaynağı Değişince Kendiliğinden Yeniden Başlatma:");
    {
        const fs = require('fs');
        const os = require('os');
        const bekle = (ms) => new Promise((r) => setTimeout(r, ms));
        const dizin = fs.mkdtempSync(path.join(os.tmpdir(), 'petek_kaynak_'));
        const ki = new PetekIstemci({ subscriptions: [] }, sahteVscode);
        const gunluk = [];
        ki.gunlukYaz = (satir) => gunluk.push(satir);
        let yenidenBaslatma = 0;
        ki.yenidenBaslat = () => { yenidenBaslatma++; };
        ki.kaynakBeklemeMs = 50;
        try {
            ki.kaynakIzle(dizin);
            const ilkIzleyici = ki.kaynakIzleyici;
            assert.ok(ilkIzleyici, "dizin izlenmeli");
            ki.kaynakIzle(dizin);  // her sunucu başlangıcında yeniden kurulur, eskisi kapanır
            assert.ok(ki.kaynakIzleyici && ki.kaynakIzleyici !== ilkIzleyici, "izleyici yeniden kurulmalı");

            // .py olmayan, gizli ve derlenmiş dosyalar sunucuyu yeniden başlatmaz
            fs.writeFileSync(path.join(dizin, 'notlar.txt'), 'x');
            fs.writeFileSync(path.join(dizin, '.gecici.py'), 'x');
            fs.writeFileSync(path.join(dizin, 'lsp.cpython-313.pyc'), 'x');
            await bekle(300);
            assert.strictEqual(yenidenBaslatma, 0, "yalnız .py değişikliği yeniden başlatmalı");

            // Art arda değişen .py dosyaları tek yeniden başlatmaya iner
            fs.writeFileSync(path.join(dizin, 'lsp.py'), 'x = 1\n');
            fs.writeFileSync(path.join(dizin, 'ayristirici.py'), 'y = 2\n');
            await kosulBekle(() => yenidenBaslatma > 0, 3000);
            await bekle(300);
            assert.strictEqual(yenidenBaslatma, 1, "toplu değişiklik tek yeniden başlatma olmalı");
            assert.ok(gunluk.some((s) => s.includes('Petek kaynağı değişti')), gunluk.join('\n'));

            // Beklerken sunucu yeniden başlayıp izleyiciyi yenilese de bekleyen yeniden başlatma kaybolmaz
            ki.kaynakDegisti('lsp.py');
            ki.kaynakIzle(dizin);
            await kosulBekle(() => yenidenBaslatma === 2, 3000);

            // Dizin silinip yeniden oluşturulunca (pip ile yeniden kurulum) yeni izleyici yeni dizini izler
            fs.rmSync(dizin, { recursive: true, force: true });
            fs.mkdirSync(dizin);
            ki.kaynakIzle(dizin);
            await bekle(300);  // eski dizinin silinme olayları (geldiyse) sönsün
            const silinmedenSonra = yenidenBaslatma;
            fs.writeFileSync(path.join(dizin, 'lsp.py'), 'x = 2\n');
            await kosulBekle(() => yenidenBaslatma === silinmedenSonra + 1, 3000);
            await bekle(200);
            const sonSayi = yenidenBaslatma;

            // İzleme bırakılınca değişiklik bir şey başlatmaz
            ki.kaynakIzlemeyiBirak();
            assert.strictEqual(ki.kaynakIzleyici, null);
            fs.writeFileSync(path.join(dizin, 'lsp.py'), 'x = 3\n');
            await bekle(300);
            assert.strictEqual(yenidenBaslatma, sonSayi, "izleme bırakıldıktan sonra yeniden başlatma olmamalı");

            // İzlenemeyen dizin çökme değil günlük satırı
            ki.kaynakIzle(path.join(dizin, 'olmayan'));
            assert.strictEqual(ki.kaynakIzleyici, null);
            assert.ok(gunluk.some((s) => s.includes('izlenemiyor')), gunluk.join('\n'));
            ki.kaynakIzle(null);
            assert.strictEqual(ki.kaynakIzleyici, null);
            console.log("  ✓ Yalnız .py değişikliği, toplu değişiklikte tek kez yeniden başlatıyor; izleyici her başlangıçta yenileniyor"
                + " (bekleyen yeniden başlatma korunuyor, yeniden oluşturulan dizin izleniyor); izleme bırakılınca duruyor.");
        } finally {
            ki.kaynakIzlemeyiBirak();
            fs.rmSync(dizin, { recursive: true, force: true });
        }
    }

    // ---------------------------------------------------------
    // (g) Geç açılan sunucu: el sıkışma 2 saniyelik istek süresine bağlı değildir
    // ---------------------------------------------------------
    console.log("\n[7/7] Geç Açılan Sunucu:");
    {
        // stdin'den gelen ilk iletiye (initialize, id: 1) verilen süre sonra yanıt veren küçük sunucu; süre yoksa susar
        const sunucu = (gecikmeMs) => [process.execPath, '-e', `
            const govde = JSON.stringify({ jsonrpc: '2.0', id: 1, result: { capabilities: {} } });
            process.stdin.resume();
            process.stdin.once('data', () => {
                if (${gecikmeMs} > 0) setTimeout(() => process.stdout.write(
                    'Content-Length: ' + Buffer.byteLength(govde) + '\\r\\n\\r\\n' + govde), ${gecikmeMs});
            });
        `];
        const gi = new PetekIstemci({ subscriptions: [] }, sahteVscode);
        const gunluk = [];
        gi.gunlukYaz = (satir) => gunluk.push(satir);
        try {
            dinamikAyarlar['petek.sunucu.komut'] = sunucu(2600);
            const baslangic = Date.now();
            gi.baslat();
            await kosulBekle(() => gi.sunucuHazir, 20000);
            assert.ok(Date.now() - baslangic >= 2500, "sunucu yanıt vermeden hazır sayılmamalı");
            assert.ok(!gunluk.some((s) => s.includes('El sıkışma hatası')), gunluk.join('\n'));
            console.log("  ✓ 2 saniyeden geç yanıt veren sunucu beklendi ve hazır oldu.");
            await gi.durdur();

            // Hiç yanıt vermeyen sunucu durdurulunca bekleyen el sıkışma da biter
            dinamikAyarlar['petek.sunucu.komut'] = sunucu(0);
            gi.baslat();
            assert.strictEqual(gi.bekleyenIstekler.size, 1);
            await gi.durdur();
            assert.strictEqual(gi.sunucuHazir, false);
            assert.strictEqual(gi.bekleyenIstekler.size, 0, "durdurulan sunucunun bekleyen isteği kalmamalı");
            console.log("  ✓ Yanıt vermeyen sunucu durdurulunca bekleyen istek bırakılmadı.");
        } finally {
            await gi.durdur();
        }
    }

    console.log("\n🎉 TÜM TESTLER BAŞARIYLA TAMAMLANDI (7/7)!");
}

testleriCalistir().then(() => {
    process.exit(0);
}).catch((err) => {
    console.error("\n❌ TEST BAŞARISIZ OLDU:", err);
    process.exit(1);
});
