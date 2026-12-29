/**
 * Petek Programlama Dili - VS Code Dil Sunucusu (LSP) İstemcisi
 * Sıfır bağımlılıklı, hafif JSON-RPC 2.0 stdio istemcisi.
 * Özellikler: Tanılama, Tamamlama, Hover, Belge Sembolleri, Tanıma Git,
 * İmza Yardımı, Anlamsal Renklendirme (Semantic Tokens), Belge Vurgulama,
 * Tüm Başvurular, Yeniden Adlandırma, Hızlı Düzeltmeler, Satır İçi İpuçları,
 * Belge Biçimlendirme ve Çalıştırma/Derleme komutları.
 */

const vscode = require('vscode');
const child_process = require('child_process');
const fs = require('fs');
const os = require('os');
const path = require('path');
const { surecHatasiMetni } = require('./sinav');

const SEMANTIK_TURLER = [
    'namespace',
    'class',
    'function',
    'method',
    'property',
    'parameter',
    'variable',
    'type'
];

const SEMANTIK_NITELEYICILER = [
    'declaration',
    'readonly',
    'defaultLibrary'
];

function kabukKacir(metin) {
    const s = String(metin);
    if (/^[a-zA-Z0-9_./:@+=,-]+$/.test(s)) {
        return s;
    }
    return "'" + s.replace(/'/g, "'\\''") + "'";
}

/**
 * JSON-RPC 2.0 İletileri için Bayt Düzeyinde Çerçeveleyici (Content-Length Framing)
 * Türkçe karakterler UTF-8'de çoklu bayt kapladığından bayt uzunluğu temel alınır.
 */
class RpcFraming {
    constructor() {
        this.tampon = Buffer.alloc(0);
    }

    /**
     * Gelen bayt parçasını biriktirir ve tamamlanmış JSON-RPC nesnelerini döndürür.
     * @param {Buffer} parca
     * @returns {Array<Object>}
     */
    besle(parca) {
        this.tampon = Buffer.concat([this.tampon, parca]);
        const iletiler = [];

        while (true) {
            // Başlık ile gövdeyi ayıran çift satır sonunu ara (\r\n\r\n veya toleranslı \n\n)
            let ayiriciIdx = this.tampon.indexOf('\r\n\r\n');
            let ayiriciUzunluk = 4;
            if (ayiriciIdx === -1) {
                ayiriciIdx = this.tampon.indexOf('\n\n');
                ayiriciUzunluk = 2;
            }

            if (ayiriciIdx === -1) {
                break;
            }

            const baslikMetni = this.tampon.slice(0, ayiriciIdx).toString('latin1');
            let uzunluk = null;
            const satirlar = baslikMetni.split(/\r?\n/);
            for (const satir of satirlar) {
                const ikiNokta = satir.indexOf(':');
                if (ikiNokta !== -1) {
                    const anahtar = satir.slice(0, ikiNokta).trim().toLowerCase();
                    const deger = satir.slice(ikiNokta + 1).trim();
                    if (anahtar === 'content-length') {
                        uzunluk = parseInt(deger, 10);
                    }
                }
            }

            if (uzunluk === null || isNaN(uzunluk)) {
                this.tampon = this.tampon.slice(ayiriciIdx + ayiriciUzunluk);
                continue;
            }

            const govdeBaslangic = ayiriciIdx + ayiriciUzunluk;
            const govdeBitis = govdeBaslangic + uzunluk;

            if (this.tampon.length < govdeBitis) {
                break;
            }

            const govdeBaytlari = this.tampon.slice(govdeBaslangic, govdeBitis);
            this.tampon = this.tampon.slice(govdeBitis);

            try {
                const govdeMetni = govdeBaytlari.toString('utf8');
                const nesne = JSON.parse(govdeMetni);
                iletiler.push(nesne);
            } catch (hata) {
                // JSON ayrıştırma hatasını yut ve devam et
            }
        }

        return iletiler;
    }

    /**
     * Bir JSON-RPC nesnesini Content-Length başlıklı Buffer'a dönüştürür.
     * @param {Object} nesne
     * @returns {Buffer}
     */
    static cercevele(nesne) {
        const govdeMetni = JSON.stringify(nesne);
        const baytUzunlugu = Buffer.byteLength(govdeMetni, 'utf8');
        const baslik = `Content-Length: ${baytUzunlugu}\r\n\r\n`;
        return Buffer.concat([
            Buffer.from(baslik, 'latin1'),
            Buffer.from(govdeMetni, 'utf8')
        ]);
    }
}

// kullan "modül" / kullan 'modül' m olarak (veya eski 'olarak m'): modül adı tırnak içinde
// Defter gözleri (vscode-notebook-cell) dil sunucusuna gönderilmez: her göz tek başına denetlenseydi önceki gözlerde
// tanımlanan adlar "tanımsız" görünürdü. Gözlerde TextMate renklendirmesi çalışır.
function lspBelgesiMi(belge) {
    return !!belge && belge.languageId === 'petek' && !(belge.uri && belge.uri.scheme === 'vscode-notebook-cell');
}

const KULLAN_DESENI = /^([ \t]*kullan[ \t]+)(["'])([^"'\r\n]+)\2/u;

/**
 * 'kullan' hedefini yorumlayıcının kuralıyla (calisma.modul_yolu_coz) belgenin klasöründe ve PETEK_YOL içinde arar:
 * önce adın kendisi, sonra '.bal' ekli hali, sonra '<ad>/<son>.bal' paket girişi. Dahili 'cizim'/'çizim' kovanı ve
 * bulunamayan modül için null.
 */
function modulDosyasiBul(dizin, hedef) {
    const ad = String(hedef || '').trim();
    if (!ad || ad === 'cizim' || ad === 'çizim') return null;

    const adaylar = (taban) => {
        const temel = taban ? path.join(taban, ad) : ad;
        const liste = [temel];
        if (!ad.endsWith('.bal')) {
            liste.push(temel + '.bal');
            const son = path.basename(ad.replace(/[/\\]+$/, ''));
            if (son) liste.push(path.join(temel, son + '.bal'));
        }
        return liste;
    };

    const arananlar = [];
    if (path.isAbsolute(ad)) {
        arananlar.push(...adaylar(''));
    } else {
        if (dizin) arananlar.push(...adaylar(dizin));
        const petekYol = process.env.PETEK_YOL || '';
        if (petekYol) {
            for (const p of petekYol.split(path.delimiter)) {
                const temiz = p.trim();
                if (temiz) arananlar.push(...adaylar(temiz));
            }
        }
    }

    for (const aday of arananlar) {
        try {
            if (fs.statSync(aday).isFile()) return aday;
        } catch (e) { /* yok */ }
    }
    return null;
}

/**
 * Petek Dil Sunucusu İstemcisi
 */
class PetekIstemci {
    constructor(context, vscodeApi) {
        this.context = context;
        this.vscode = vscodeApi || vscode;
        this.altSurec = null;
        this.framing = new RpcFraming();
        this.istekSayaci = 0;
        this.bekleyenIstekler = new Map(); // id -> { resolve, reject, zamanlayici }
        this.degisiklikZamanlayicilari = new Map(); // uri -> { timer, belge }
        this.tanilamaKoleksiyonu = this.vscode.languages.createDiagnosticCollection('petek');
        this.cokmeSayisi = 0;
        this.enCokCokme = 3;
        this.bilgiVerildi = false;
        this.istemliKapatildi = false;
        this.sunucuHazir = false;
        this.bekleyenBelgeler = new Map(); // uriStr -> belge
        this.abonelikler = [];
        this.terminal = null;
        this.ciktiKanali = (this.vscode.window && typeof this.vscode.window.createOutputChannel === 'function')
            ? this.vscode.window.createOutputChannel('Petek Dil Sunucusu')
            : null;
        this.durumOgeli = null;
        this.derlemeOgesi = null;              // derlenebilirlik göstergesi (petek/derlenebilirlik)
        this.derlenebilirlikSonuclari = new Map(); // uri -> son sonuç
        this.derlenebilirlikZamanlayici = null;
        this.kaynakIzleyici = null;            // sunucunun Python kaynak dizini (Petek güncellenince yeniden başlat)
        this.izlenenKaynakDizini = null;
        this.kaynakZamanlayici = null;
        this.kaynakBeklemeMs = 1000;           // son değişiklikten sonra bekleme: toplu değişiklik tek yeniden başlatma
        if (this.vscode.window && typeof this.vscode.window.createStatusBarItem === 'function') {
            const hiza = (this.vscode.StatusBarAlignment && this.vscode.StatusBarAlignment.Right) || 2;
            this.durumOgeli = this.vscode.window.createStatusBarItem(hiza, 100);
            this.durumOgeli.command = 'petek.sunucuYenidenBaslat';
            this.durumGuncelle('Başlatılıyor...', 'Petek dil sunucusu başlatılıyor (yeniden başlatmak için tıkla)');
            this.durumOgeli.show();
            this.derlemeOgesi = this.vscode.window.createStatusBarItem(hiza, 99);
            this.derlemeOgesi.command = 'petek.derlenebilirlikAyrinti';
        }
    }

    gunlukYaz(satir) {
        if (this.ciktiKanali && typeof this.ciktiKanali.appendLine === 'function') {
            this.ciktiKanali.appendLine(satir);
        }
    }

    durumGuncelle(durum, ipucu) {
        if (!this.durumOgeli) return;
        this.durumOgeli.text = `$(sparkle) Petek: ${durum}`;
        if (ipucu) {
            this.durumOgeli.tooltip = ipucu;
        }
    }

    /**
     * Sunucu sürecini başlatır ve olayları dinlemeye başlar.
     */
    baslat() {
        const yapilandirma = this.vscode.workspace.getConfiguration('petek');
        const etkin = yapilandirma.get('sunucu.etkin', true);
        if (!etkin) {
            this.durumGuncelle('Kapalı', 'Petek dil sunucusu devre dışı (petek.sunucu.etkin)');
            return;
        }

        const komutAyari = yapilandirma.get('sunucu.komut', ['petek', 'lsp']);
        const komutDizisi = Array.isArray(komutAyari) && komutAyari.length > 0 ? komutAyari : ['petek', 'lsp'];
        const komut = komutDizisi[0];
        const argumanlar = komutDizisi.slice(1);

        this.istemliKapatildi = false;
        this.framing = new RpcFraming();
        this.durumGuncelle('Başlatılıyor...', `Komut: ${komutDizisi.join(' ')}`);
        this.gunlukYaz(`[Petek LSP] Başlatılıyor: ${komutDizisi.join(' ')}`);

        let surec;
        try {
            surec = child_process.spawn(komut, argumanlar, {
                stdio: ['pipe', 'pipe', 'pipe']
            });
        } catch (hata) {
            this.bulunamadiBildir();
            return;
        }
        this.altSurec = surec;

        // Olaylar yalnız güncel süreç için işlenir: yeniden başlatmada durdurulan eski sürecin gecikmeli 'exit'
        // olayı çökme sayılıp yeni sunucuyu sahipsiz bırakarak bir sunucu daha başlatmasın.
        surec.on('error', (hata) => {
            if (surec !== this.altSurec) return;
            this.gunlukYaz(`[Petek LSP] Başlatma hatası: ${surecHatasiMetni(hata)}`);
            this.bulunamadiBildir();
        });

        surec.stdout.on('data', (parca) => {
            if (surec !== this.altSurec) return;
            const iletiler = this.framing.besle(parca);
            for (const ileti of iletiler) {
                this.iletiyiIsle(ileti);
            }
        });

        surec.stderr.on('data', (parca) => {
            const metin = parca.toString('utf8').trim();
            if (metin) {
                this.gunlukYaz(`[Petek LSP stderr] ${metin}`);
            }
        });

        surec.on('exit', (kod, sinyal) => {
            this.gunlukYaz(`[Petek LSP] Süreç sonlandı (kod=${kod}, sinyal=${sinyal})`);
            if (surec !== this.altSurec) return;
            this.surecCikisIsle();
        });

        // LSP El Sıkışması: initialize -> initialized
        let kokUri = null;
        if (this.vscode.workspace.workspaceFolders && this.vscode.workspace.workspaceFolders.length > 0) {
            kokUri = this.vscode.workspace.workspaceFolders[0].uri.toString();
        }

        // Yavaş ya da yoğun bir makinede sunucunun açılması saniyeler sürebilir: el sıkışma süresiz bekler.
        // Süreç kapanırsa ya da sunucu durdurulursa bekleyen istek reddedilir.
        const denetim = yapilandirma.get('denetim', true);
        this.istekGonder('initialize', {
            rootUri: kokUri,
            capabilities: {},
            initializationOptions: { denetim: denetim }
        }, 0).then((sonuc) => {
            this.sunucuHazir = true;
            this.cokmeSayisi = 0;
            this.bildirimGonder('initialized', {});
            this.acikBelgeleriEsle();
            this.derlenebilirlikGuncelle();
            this.durumGuncelle('Hazır', 'Petek dil sunucusu etkin (yeniden başlatmak için tıkla)');
            this.gunlukYaz('[Petek LSP] Hazır.');
            const deneysel = sonuc && sonuc.capabilities && sonuc.capabilities.experimental;
            this.kaynakIzle(deneysel ? deneysel.petekKaynakDizini : null);
        }).catch((hata) => {
            this.gunlukYaz(`[Petek LSP] El sıkışma hatası: ${hata && hata.message ? hata.message : hata}`);
        });
    }

    /**
     * Sunucunun initialize yanıtında bildirdiği Python kaynak dizinini izler. Oradaki bir .py dosyası
     * değişince (depoda geliştirme, git pull, pipx upgrade) dil sunucusu kendiliğinden yeniden başlar:
     * eski süreç eski ayrıştırıcıyla çalışıp geçerli koda yanlış hata çizmesin. İzleyici yeniden başlatmalar
     * boyunca açık kalır; kaynak bozukken çöken sunucu, kaynak düzeltilince yeniden ayağa kalkar.
     * Her sunucu başlangıcında yeniden kurulur: dizin silinip yeniden oluşturulduysa (ör. pip ile yeniden
     * kurulum) eski izleyici artık olay almaz. Bekleyen yeniden başlatma korunur.
     */
    kaynakIzle(dizin) {
        if (typeof dizin !== 'string' || !dizin) return;
        this.izleyiciyiKapat();
        let izleyici;
        try {
            izleyici = fs.watch(dizin, (olay, dosyaAdi) => this.kaynakDegisti(dosyaAdi));
        } catch (hata) {
            this.gunlukYaz(`[Petek LSP] Sunucu kaynağı izlenemiyor (${dizin}): ${hata && hata.message ? hata.message : hata}`);
            return;
        }
        izleyici.on('error', () => {
            if (this.kaynakIzleyici === izleyici) this.izleyiciyiKapat();
        });
        if (typeof izleyici.unref === 'function') izleyici.unref();
        this.kaynakIzleyici = izleyici;
        this.izlenenKaynakDizini = dizin;
    }

    /**
     * İzlenen dizinde bir dosya değişti. Yalnız .py dosyaları sayılır (__pycache__ alt dizindir, editörlerin
     * geçici dosyaları başka uzantılıdır). Son değişiklikten kaynakBeklemeMs sonra bir kez yeniden başlatır.
     */
    kaynakDegisti(dosyaAdi) {
        const ad = dosyaAdi ? String(dosyaAdi) : '';
        if (!ad.endsWith('.py') || ad.startsWith('.')) return;
        if (this.kaynakZamanlayici) clearTimeout(this.kaynakZamanlayici);
        this.kaynakZamanlayici = setTimeout(() => {
            this.kaynakZamanlayici = null;
            this.gunlukYaz(`[Petek LSP] Petek kaynağı değişti (${ad}); dil sunucusu yeniden başlatılıyor.`);
            this.yenidenBaslat();
        }, this.kaynakBeklemeMs);
    }

    izleyiciyiKapat() {
        if (this.kaynakIzleyici) {
            try {
                this.kaynakIzleyici.close();
            } catch (e) {}
            this.kaynakIzleyici = null;
        }
        this.izlenenKaynakDizini = null;
    }

    /** İzlemeyi tümüyle bırakır (eklenti kapanırken): izleyici ve bekleyen yeniden başlatma. */
    kaynakIzlemeyiBirak() {
        if (this.kaynakZamanlayici) {
            clearTimeout(this.kaynakZamanlayici);
            this.kaynakZamanlayici = null;
        }
        this.izleyiciyiKapat();
    }

    /**
     * Sunucu komutu bulunamazsa tek bir bilgi iletisi gösterir.
     */
    bulunamadiBildir() {
        this.durumGuncelle('Renklendirme', 'Petek dil sunucusu bulunamadı; ayar: petek.sunucu.komut');
        if (!this.bilgiVerildi) {
            this.bilgiVerildi = true;
            this.vscode.window.showInformationMessage(
                "Petek dil sunucusu bulunamadı; renklendirme çalışıyor. Ayar: petek.sunucu.komut"
            );
        }
    }

    /**
     * Sunucu beklenmedik şekilde sonlandığında yeniden başlatma kontrolü.
     */
    surecCikisIsle() {
        this.sunucuHazir = false;
        this.bekleyenBelgeler.clear();
        this.altSurec = null;
        this.bekleyenIstekleriReddet("Sunucu süreci kapandı");

        if (this.istemliKapatildi) {
            return;
        }

        if (this.cokmeSayisi < this.enCokCokme) {
            this.cokmeSayisi++;
            setTimeout(() => {
                if (!this.istemliKapatildi) {
                    this.baslat();
                }
            }, 500);
        } else {
            this.durumGuncelle('Durduruldu', 'Petek dil sunucusu çöktü; yeniden başlatmak için tıkla');
            this.vscode.window.showWarningMessage("Petek dil sunucusu art arda çöktüğü için durduruldu.");
        }
    }

    /** Kapanan ya da durdurulan sunucudan artık yanıt gelmeyecek istekleri bitirir. */
    bekleyenIstekleriReddet(neden) {
        for (const istek of this.bekleyenIstekler.values()) {
            clearTimeout(istek.zamanlayici);
            istek.reject(new Error(neden));
        }
        this.bekleyenIstekler.clear();
    }

    /**
     * JSON-RPC isteği gönderir ve yanıt için Promise döndürür (2 sn zaman aşımı; 0: süresiz bekler).
     */
    istekGonder(yontem, parametreler, zamanAsimiMs = 2000) {
        if (!this.altSurec || !this.altSurec.stdin.writable) {
            return Promise.reject(new Error("Sunucu aktif değil"));
        }

        const istekId = ++this.istekSayaci;
        const ileti = {
            jsonrpc: "2.0",
            id: istekId,
            method: yontem,
            params: parametreler
        };

        return new Promise((resolve, reject) => {
            const zamanlayici = zamanAsimiMs > 0 ? setTimeout(() => {
                if (this.bekleyenIstekler.has(istekId)) {
                    this.bekleyenIstekler.delete(istekId);
                    reject(new Error(`İstek zaman aşımına uğradı: ${yontem}`));
                }
            }, zamanAsimiMs) : null;

            this.bekleyenIstekler.set(istekId, { resolve, reject, zamanlayici });
            try {
                this.altSurec.stdin.write(RpcFraming.cercevele(ileti));
            } catch (hata) {
                clearTimeout(zamanlayici);
                this.bekleyenIstekler.delete(istekId);
                reject(hata);
            }
        });
    }

    /**
     * JSON-RPC bildirimi gönderir (yanıt beklenmez).
     */
    bildirimGonder(yontem, parametreler) {
        if (!this.altSurec || !this.altSurec.stdin.writable) {
            return;
        }
        const ileti = {
            jsonrpc: "2.0",
            method: yontem,
            params: parametreler
        };
        try {
            this.altSurec.stdin.write(RpcFraming.cercevele(ileti));
        } catch (hata) {
            // Yazma hatasında sessiz kal
        }
    }

    /**
     * Gelen JSON-RPC yanıt ve bildirimlerini işler.
     */
    iletiyiIsle(ileti) {
        if (!ileti || typeof ileti !== 'object') {
            return;
        }

        if (ileti.id !== undefined && this.bekleyenIstekler.has(ileti.id)) {
            const { resolve, reject, zamanlayici } = this.bekleyenIstekler.get(ileti.id);
            clearTimeout(zamanlayici);
            this.bekleyenIstekler.delete(ileti.id);
            if (ileti.error) {
                reject(ileti.error);
            } else {
                resolve(ileti.result);
            }
            return;
        }

        if (ileti.method === 'textDocument/publishDiagnostics' && ileti.params) {
            this.tanilamalariGuncelle(ileti.params);
        }
    }

    /**
     * Sunucudan gelen tanılamaları VS Code tanı koleksiyonuna aktarır.
     */
    tanilamalariGuncelle(params) {
        const uriStr = params.uri;
        if (!uriStr) return;
        const uri = this.vscode.Uri.parse(uriStr);
        const tanilar = (params.diagnostics || []).map(t => {
            const baslangic = t.range ? t.range.start : { line: 0, character: 0 };
            const bitis = t.range ? t.range.end : { line: 0, character: 0 };
            const aralik = new this.vscode.Range(
                baslangic.line,
                baslangic.character,
                bitis.line,
                bitis.character
            );

            let derece = this.vscode.DiagnosticSeverity.Error;
            if (t.severity === 2) {
                derece = this.vscode.DiagnosticSeverity.Warning;
            } else if (t.severity === 3) {
                derece = this.vscode.DiagnosticSeverity.Information;
            } else if (t.severity === 4) {
                derece = this.vscode.DiagnosticSeverity.Hint;
            }

            const tani = new this.vscode.Diagnostic(aralik, t.message, derece);
            if (t.source) {
                tani.source = t.source;
            }
            if (t.code !== undefined) {
                tani.code = t.code;
            }
            return tani;
        });

        this.tanilamaKoleksiyonu.set(uri, tanilar);
    }

    /**
     * VS Code'da açık olan tüm Petek belgelerini sunucuya bildirir.
     */
    acikBelgeleriEsle() {
        const gonderilecekler = new Map(this.bekleyenBelgeler);
        this.bekleyenBelgeler.clear();
        const belgeler = this.vscode.workspace.textDocuments || [];
        for (const belge of belgeler) {
            if (lspBelgesiMi(belge)) {
                gonderilecekler.set(belge.uri.toString(), belge);
            }
        }
        for (const belge of gonderilecekler.values()) {
            this.belgeAcildi(belge);
        }
    }

    belgeAcildi(belge) {
        if (!lspBelgesiMi(belge)) return;
        if (!this.sunucuHazir) {
            this.bekleyenBelgeler.set(belge.uri.toString(), belge);
            return;
        }
        this.bildirimGonder('textDocument/didOpen', {
            textDocument: {
                uri: belge.uri.toString(),
                languageId: 'petek',
                version: belge.version,
                text: belge.getText()
            }
        });
    }

    /**
     * Debounce kuyruğunda bekleyen didChange varsa tamamlama/imza/hover isteğinden önce hemen iletir.
     */
    bekleyenDegisikligiGonder(belge) {
        if (!belge || !this.sunucuHazir) return;
        const uriStr = belge.uri.toString();
        const kayit = this.degisiklikZamanlayicilari.get(uriStr);
        if (!kayit) return;
        clearTimeout(kayit.timer);
        this.degisiklikZamanlayicilari.delete(uriStr);
        this.bildirimGonder('textDocument/didChange', {
            textDocument: {
                uri: uriStr,
                version: belge.version
            },
            contentChanges: [
                { text: belge.getText() }
            ]
        });
    }

    belgeDegisti(belge) {
        if (!lspBelgesiMi(belge)) return;
        const uriStr = belge.uri.toString();
        if (!this.sunucuHazir) {
            if (this.bekleyenBelgeler.has(uriStr)) {
                this.bekleyenBelgeler.set(uriStr, belge);
            }
            return;
        }

        if (this.degisiklikZamanlayicilari.has(uriStr)) {
            clearTimeout(this.degisiklikZamanlayicilari.get(uriStr).timer);
        }

        const timer = setTimeout(() => {
            this.degisiklikZamanlayicilari.delete(uriStr);
            this.bildirimGonder('textDocument/didChange', {
                textDocument: {
                    uri: uriStr,
                    version: belge.version
                },
                contentChanges: [
                    { text: belge.getText() }
                ]
            });
        }, 300);

        this.degisiklikZamanlayicilari.set(uriStr, { timer, belge });
        this.derlenebilirlikPlanla(belge, 1500);
    }

    // -------------------------------------------------------------
    // Derlenebilirlik göstergesi: etkin belge 'petek derle' ile yerel koda derlenebilir mi?
    // -------------------------------------------------------------
    etkinBelge() {
        const editor = this.vscode.window && this.vscode.window.activeTextEditor;
        return editor && editor.document ? editor.document : null;
    }

    derlenebilirlikPlanla(belge, gecikmeMs) {
        if (!this.derlemeOgesi) return;
        if (this.derlenebilirlikZamanlayici) clearTimeout(this.derlenebilirlikZamanlayici);
        this.derlenebilirlikZamanlayici = setTimeout(() => {
            this.derlenebilirlikZamanlayici = null;
            this.derlenebilirlikGuncelle(belge);
        }, gecikmeMs);
    }

    async derlenebilirlikGuncelle(belge) {
        if (!this.derlemeOgesi) return;
        const etkin = this.etkinBelge();
        const ayar = this.vscode.workspace.getConfiguration('petek').get('derlenebilirlikGostergesi', true);
        if (!ayar || !lspBelgesiMi(etkin) || !this.sunucuHazir) {
            this.derlemeOgesi.hide();
            return;
        }
        if (belge && belge.uri.toString() !== etkin.uri.toString()) return; // arka plandaki belge
        const uriStr = etkin.uri.toString();
        this.bekleyenDegisikligiGonder(etkin);
        let sonuc;
        try {
            sonuc = await this.istekGonder('petek/derlenebilirlik', { textDocument: { uri: uriStr } }, 10000);
        } catch (hata) {
            this.derlemeOgesi.hide(); // eski sunucu bu isteği bilmiyor olabilir
            return;
        }
        const simdiki = this.etkinBelge();
        if (!simdiki || simdiki.uri.toString() !== uriStr) return;
        this.derlenebilirlikSonuclari.set(uriStr, sonuc);
        this.derlemeOgesiniGoster(sonuc);
    }

    /** Derlenemezliğin yeri: ' (Satır 4)'; neden 'kullan' ile yüklenen dosyadaysa ' (araclar.bal - Satır 4)'. */
    derlenemezlikYeri(sonuc) {
        if (!sonuc.satir) return '';
        return ` (${sonuc.dosya ? `${path.basename(sonuc.dosya)} - ` : ''}Satır ${sonuc.satir})`;
    }

    derlemeOgesiniGoster(sonuc) {
        const oge = this.derlemeOgesi;
        const durum = sonuc && sonuc.durum;
        if (durum === 'derlenebilir') {
            oge.text = '$(zap) Derlenebilir';
            oge.tooltip = "Bu program 'petek derle' ile yerel koda derlenebilir (tıkla: derle).";
        } else if (durum === 'derlenemez') {
            oge.text = '$(circle-slash) Derlenemez';
            oge.tooltip = `Henüz derlenemiyor: ${sonuc.neden}${this.derlenemezlikYeri(sonuc)}\nProgram yorumlayıcıda çalışır (tıkla: ayrıntı).`;
        } else if (durum === 'sistem') {
            oge.text = '$(zap) Sistem kipi';
            oge.tooltip = sonuc.neden || 'Sistem kipi dosyası.';
        } else {
            oge.hide(); // sözdizimi hatası (tanılarda görünür), atlandı, bilinmiyor
            return;
        }
        oge.show();
    }

    async derlenebilirlikAyrinti() {
        const belge = this.etkinBelge();
        if (!belge) return;
        const sonuc = this.derlenebilirlikSonuclari.get(belge.uri.toString());
        if (!sonuc) return;
        if (sonuc.durum === 'derlenebilir' || sonuc.durum === 'sistem') {
            await this.terminaldeCalistir(['derle']);
            return;
        }
        if (sonuc.durum !== 'derlenemez') return;
        const secenekler = sonuc.satir ? ['Satıra Git', 'Yorumlayıcıda Çalıştır'] : ['Yorumlayıcıda Çalıştır'];
        const secim = await this.vscode.window.showInformationMessage(
            `Bu program henüz derlenemiyor: ${sonuc.neden}${this.derlenemezlikYeri(sonuc)}. Yorumlayıcıda olduğu gibi çalışır.`, ...secenekler);
        if (secim === 'Satıra Git') {
            const editor = sonuc.dosya
                ? await this.vscode.window.showTextDocument(await this.vscode.workspace.openTextDocument(this.vscode.Uri.file(sonuc.dosya)))
                : this.vscode.window.activeTextEditor;
            const konumNesnesi = new this.vscode.Position(sonuc.satir - 1, Math.max(0, (sonuc.sutun || 1) - 1));
            editor.selection = new this.vscode.Selection(konumNesnesi, konumNesnesi);
            const ortala = this.vscode.TextEditorRevealType ? this.vscode.TextEditorRevealType.InCenter : undefined;
            editor.revealRange(new this.vscode.Range(konumNesnesi, konumNesnesi), ortala);
        } else if (secim === 'Yorumlayıcıda Çalıştır') {
            await this.terminaldeCalistir([]);
        }
    }

    belgeKapandi(belge) {
        if (!lspBelgesiMi(belge)) return;
        const uriStr = belge.uri.toString();
        if (!this.sunucuHazir) {
            this.bekleyenBelgeler.delete(uriStr);
            return;
        }

        if (this.degisiklikZamanlayicilari.has(uriStr)) {
            clearTimeout(this.degisiklikZamanlayicilari.get(uriStr).timer);
            this.degisiklikZamanlayicilari.delete(uriStr);
        }

        this.bildirimGonder('textDocument/didClose', {
            textDocument: { uri: uriStr }
        });
        this.tanilamaKoleksiyonu.delete(belge.uri);
    }

    /**
     * LSP CompletionItemKind -> VS Code CompletionItemKind eşlemesi.
     */
    tamamlamaTuruEsle(tur) {
        const Turkler = this.vscode.CompletionItemKind || {};
        switch (tur) {
            case 2: return Turkler.Method || 1;
            case 3: return Turkler.Function || 2;
            case 4: return Turkler.Constructor || 3;
            case 5: return Turkler.Field || 4;
            case 6: return Turkler.Variable || 5;
            case 7: return Turkler.Class || 6;
            case 8: return Turkler.Interface || 7;
            case 9: return Turkler.Module || 8;
            case 10: return Turkler.Property || 9;
            case 14: return Turkler.Keyword || 13;
            case 21: return Turkler.Constant || Turkler.Variable || 5;
            default: return Turkler.Text || 0;
        }
    }

    /**
     * VS Code CompletionItemProvider uygulaması.
     */
    provideCompletionItems(belge, konum) {
        if (!this.altSurec || !this.sunucuHazir || !lspBelgesiMi(belge)) return null;
        this.bekleyenDegisikligiGonder(belge);

        const parametreler = {
            textDocument: { uri: belge.uri.toString() },
            position: { line: konum.line, character: konum.character }
        };

        return this.istekGonder('textDocument/completion', parametreler, 2000)
            .then((sonuc) => {
                if (!sonuc) return null;
                const ogeler = Array.isArray(sonuc) ? sonuc : (sonuc.items || []);
                return ogeler.map((oge) => {
                    const cItem = new this.vscode.CompletionItem(
                        oge.label,
                        this.tamamlamaTuruEsle(oge.kind)
                    );
                    if (oge.detail) cItem.detail = oge.detail;
                    if (oge.documentation) {
                        const docVal = typeof oge.documentation === 'string'
                            ? oge.documentation
                            : (oge.documentation.value || '');
                        cItem.documentation = new this.vscode.MarkdownString(docVal);
                    }
                    if (oge.insertText) cItem.insertText = oge.insertText;
                    return cItem;
                });
            })
            .catch(() => null);
    }

    /**
     * VS Code HoverProvider uygulaması.
     */
    provideHover(belge, konum) {
        if (!this.altSurec || !this.sunucuHazir || !lspBelgesiMi(belge)) return null;
        this.bekleyenDegisikligiGonder(belge);

        const parametreler = {
            textDocument: { uri: belge.uri.toString() },
            position: { line: konum.line, character: konum.character }
        };

        return this.istekGonder('textDocument/hover', parametreler, 2000)
            .then((sonuc) => {
                if (!sonuc || !sonuc.contents) return null;
                const icerikler = [];
                if (Array.isArray(sonuc.contents)) {
                    for (const c of sonuc.contents) {
                        const val = typeof c === 'string' ? c : (c.value || '');
                        icerikler.push(new this.vscode.MarkdownString(val));
                    }
                } else if (typeof sonuc.contents === 'string') {
                    icerikler.push(new this.vscode.MarkdownString(sonuc.contents));
                } else if (sonuc.contents.value) {
                    icerikler.push(new this.vscode.MarkdownString(sonuc.contents.value));
                }

                let aralik = null;
                if (sonuc.range) {
                    aralik = new this.vscode.Range(
                        sonuc.range.start.line,
                        sonuc.range.start.character,
                        sonuc.range.end.line,
                        sonuc.range.end.character
                    );
                }
                return new this.vscode.Hover(icerikler, aralik);
            })
            .catch(() => null);
    }

    /**
     * VS Code DefinitionProvider (Tanıma Git) uygulaması.
     */
    provideDefinition(belge, konum) {
        if (!this.altSurec || !this.sunucuHazir || !lspBelgesiMi(belge)) return null;
        this.bekleyenDegisikligiGonder(belge);

        const parametreler = {
            textDocument: { uri: belge.uri.toString() },
            position: { line: konum.line, character: konum.character }
        };

        return this.istekGonder('textDocument/definition', parametreler, 2000)
            .then((sonuc) => {
                if (!sonuc) return null;
                const donustur = (loc) => {
                    if (!loc || !loc.uri || !loc.range) return null;
                    const uri = this.vscode.Uri.parse(loc.uri);
                    const aralik = new this.vscode.Range(
                        loc.range.start.line,
                        loc.range.start.character,
                        loc.range.end.line,
                        loc.range.end.character
                    );
                    if (typeof this.vscode.Location === 'function') {
                        return new this.vscode.Location(uri, aralik);
                    }
                    return { uri, range: aralik };
                };
                if (Array.isArray(sonuc)) {
                    return sonuc.map(donustur).filter(Boolean);
                }
                return donustur(sonuc);
            })
            .catch(() => null);
    }

    /**
     * VS Code SignatureHelpProvider (İmza Yardımı) uygulaması.
     */
    provideSignatureHelp(belge, konum) {
        if (!this.altSurec || !this.sunucuHazir || !lspBelgesiMi(belge)) return null;
        this.bekleyenDegisikligiGonder(belge);

        const parametreler = {
            textDocument: { uri: belge.uri.toString() },
            position: { line: konum.line, character: konum.character }
        };

        return this.istekGonder('textDocument/signatureHelp', parametreler, 2000)
            .then((sonuc) => {
                if (!sonuc || !Array.isArray(sonuc.signatures) || sonuc.signatures.length === 0) {
                    return null;
                }
                const imzalar = sonuc.signatures.map((s) => {
                    const doc = s.documentation
                        ? new this.vscode.MarkdownString(typeof s.documentation === 'string' ? s.documentation : (s.documentation.value || ''))
                        : undefined;
                    const sigInfo = typeof this.vscode.SignatureInformation === 'function'
                        ? new this.vscode.SignatureInformation(s.label, doc)
                        : { label: s.label, documentation: doc, parameters: [] };
                    sigInfo.parameters = (s.parameters || []).map((p) => {
                        const etiket = typeof p === 'string' ? p : p.label;
                        return typeof this.vscode.ParameterInformation === 'function'
                            ? new this.vscode.ParameterInformation(etiket)
                            : { label: etiket };
                    });
                    return sigInfo;
                });

                const yardim = typeof this.vscode.SignatureHelp === 'function'
                    ? new this.vscode.SignatureHelp()
                    : {};
                yardim.signatures = imzalar;
                yardim.activeSignature = sonuc.activeSignature || 0;
                yardim.activeParameter = sonuc.activeParameter || 0;
                return yardim;
            })
            .catch(() => null);
    }

    /**
     * VS Code DocumentSemanticTokensProvider (Anlamsal Renklendirme) uygulaması.
     */
    provideDocumentSemanticTokens(belge) {
        if (!this.altSurec || !this.sunucuHazir || !lspBelgesiMi(belge)) return null;
        const yapilandirma = this.vscode.workspace.getConfiguration('petek');
        if (!yapilandirma.get('anlamsalRenklendirme', true)) {
            return null;
        }
        this.bekleyenDegisikligiGonder(belge);

        const parametreler = {
            textDocument: { uri: belge.uri.toString() }
        };

        return this.istekGonder('textDocument/semanticTokens/full', parametreler, 2000)
            .then((sonuc) => {
                if (!sonuc || !Array.isArray(sonuc.data)) return null;
                const dizi = new Uint32Array(sonuc.data);
                if (typeof this.vscode.SemanticTokens === 'function') {
                    return new this.vscode.SemanticTokens(dizi);
                }
                return { data: dizi };
            })
            .catch(() => null);
    }

    /**
     * LSP Range nesnesini VS Code Range nesnesine çevirir.
     */
    lspAraligiCevir(aralik) {
        const bas = (aralik && aralik.start) || { line: 0, character: 0 };
        const bit = (aralik && aralik.end) || { line: 0, character: 0 };
        return new this.vscode.Range(bas.line, bas.character, bit.line, bit.character);
    }

    /**
     * LSP WorkspaceEdit ({ changes: { uri: [{ range, newText }] } }) nesnesini VS Code WorkspaceEdit'e çevirir.
     */
    lspWorkspaceEditCevir(lspEdit) {
        if (!lspEdit || !lspEdit.changes) return null;
        if (typeof this.vscode.WorkspaceEdit === 'function') {
            const wsEdit = new this.vscode.WorkspaceEdit();
            for (const [uriStr, duzenlemeler] of Object.entries(lspEdit.changes)) {
                const uri = this.vscode.Uri.parse(uriStr);
                for (const d of (duzenlemeler || [])) {
                    wsEdit.replace(uri, this.lspAraligiCevir(d.range), d.newText);
                }
            }
            return wsEdit;
        }
        const duzHarita = {};
        for (const [uriStr, duzenlemeler] of Object.entries(lspEdit.changes)) {
            duzHarita[uriStr] = (duzenlemeler || []).map((d) => ({
                range: this.lspAraligiCevir(d.range),
                newText: d.newText
            }));
        }
        return { changes: duzHarita };
    }

    /**
     * VS Code DocumentHighlightProvider (Belge İçi Sembol Vurgulama) uygulaması.
     */
    provideDocumentHighlights(belge, konum) {
        if (!this.altSurec || !this.sunucuHazir || !lspBelgesiMi(belge)) return null;
        this.bekleyenDegisikligiGonder(belge);

        const parametreler = {
            textDocument: { uri: belge.uri.toString() },
            position: { line: konum.line, character: konum.character }
        };

        return this.istekGonder('textDocument/documentHighlight', parametreler, 2000)
            .then((sonuc) => {
                if (!Array.isArray(sonuc) || sonuc.length === 0) return [];
                const Turler = this.vscode.DocumentHighlightKind || {};
                return sonuc.map((h) => {
                    const aralik = this.lspAraligiCevir(h.range);
                    let tur = Turler.Text !== undefined ? Turler.Text : 0;
                    if (h.kind === 3) {
                        tur = Turler.Write !== undefined ? Turler.Write : 2;
                    } else if (h.kind === 2) {
                        tur = Turler.Read !== undefined ? Turler.Read : 1;
                    }
                    if (typeof this.vscode.DocumentHighlight === 'function') {
                        return new this.vscode.DocumentHighlight(aralik, tur);
                    }
                    return { range: aralik, kind: tur };
                });
            })
            .catch(() => null);
    }

    /**
     * VS Code ReferenceProvider (Tüm Başvuruları Bul) uygulaması.
     */
    provideReferences(belge, konum, baglam) {
        if (!this.altSurec || !this.sunucuHazir || !lspBelgesiMi(belge)) return null;
        this.bekleyenDegisikligiGonder(belge);

        const parametreler = {
            textDocument: { uri: belge.uri.toString() },
            position: { line: konum.line, character: konum.character },
            context: {
                includeDeclaration: baglam ? baglam.includeDeclaration !== false : true
            }
        };

        return this.istekGonder('textDocument/references', parametreler, 2000)
            .then((sonuc) => {
                if (!Array.isArray(sonuc)) return [];
                return sonuc.map((loc) => {
                    const uri = this.vscode.Uri.parse(loc.uri);
                    const aralik = this.lspAraligiCevir(loc.range);
                    if (typeof this.vscode.Location === 'function') {
                        return new this.vscode.Location(uri, aralik);
                    }
                    return { uri, range: aralik };
                });
            })
            .catch(() => null);
    }

    /**
     * VS Code RenameProvider.prepareRename uygulaması.
     */
    prepareRename(belge, konum) {
        if (!this.altSurec || !this.sunucuHazir || !lspBelgesiMi(belge)) return null;
        this.bekleyenDegisikligiGonder(belge);

        const parametreler = {
            textDocument: { uri: belge.uri.toString() },
            position: { line: konum.line, character: konum.character }
        };

        return this.istekGonder('textDocument/prepareRename', parametreler, 2000)
            .then((sonuc) => {
                if (!sonuc || !sonuc.range) return null;
                return {
                    range: this.lspAraligiCevir(sonuc.range),
                    placeholder: sonuc.placeholder || ''
                };
            })
            .catch(() => null);
    }

    /**
     * VS Code RenameProvider.provideRenameEdits uygulaması.
     */
    provideRenameEdits(belge, konum, yeniAd) {
        if (!this.altSurec || !this.sunucuHazir || !lspBelgesiMi(belge)) return null;
        this.bekleyenDegisikligiGonder(belge);

        const parametreler = {
            textDocument: { uri: belge.uri.toString() },
            position: { line: konum.line, character: konum.character },
            newName: yeniAd
        };

        return this.istekGonder('textDocument/rename', parametreler, 2000)
            .then((sonuc) => this.lspWorkspaceEditCevir(sonuc))
            .catch(() => null);
    }

    /**
     * VS Code CodeActionProvider (Tek Tıkla Hızlı Düzeltmeler) uygulaması.
     */
    provideCodeActions(belge, aralik, baglam) {
        if (!this.altSurec || !this.sunucuHazir || !lspBelgesiMi(belge)) return null;
        this.bekleyenDegisikligiGonder(belge);

        const tanilar = ((baglam && baglam.diagnostics) || []).map((t) => ({
            range: {
                start: { line: t.range.start.line, character: t.range.start.character },
                end: { line: t.range.end.line, character: t.range.end.character }
            },
            message: t.message,
            source: t.source || 'petek',
            severity: (t.severity !== undefined ? t.severity + 1 : 1)
        }));

        const parametreler = {
            textDocument: { uri: belge.uri.toString() },
            range: {
                start: { line: aralik.start.line, character: aralik.start.character },
                end: { line: aralik.end.line, character: aralik.end.character }
            },
            context: { diagnostics: tanilar }
        };

        return this.istekGonder('textDocument/codeAction', parametreler, 2000)
            .then((sonuc) => {
                if (!Array.isArray(sonuc) || sonuc.length === 0) return [];
                const quickFixKind = (this.vscode.CodeActionKind && this.vscode.CodeActionKind.QuickFix) || 'quickfix';
                return sonuc.map((a) => {
                    const eylem = typeof this.vscode.CodeAction === 'function'
                        ? new this.vscode.CodeAction(a.title, quickFixKind)
                        : { title: a.title, kind: quickFixKind };
                    if (a.isPreferred) {
                        eylem.isPreferred = true;
                    }
                    if (a.edit) {
                        eylem.edit = this.lspWorkspaceEditCevir(a.edit);
                    }
                    return eylem;
                });
            })
            .catch(() => null);
    }

    /**
     * VS Code InlayHintsProvider (Satır İçi Tür & Parametre İpuçları) uygulaması.
     */
    provideInlayHints(belge, aralik) {
        if (!this.altSurec || !this.sunucuHazir || !lspBelgesiMi(belge)) return [];
        const yapilandirma = this.vscode.workspace.getConfiguration('petek');
        if (!yapilandirma.get('satirIciIpuclari', true)) {
            return [];
        }
        this.bekleyenDegisikligiGonder(belge);

        const parametreler = {
            textDocument: { uri: belge.uri.toString() },
            range: {
                start: { line: aralik.start.line, character: aralik.start.character },
                end: { line: aralik.end.line, character: aralik.end.character }
            }
        };

        return this.istekGonder('textDocument/inlayHint', parametreler, 2000)
            .then((sonuc) => {
                if (!Array.isArray(sonuc) || sonuc.length === 0) return [];
                const Turler = this.vscode.InlayHintKind || {};
                return sonuc.map((h) => {
                    const konum = typeof this.vscode.Position === 'function'
                        ? new this.vscode.Position(h.position.line, h.position.character)
                        : { line: h.position.line, character: h.position.character };
                    const tur = h.kind === 1
                        ? (Turler.Type !== undefined ? Turler.Type : 1)
                        : (Turler.Parameter !== undefined ? Turler.Parameter : 2);
                    const ipucu = typeof this.vscode.InlayHint === 'function'
                        ? new this.vscode.InlayHint(konum, h.label, tur)
                        : { position: konum, label: h.label, kind: tur };
                    if (h.paddingLeft !== undefined) ipucu.paddingLeft = h.paddingLeft;
                    if (h.paddingRight !== undefined) ipucu.paddingRight = h.paddingRight;
                    return ipucu;
                });
            })
            .catch(() => []);
    }

    /**
     * VS Code DocumentFormattingEditProvider (Belge Biçimlendirme) uygulaması.
     */
    provideDocumentFormattingEdits(belge, secenekler) {
        if (!this.altSurec || !this.sunucuHazir || !lspBelgesiMi(belge)) return [];
        this.bekleyenDegisikligiGonder(belge);

        const parametreler = {
            textDocument: { uri: belge.uri.toString() },
            options: {
                tabSize: (secenekler && secenekler.tabSize) || 4,
                insertSpaces: secenekler ? secenekler.insertSpaces !== false : true
            }
        };

        return this.istekGonder('textDocument/formatting', parametreler, 2000)
            .then((sonuc) => {
                if (!Array.isArray(sonuc) || sonuc.length === 0) return [];
                return sonuc.map((duz) => {
                    const aralik = this.lspAraligiCevir(duz.range);
                    if (this.vscode.TextEdit && typeof this.vscode.TextEdit.replace === 'function') {
                        return this.vscode.TextEdit.replace(aralik, duz.newText);
                    }
                    return { range: aralik, newText: duz.newText };
                });
            })
            .catch(() => []);
    }

    /**
     * VS Code DocumentSymbolProvider uygulaması.
     */
    provideDocumentSymbols(belge) {
        if (!this.altSurec || !this.sunucuHazir || !lspBelgesiMi(belge)) return null;
        this.bekleyenDegisikligiGonder(belge);

        const parametreler = {
            textDocument: { uri: belge.uri.toString() }
        };

        return this.istekGonder('textDocument/documentSymbol', parametreler, 2000)
            .then((sonuc) => {
                if (!sonuc || !Array.isArray(sonuc)) return null;
                return sonuc.map((s) => this.sembolDonustur(s));
            })
            .catch(() => null);
    }

    sembolDonustur(s) {
        const baslangic = s.range ? s.range.start : { line: 0, character: 0 };
        const bitis = s.range ? s.range.end : { line: 0, character: 0 };
        const aralik = new this.vscode.Range(
            baslangic.line,
            baslangic.character,
            bitis.line,
            bitis.character
        );
        const selBas = s.selectionRange ? s.selectionRange.start : baslangic;
        const selBit = s.selectionRange ? s.selectionRange.end : bitis;
        const secimAraligi = new this.vscode.Range(
            selBas.line,
            selBas.character,
            selBit.line,
            selBit.character
        );

        const kind = this.sembolTuruEsle(s.kind);

        let docSymbol;
        if (typeof this.vscode.DocumentSymbol === 'function') {
            docSymbol = new this.vscode.DocumentSymbol(
                s.name,
                s.detail || '',
                kind,
                aralik,
                secimAraligi
            );
        } else {
            docSymbol = {
                name: s.name,
                detail: s.detail || '',
                kind: kind,
                range: aralik,
                selectionRange: secimAraligi,
                children: []
            };
        }

        if (s.children && Array.isArray(s.children)) {
            docSymbol.children = s.children.map((c) => this.sembolDonustur(c));
        }

        return docSymbol;
    }

    sembolTuruEsle(lspKind) {
        const Turkler = this.vscode.SymbolKind || {};
        switch (lspKind) {
            case 1: return Turkler.File !== undefined ? Turkler.File : 0;
            case 2: return Turkler.Module !== undefined ? Turkler.Module : 1;
            case 3: return Turkler.Namespace !== undefined ? Turkler.Namespace : 2;
            case 4: return Turkler.Package !== undefined ? Turkler.Package : 3;
            case 5: return Turkler.Class !== undefined ? Turkler.Class : 4;
            case 6: return Turkler.Method !== undefined ? Turkler.Method : 5;
            case 7: return Turkler.Property !== undefined ? Turkler.Property : 6;
            case 8: return Turkler.Field !== undefined ? Turkler.Field : 7;
            case 9: return Turkler.Constructor !== undefined ? Turkler.Constructor : 8;
            case 10: return Turkler.Enum !== undefined ? Turkler.Enum : 9;
            case 11: return Turkler.Interface !== undefined ? Turkler.Interface : 10;
            case 12: return Turkler.Function !== undefined ? Turkler.Function : 11;
            case 13: return Turkler.Variable !== undefined ? Turkler.Variable : 12;
            case 14: return Turkler.Constant !== undefined ? Turkler.Constant : 13;
            case 15: return Turkler.String !== undefined ? Turkler.String : 14;
            case 16: return Turkler.Number !== undefined ? Turkler.Number : 15;
            case 17: return Turkler.Boolean !== undefined ? Turkler.Boolean : 16;
            case 18: return Turkler.Array !== undefined ? Turkler.Array : 17;
            case 19: return Turkler.Object !== undefined ? Turkler.Object : 18;
            case 20: return Turkler.Key !== undefined ? Turkler.Key : 19;
            case 21: return Turkler.Null !== undefined ? Turkler.Null : 20;
            case 22: return Turkler.EnumMember !== undefined ? Turkler.EnumMember : 21;
            case 23: return Turkler.Struct !== undefined ? Turkler.Struct : 22;
            case 24: return Turkler.Event !== undefined ? Turkler.Event : 23;
            case 25: return Turkler.Operator !== undefined ? Turkler.Operator : 24;
            case 26: return Turkler.TypeParameter !== undefined ? Turkler.TypeParameter : 25;
            default: return Math.max(0, lspKind - 1);
        }
    }

    /**
     * petek.sunucu.komut ayarından (ör. ["python3", ".../ana.py", "lsp"]) CLI taban komutunu türetir.
     */
    cliKomutuCoz() {
        const yapilandirma = this.vscode.workspace.getConfiguration('petek');
        const komutAyari = yapilandirma.get('sunucu.komut', ['petek', 'lsp']);
        if (Array.isArray(komutAyari) && komutAyari.length > 0) {
            if (komutAyari.length > 1 && komutAyari[komutAyari.length - 1] === 'lsp') {
                return komutAyari.slice(0, -1);
            }
            return komutAyari.slice();
        }
        return ['petek'];
    }

    /**
     * 'kullan "modül"' satırlarındaki modül adlarını dosyaya tıklanabilir bağlantı yapar.
     */
    provideDocumentLinks(belge) {
        if (!belge || !belge.uri || belge.uri.scheme !== 'file' || typeof this.vscode.DocumentLink !== 'function') return [];
        const dizin = path.dirname(belge.uri.fsPath);
        const satirlar = belge.getText().split(/\r?\n/);
        const baglantilar = [];
        for (let i = 0; i < satirlar.length; i++) {
            const m = KULLAN_DESENI.exec(satirlar[i]);
            if (!m) continue;
            const dosya = modulDosyasiBul(dizin, m[3]);
            if (!dosya) continue;
            const bas = m[1].length + 1;
            const baglanti = new this.vscode.DocumentLink(
                new this.vscode.Range(i, bas, i, bas + m[3].length), this.vscode.Uri.file(dosya));
            baglanti.tooltip = `Modülü aç: ${dosya}`;
            baglantilar.push(baglanti);
        }
        return baglantilar;
    }

    /**
     * Petek etkileşimli kabuğunu (REPL) kendi terminalinde açar.
     */
    kabukAc() {
        const taban = this.cliKomutuCoz();
        const terminal = this.vscode.window.createTerminal({
            name: 'Petek Kabuğu', shellPath: taban[0], shellArgs: taban.slice(1)
        });
        terminal.show();
        return terminal;
    }

    /**
     * Tek dosyalık çevrimdışı öğreticiyi eklentinin depolama alanına üretip tarayıcıda açar
     * (petek ogretici --html; web sunucusu ya da port gerekmez).
     */
    async ogreticiAc() {
        const depo = this.context && this.context.globalStorageUri ? this.context.globalStorageUri.fsPath : os.tmpdir();
        const hedef = path.join(depo, 'petek-ogretici.html');
        const taban = this.cliKomutuCoz();
        try {
            await new Promise((coz, reddet) => {
                child_process.execFile(taban[0], [...taban.slice(1), 'ogretici', '--html', hedef], { timeout: 60000 },
                    (hata, stdout, stderr) => (hata ? reddet(new Error(stderr ? String(stderr).trim() : surecHatasiMetni(hata))) : coz()));
            });
        } catch (hata) {
            this.vscode.window.showErrorMessage(`Petek öğreticisi üretilemedi: ${hata.message}. Ayar: petek.sunucu.komut`);
            return false;
        }
        if (this.vscode.env && typeof this.vscode.env.openExternal === 'function') {
            await this.vscode.env.openExternal(this.vscode.Uri.file(hedef));
        }
        return true;
    }

    /**
     * Etkin .bal dosyasını tümleşik terminalde çalıştırır / denetler / derler.
     */
    async terminaldeCalistir(ekArgumanlar = []) {
        const editor = this.vscode.window && this.vscode.window.activeTextEditor;
        if (!editor || !editor.document) {
            this.vscode.window.showWarningMessage("Çalıştırmak için önce bir Petek (.bal) dosyası açın.");
            return;
        }
        const belge = editor.document;
        if (belge.isUntitled) {
            this.vscode.window.showWarningMessage("Dosyayı çalıştırmadan önce .bal uzantısıyla kaydedin.");
            return;
        }
        if (belge.isDirty && typeof belge.save === 'function') {
            await belge.save();
        }

        const dosyaYolu = belge.uri.fsPath || belge.fileName;
        const taban = this.cliKomutuCoz();
        const tamKomut = [...taban, ...ekArgumanlar, dosyaYolu].map(kabukKacir).join(' ');

        if (!this.terminal || this.terminal.exitStatus !== undefined) {
            this.terminal = this.vscode.window.createTerminal('Petek');
        }
        this.terminal.show(true);
        this.terminal.sendText(tamKomut, true);
    }

    /**
     * VS Code olay dinleyicilerini, sağlayıcılarını ve komutlarını kaydeder.
     */
    olaylariKaydet() {
        this.abonelikler.push(
            this.vscode.workspace.onDidOpenTextDocument((d) => this.belgeAcildi(d)),
            this.vscode.workspace.onDidChangeTextDocument((e) => this.belgeDegisti(e.document)),
            this.vscode.workspace.onDidCloseTextDocument((d) => this.belgeKapandi(d)),
            this.vscode.workspace.onDidChangeConfiguration((e) => {
                if (e.affectsConfiguration('petek')) {
                    this.yenidenBaslat();
                }
            }),
            this.vscode.languages.registerCompletionItemProvider('petek', this, '.'),
            this.vscode.languages.registerHoverProvider('petek', this),
            this.vscode.languages.registerDocumentSymbolProvider('petek', this),
            this.tanilamaKoleksiyonu
        );

        if (typeof this.vscode.languages.registerDefinitionProvider === 'function') {
            this.abonelikler.push(
                this.vscode.languages.registerDefinitionProvider('petek', this)
            );
        }

        if (typeof this.vscode.languages.registerSignatureHelpProvider === 'function') {
            this.abonelikler.push(
                this.vscode.languages.registerSignatureHelpProvider('petek', this, '(', ',')
            );
        }

        if (
            typeof this.vscode.languages.registerDocumentSemanticTokensProvider === 'function' &&
            typeof this.vscode.SemanticTokensLegend === 'function'
        ) {
            const legend = new this.vscode.SemanticTokensLegend(SEMANTIK_TURLER, SEMANTIK_NITELEYICILER);
            this.abonelikler.push(
                this.vscode.languages.registerDocumentSemanticTokensProvider('petek', this, legend)
            );
        }

        if (typeof this.vscode.languages.registerDocumentHighlightProvider === 'function') {
            this.abonelikler.push(
                this.vscode.languages.registerDocumentHighlightProvider('petek', this)
            );
        }

        if (typeof this.vscode.languages.registerReferenceProvider === 'function') {
            this.abonelikler.push(
                this.vscode.languages.registerReferenceProvider('petek', this)
            );
        }

        if (typeof this.vscode.languages.registerRenameProvider === 'function') {
            this.abonelikler.push(
                this.vscode.languages.registerRenameProvider('petek', this)
            );
        }

        if (typeof this.vscode.languages.registerCodeActionsProvider === 'function') {
            const quickFixKind = (this.vscode.CodeActionKind && this.vscode.CodeActionKind.QuickFix) || 'quickfix';
            this.abonelikler.push(
                this.vscode.languages.registerCodeActionsProvider('petek', this, {
                    providedCodeActionKinds: [quickFixKind]
                })
            );
        }

        if (typeof this.vscode.languages.registerInlayHintsProvider === 'function') {
            this.abonelikler.push(
                this.vscode.languages.registerInlayHintsProvider('petek', this)
            );
        }

        if (typeof this.vscode.languages.registerDocumentLinkProvider === 'function') {
            this.abonelikler.push(
                this.vscode.languages.registerDocumentLinkProvider('petek', this)
            );
        }

        if (typeof this.vscode.languages.registerDocumentFormattingEditProvider === 'function') {
            this.abonelikler.push(
                this.vscode.languages.registerDocumentFormattingEditProvider('petek', this)
            );
        }

        if (this.vscode.commands && typeof this.vscode.commands.registerCommand === 'function') {
            this.abonelikler.push(
                this.vscode.commands.registerCommand('petek.dosyaCalistir', () => this.terminaldeCalistir([])),
                this.vscode.commands.registerCommand('petek.dosyaHizliCalistir', () => this.terminaldeCalistir(['--hızlı'])),
                this.vscode.commands.registerCommand('petek.dosyaDenetle', () => this.terminaldeCalistir(['denetle'])),
                this.vscode.commands.registerCommand('petek.dosyaDerle', () => this.terminaldeCalistir(['derle'])),
                this.vscode.commands.registerCommand('petek.sunucuYenidenBaslat', () => this.yenidenBaslat()),
                this.vscode.commands.registerCommand('petek.derlenebilirlikAyrinti', () => this.derlenebilirlikAyrinti()),
                this.vscode.commands.registerCommand('petek.kabukAc', () => this.kabukAc()),
                this.vscode.commands.registerCommand('petek.ogreticiAc', () => this.ogreticiAc())
            );
        }

        if (this.vscode.window && typeof this.vscode.window.onDidCloseTerminal === 'function') {
            this.abonelikler.push(
                this.vscode.window.onDidCloseTerminal((t) => {
                    if (t === this.terminal) {
                        this.terminal = null;
                    }
                })
            );
        }

        // Test Gezgini: sınav dosyaları ve test_/sına_ işlevleri (petek test --json)
        if (this.vscode.tests && typeof this.vscode.tests.createTestController === 'function') {
            try {
                const { PetekSinavDenetleyicisi } = require('./sinav');
                this.sinavDenetleyicisi = new PetekSinavDenetleyicisi(
                    this.vscode, () => this.cliKomutuCoz(), (satir) => this.gunlukYaz(satir));
                this.abonelikler.push(this.sinavDenetleyicisi);
            } catch (hata) {
                this.gunlukYaz(`[Petek Sınav] Test Gezgini kurulamadı: ${hata && hata.message ? hata.message : hata}`);
            }
        }

        // Petek defteri (.defter): Markdown anlatım + yukarıdan sırayla çalışan Petek gözleri (petek defter --json)
        if (this.vscode.notebooks && typeof this.vscode.notebooks.createNotebookController === 'function' &&
            this.vscode.workspace && typeof this.vscode.workspace.registerNotebookSerializer === 'function') {
            try {
                const { defterBilesenleriniKur } = require('./defter');
                this.abonelikler.push(...defterBilesenleriniKur(
                    this.vscode, () => this.cliKomutuCoz(), (satir) => this.gunlukYaz(satir)));
            } catch (hata) {
                this.gunlukYaz(`[Petek Defter] Defter görünümü kurulamadı: ${hata && hata.message ? hata.message : hata}`);
            }
        }

        if (this.vscode.window && typeof this.vscode.window.onDidChangeActiveTextEditor === 'function') {
            this.abonelikler.push(
                this.vscode.window.onDidChangeActiveTextEditor((editor) =>
                    this.derlenebilirlikGuncelle(editor && editor.document ? editor.document : undefined))
            );
        }

        this.abonelikler.push({ dispose: () => this.kaynakIzlemeyiBirak() });

        if (this.durumOgeli) {
            this.abonelikler.push(this.durumOgeli);
        }
        if (this.derlemeOgesi) {
            this.abonelikler.push(this.derlemeOgesi);
        }
        if (this.ciktiKanali) {
            this.abonelikler.push(this.ciktiKanali);
        }

        if (this.context && this.context.subscriptions) {
            this.context.subscriptions.push(...this.abonelikler);
        }
    }

    /**
     * Sunucuyu yeniden başlatır.
     */
    async yenidenBaslat() {
        await this.durdur();
        this.cokmeSayisi = 0;
        this.bilgiVerildi = false;
        this.istemliKapatildi = false;
        this.baslat();
    }

    /**
     * Sunucuyu nazikçe kapatır (shutdown -> exit) veya sonlandırır.
     */
    async durdur() {
        this.istemliKapatildi = true;
        this.sunucuHazir = false;
        this.bekleyenBelgeler.clear();

        for (const kayit of this.degisiklikZamanlayicilari.values()) {
            clearTimeout(kayit.timer);
        }
        this.degisiklikZamanlayicilari.clear();

        if (this.altSurec) {
            try {
                await this.istekGonder('shutdown', null, 800);
                this.bildirimGonder('exit', null);
            } catch (e) {
                // Hata durumunda alt süreci zorla öldür
            }

            const surec = this.altSurec;
            this.altSurec = null;
            if (surec && !surec.killed) {
                try {
                    surec.kill();
                } catch (e) {}
            }
            this.bekleyenIstekleriReddet("Sunucu durduruldu");
        }

        if (this.derlenebilirlikZamanlayici) {
            clearTimeout(this.derlenebilirlikZamanlayici);
            this.derlenebilirlikZamanlayici = null;
        }
        if (this.derlemeOgesi) this.derlemeOgesi.hide();
        this.tanilamaKoleksiyonu.clear();
    }
}

let aktifIstemci = null;

function activate(context) {
    aktifIstemci = new PetekIstemci(context, vscode);
    aktifIstemci.olaylariKaydet();
    aktifIstemci.baslat();
    return aktifIstemci;
}

function deactivate() {
    if (aktifIstemci) {
        const istemci = aktifIstemci;
        aktifIstemci = null;
        istemci.kaynakIzlemeyiBirak();  // kapanırken bekleyen yeniden başlatma yeni süreç doğurmasın
        return istemci.durdur();
    }
}

module.exports = {
    activate,
    deactivate,
    PetekIstemci,
    RpcFraming,
    SEMANTIK_TURLER,
    SEMANTIK_NITELEYICILER,
    kabukKacir,
    modulDosyasiBul,
    lspBelgesiMi,
    KULLAN_DESENI
};
