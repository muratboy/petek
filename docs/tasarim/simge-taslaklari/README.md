# `.bal` Dosya Simgesi Taslakları

Bu klasörde `.bal` dosya simgesi için hazırlanan alternatif dizilim ve stil taslakları yer alır. Eklentide şu an
kullanılan simge `editor/vscode-petek/images/petek-ikon.svg`: ayrık 3 + 2 dizilim, gradyanlı (`uretec/uret.py`).

Bütün taslaklarda dört göz durumu aynı: **mühürlü** (mum kapaklı), **boş**, **dolu**, **yarı dolu**. Saydam zemin;
koyu ve açık temada aynı dosya kullanılır.

| Karşılaştırma görseli | İçerik |
| :-- | :-- |
| `karsilastirma.png` | Ayrık (şimdiki) ile birleşik (ortak mum duvarlı) 5 göz; koyu/açık zemin, 256/32/16 px |
| `dizilimler.png` | Birleşik stilde 3 (üçgen), 4 (elmas), 5 (3-2), 6 (piramit), 7 (çiçek 2-3-2), 10 (kovan 3-4-3) göz |
| `duz_stiller.png` | Sembolik düz (2D) stiller: düz birleşik, düz ayrık, çizgi, tek renk; her biri 3/5/7 göz |

Öne çıkanlar: **tek renk · 3 göz** (en sembolik, 16 px'te en okunaklı), **düz birleşik · 7 göz** (renkli, dört durum
birden), **birleşik · 7 göz** (en gerçekçi petek).

## Uygulama

Seçilen SVG `editor/vscode-petek/images/petek-ikon.svg` üzerine kopyalanır (yol `package.json`'da sabit), editörde
"Developer: Reload Window". Üreteçler parametrelidir (`R`, duvar kalınlığı, renkler, `DIZILIMLER` sözlüğü):

```bash
python3 uretec/uret_duz.py hedef_dizin/      # 4 stil × 3 dizilim
python3 uretec/uret_dizilim.py hedef_dizin/  # birleşik stilde 6 dizilim
python3 uretec/uret_birlesik.py birlesik.svg # birleşik 5 göz
python3 uretec/uret.py ayrik.svg             # şimdiki simge
```
