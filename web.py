"""
Petek Programlama Dili - Web Sunucusu ve Canlı Oyun Alanı (Playground)
Görsel Arı Çizim (SVG) ve Kod Çalıştırma Web Arayüzü
"""

import sys
import os
import io
import json
import re
import html as html_kacis
import threading
import webbrowser
from urllib.parse import urlparse
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from contextlib import redirect_stdout, redirect_stderr

if "petek" not in sys.modules:
    import importlib.util
    _dizin = os.path.dirname(os.path.abspath(__file__))
    _init = os.path.join(_dizin, "__init__.py")
    if os.path.exists(_init):
        _spec = importlib.util.spec_from_file_location("petek", _init, submodule_search_locations=[_dizin])
        if _spec and _spec.loader:
            _mod = importlib.util.module_from_spec(_spec)
            sys.modules["petek"] = _mod
            _spec.loader.exec_module(_mod)

from petek.belirtec import SozcukCozumleyici
from petek.ayristirici import SozdizimCozumleyici, genis_c_yigini
from petek.yorumlayici import Yorumlayici
from petek.hata import PetekHatasi, istisna_turkce, renkli_mi, boya
from petek import cizim

# Oyun alanında bir programın en fazla çalışabileceği süre (saniye) ve döndürülen en uzun çıktı
WEB_ZAMAN_SINIRI = 5
WEB_CIKTI_SINIRI = 50_000
WEB_ISTEK_SINIRI = 1_000_000  # 1 MB

_CALISTIRMA_KILIDI = threading.RLock()


ORNEKLER = {
    "merhaba": {
        "baslik": "1. Merhaba Petek",
        "kod": """# Petek Dili - İlk Adım
değişken mesaj = "Merhaba Dünya!"
değişken arı_sayısı = 1200

yaz(mesaj)
yaz("Kovanımızda tam {arı_sayısı} işçi arı nektar üretiyor!")

için i = 1 .. 5 yap:
    yaz("Petek gözü #{i} balla dolduruldu 🍯")
"""
    },
    "altin_petek": {
        "baslik": "2. 🎨 Altın Petek Çizimi",
        "kod": """# 🎨 Arı Çizim Modülü - Altıgen Petek Deseni
çizim_temizle()
renk("altın")

# Petek simgesi: üç petek gözü bir köşede buluşur

sağa_dön(60)

1 .. 3 arası her dal için:
    petek_çiz(50)
    sola_dön(120)

yaz("Petek çiçeği başarıyla çizildi! Çizim panelinde gör 🐝")
"""
    },
    "arilar": {
        "baslik": "3. 🐝 Eşzamanlı İşçi Arılar",
        "kod": """# Arı Eşzamanlılığı ve Petek Kuyruğu
değişken kuyruk = petek_kuyruğu()

görev nektar_topla(arı_adı, cicek, miktar):
    yaz("🐝 {arı_adı} {cicek} çiçeğine uçtu...")
    bekle(0.1)
    kuyruk.koy("{arı_adı} -> {miktar} gr {cicek} nektarı")
    ver miktar

arı1 = arı başlat nektar_topla("Maya", "Lavanta", 40)
arı2 = arı başlat nektar_topla("Vızvız", "Ihlamur", 65)

toplam = arı1.bekle() + arı2.bekle()
yaz("✅ Tüm arılar kovana döndü! Toplam nektar: {toplam} gr")

yaz("\n--- 🍯 Petek Teslimatları ---")
iken değil kuyruk.bos_mu() yap:
    yaz("📦 " + kuyruk.al())
"""
    },
    "kalip": {
        "baslik": "4. 🏛️ Kalıplar ve Hücreler",
        "kod": """# Kalıp (Sınıf / Nesne Modeli)
kalıp Kovan:
    ad = "Bilinmeyen"
    bal_miktari = 0

    görev kur(bu, kovan_adi, baslangic):
        bu.ad = kovan_adi
        bu.bal_miktari = baslangic

    eylem bal_ekle(bu, miktar):
        bu.bal_miktari += miktar
        ver bu.bal_miktari

    işlem rapor():
        ver "🏠 [{bu.ad}] Kovanı | Mevcut Bal: {bu.bal_miktari} kg"

k1 = Kovan("Kaçkar Yaylası", 85)
k1.bal_ekle(45)
yaz(k1.rapor())
"""
    },
    "akis": {
        "baslik": "5. 🍯 Boru Hattı & Seçim",
        "kod": """# Akış Operatörü (->) ve Seçim (Match)
görev iki_katı(x):
    ver x * 2

görev beş_ekle(x):
    ver x + 5

10 -> iki_katı -> beş_ekle -> yaz

değişken mevsim = "ilkbahar"

mevsim değerine göre:
    "kış"       ise yaz("❄️ Arılar kış salkımında dinleniyor.")
    "ilkbahar"  ise yaz("🌸 Çiçekler açtı, arılar uçuşa geçti!")
    "yaz"       ise yaz("☀️ Yoğun bal hasadı dönemi!")
    değilse         yaz("🍂 Kovan bakımı zamanı.")
"""
    },
    "dosya_json": {
        "baslik": "6. 📁 Dosya ve JSON İşlemleri",
        "kod": """# Standart Kütüphane - JSON ve Metin İşleme
veri = {
    "kovan": "Altın Petek",
    "petek_sayisi": 24,
    "kalite": "A+"
}

json_metni = json_metin(veri, 2)
yaz("Oluşturulan JSON:")
yaz(json_metni)

cozulen = json_çöz(json_metni)
yaz("Okunan Kovan:", cozulen["kovan"])

kelimeler = böl("petek,ari,bal,cicek", ",")
yaz("Birleştirilmiş:", birleştir(kelimeler, " ✦ "))
"""
    }
}


def petek_kodu_calistir(kod, izle=False):
    """Verilen Petek kodunu çalıştırır, çıktıyı, Arı Çizim SVG'sini ve adım adım izleme verilerini toplar."""
    from petek.denetle import sistem_kipi_calistirma_oncesi_denetle
    engellendi, cikti_metni, _, s_ast = sistem_kipi_calistirma_oncesi_denetle(
        kod, dosya_adi="<oyun_alanı>", hizli=False, ast_ver=True, guvenli_mod=True
    )
    if engellendi:
        temiz_hata = re.sub(r'\x1b\[[0-9;]*m', '', cikti_metni or "")
        return {
            "cikti": "",
            "cizim_svg": "",
            "hata": temiz_hata,
            "basarili": False,
            "izleme": [],
            "izle_sinir_asildi": False
        }

    with _CALISTIRMA_KILIDI:
        cizim.cizim_temizle()
        f_out = io.StringIO()
        f_err = io.StringIO()
        basarili = True
        hata_mesaji = ""
        yorumlayici = None

        with redirect_stdout(f_out), redirect_stderr(f_err):
            try:
                if s_ast is not None:
                    from petek.yorumlayici import SistemYorumlayici
                    yorumlayici = SistemYorumlayici(
                        dosya_adi="<oyun_alanı>", kaynak_kod=kod,
                        guvenli_mod=True, zaman_siniri=WEB_ZAMAN_SINIRI,
                        izle_kaydi=bool(izle), cikti_okuyucu=f_out.getvalue
                    )
                    yorumlayici.yorumla(s_ast)
                else:
                    cozumleyici = SozcukCozumleyici(kod, dosya_adi="<oyun_alanı>")
                    kod = cozumleyici.kaynak_kod
                    belirtecler = cozumleyici.belirtecleri_al()
                    ayristirici = SozdizimCozumleyici(belirtecler, dosya_adi="<oyun_alanı>", kaynak_kod=kod)
                    ast = ayristirici.ayristir()
                    # Gelen kod güvenilmezdir: dosya/sistem işlevleri kapalı, süre sınırlı
                    yorumlayici = Yorumlayici(
                        dosya_adi="<oyun_alanı>", kaynak_kod=kod,
                        guvenli_mod=True, zaman_siniri=WEB_ZAMAN_SINIRI,
                        izle_kaydi=bool(izle), cikti_okuyucu=f_out.getvalue
                    )
                    yorumlayici.yorumla(ast)
            except PetekHatasi as yh:
                basarili = False
                hata_mesaji = re.sub(r'\x1b\[[0-9;]*m', '', yh.bicimlendir())
            except Exception as e:
                basarili = False
                hata_mesaji = f"🐝 [Beklenmeyen Hata]: {istisna_turkce(e)}"

        cikti = f_out.getvalue()
        err_cikti = f_err.getvalue()
        if err_cikti:
            cikti = f"{cikti}\n{err_cikti}" if cikti else err_cikti
        if len(cikti) > WEB_CIKTI_SINIRI:
            cikti = cikti[:WEB_CIKTI_SINIRI] + "\n... (çıktı çok uzun olduğu için kesildi)"

        svg_kodu = cizim.cizim_svg() if cizim.ARI.cizgiler else ""

        izleme_adimlari = []
        izle_sinir_asildi = False
        if izle and yorumlayici is not None:
            izleme_adimlari = yorumlayici.izle_adimlari
            izle_sinir_asildi = getattr(yorumlayici, "izle_sinir_asildi", False)

        return {
            "basarili": basarili,
            "cikti": cikti.rstrip(),  # baştaki boşluk programındır: yaz("  *")
            "hata": hata_mesaji,
            "cizim_svg": svg_kodu,
            "izleme": izleme_adimlari if izle else [],
            "izle_sinir_asildi": izle_sinir_asildi if izle else False
        }


# Oyun alanının ve öğreticinin en üstündeki ortak seçim şeridi: iki sayfada da aynı yerde ve aynı görünümde.
# Sayfaların ana alan yüksekliği bu şeridin yüksekliğini (--sayfa-secici-yuksekligi) düşerek hesaplanır.
SAYFA_SECICI_CSS = """
    :root { --sayfa-secici-yuksekligi: 52px; }

    .sayfa-secici {
      position: sticky;
      top: 0;
      z-index: 110;
      flex-shrink: 0;
      height: var(--sayfa-secici-yuksekligi);
      display: flex;
      align-items: center;
      justify-content: center;
      padding: 0 8px;
      background: var(--bg);
      border-bottom: 1px solid var(--card-border);
    }

    .sayfa-secici-grup {
      display: flex;
      gap: 4px;
      padding: 4px;
      background: var(--card-bg);
      border: 1px solid var(--card-border);
      border-radius: 12px;
    }

    .sayfa-dugmesi {
      display: inline-flex;
      align-items: center;
      gap: 6px;
      padding: 7px 18px;
      border-radius: 8px;
      font-size: 14px;
      font-weight: 600;
      line-height: 1.2;
      color: var(--text-muted);
      text-decoration: none;
      white-space: nowrap;
      transition: background 0.15s, color 0.15s;
    }
    .sayfa-dugmesi:hover { color: var(--text); background: rgba(127, 127, 127, 0.14); }
    .sayfa-dugmesi:focus-visible { outline: 2px solid var(--primary); outline-offset: 2px; }
    .sayfa-dugmesi.aktif, .sayfa-dugmesi.aktif:hover { background: var(--primary); color: #18181b; }

    @media (max-width: 480px) {
      .sayfa-dugmesi { padding: 7px 10px; font-size: 13px; gap: 4px; }
    }
"""

SAYFA_SECICI_DUGMELERI = (("oyun-alani", "🍯 Oyun Alanı"), ("ogretici", "🎓 Öğretici"), ("rehber", "📚 Rehber"))


def sayfa_secici_html(aktif, adresler):
    """Üstteki seçim şeridi: Oyun Alanı · Öğretici · Rehber. 'aktif' o an açık olanın kimliğidir."""
    dugmeler = []
    for kimlik, etiket in SAYFA_SECICI_DUGMELERI:
        secili = ' aktif" aria-current="page' if kimlik == aktif else ""
        dugmeler.append(f'<a class="sayfa-dugmesi{secili}" id="sayfa-{kimlik}" '
                        f'href="{html_kacis.escape(adresler[kimlik], quote=True)}">{etiket}</a>')
    return ('<nav class="sayfa-secici" aria-label="Petek sayfaları">\n    <div class="sayfa-secici-grup">\n      '
            + "\n      ".join(dugmeler) + "\n    </div>\n  </nav>")


HTML_SABLONU = """<!DOCTYPE html>
<html lang="tr">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>🐝 Petek Programlama Dili - Canlı Oyun Alanı</title>
  <style>
    :root {
      --bg: #09090b;
      --card-bg: #18181b;
      --card-border: #27272a;
      --primary: #f59e0b;
      --primary-hover: #d97706;
      --text: #f4f4f5;
      --text-muted: #a1a1aa;
      --editor-bg: #121215;
      --console-bg: #0d0d10;
      --success: #10b981;
      --danger: #ef4444;
    }

    * { box-sizing: border-box; margin: 0; padding: 0; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; }
    body { background-color: var(--bg); color: var(--text); min-height: 100vh; display: flex; flex-direction: column; }

    header {
      background: var(--card-bg);
      border-bottom: 1px solid var(--card-border);
      padding: 12px 24px;
      display: flex;
      align-items: center;
      justify-content: space-between;
      flex-wrap: wrap;
      gap: 12px;
    }

    .brand {
      display: flex;
      align-items: center;
      gap: 12px;
    }

    .brand-icon {
      font-size: 28px;
      background: rgba(245, 158, 11, 0.15);
      width: 44px;
      height: 44px;
      display: flex;
      align-items: center;
      justify-content: center;
      border-radius: 10px;
      border: 1px solid rgba(245, 158, 11, 0.3);
    }

    .brand h1 { font-size: 20px; font-weight: 700; color: #fff; }
    .brand p { font-size: 12px; color: var(--text-muted); }

    .header-actions {
      display: flex;
      align-items: center;
      gap: 10px;
      flex-wrap: wrap;
    }

    select, button {
      background: #27272a;
      color: var(--text);
      border: 1px solid #3f3f46;
      border-radius: 8px;
      padding: 8px 14px;
      font-size: 14px;
      cursor: pointer;
      transition: all 0.2s;
    }

    select:focus, button:focus { outline: none; border-color: var(--primary); }

    button.btn-run {
      background: var(--primary);
      color: #000;
      font-weight: 600;
      border: none;
      display: flex;
      align-items: center;
      gap: 6px;
    }
    button.btn-run:hover { background: var(--primary-hover); }

    button.btn-izle {
      background: #0284c7;
      color: #fff;
      font-weight: 600;
      border: none;
      display: flex;
      align-items: center;
      gap: 6px;
    }
    button.btn-izle:hover { background: #0369a1; }

    .tab-btn {
      background: transparent;
      color: var(--text-muted);
      border: 1px solid transparent;
      padding: 4px 10px;
      font-size: 12px;
      font-weight: 600;
      border-radius: 6px;
      cursor: pointer;
      transition: all 0.2s;
    }
    .tab-btn:hover {
      background: rgba(255, 255, 255, 0.05);
      color: var(--text);
    }
    .tab-btn.active {
      background: #27272a;
      color: var(--primary);
      border-color: #3f3f46;
    }

    .izle-denetimler {
      display: flex;
      align-items: center;
      gap: 6px;
      padding: 8px 12px;
      background: rgba(255, 255, 255, 0.02);
      border-bottom: 1px solid var(--card-border);
      flex-wrap: wrap;
    }
    .izle-denetimler button {
      padding: 4px 10px;
      font-size: 12px;
    }

    .kapsam-kutu {
      background: #18181b;
      border: 1px solid var(--card-border);
      border-radius: 8px;
      overflow: hidden;
    }
    .kapsam-baslik {
      background: rgba(255, 255, 255, 0.03);
      padding: 6px 10px;
      font-size: 12px;
      font-weight: 700;
      border-bottom: 1px solid var(--card-border);
      display: flex;
      justify-content: space-between;
      align-items: center;
    }
    .degisken-kart {
      background: #121215;
      border: 1px solid var(--card-border);
      border-radius: 6px;
      padding: 6px 8px;
      font-size: 12px;
      transition: border-color 0.2s, background-color 0.2s;
    }
    .degisken-kart.degisti {
      border-color: var(--primary);
      background: rgba(245, 158, 11, 0.06);
    }
    .rozet-degisti {
      font-size: 10px;
      padding: 1px 6px;
      border-radius: 999px;
      background: rgba(245, 158, 11, 0.2);
      color: var(--primary);
      border: 1px solid var(--primary);
    }
    .rozet-sabit {
      font-size: 10px;
      padding: 1px 6px;
      border-radius: 999px;
      background: rgba(239, 68, 68, 0.15);
      color: #fca5a5;
      border: 1px solid rgba(239, 68, 68, 0.3);
    }
    .rozet-tur {
      font-size: 10px;
      padding: 1px 6px;
      border-radius: 999px;
      background: #27272a;
      color: #38bdf8;
    }

    main {
      flex: 1;
      display: grid;
      grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
      gap: 16px;
      padding: 16px;
      height: calc(100vh - 72px - var(--sayfa-secici-yuksekligi));
    }

    @media (max-width: 900px) {
      main { grid-template-columns: minmax(0, 1fr); height: auto; }
      .editor-container { min-height: 320px; }
      .right-panels { grid-template-rows: auto auto; }
      .canvas-container, #izle-kutusu { min-height: 360px; }
      .console-container { min-height: 160px; }
    }

    .panel {
      background: var(--card-bg);
      border: 1px solid var(--card-border);
      border-radius: 12px;
      display: flex;
      flex-direction: column;
      overflow: hidden;
    }

    .panel-header {
      padding: 10px 16px;
      background: rgba(255, 255, 255, 0.02);
      border-bottom: 1px solid var(--card-border);
      display: flex;
      align-items: center;
      justify-content: space-between;
      font-size: 13px;
      font-weight: 600;
      color: var(--text-muted);
    }

    .editor-container {
      position: relative;
      flex: 1;
      display: flex;
    }

    textarea#kod-alani {
      flex: 1;
      background: var(--editor-bg);
      color: #f8fafc;
      font-family: "JetBrains Mono", "Fira Code", Consolas, monospace;
      font-size: 14px;
      line-height: 1.6;
      padding: 16px;
      border: none;
      resize: none;
      outline: none;
      tab-size: 4;
      white-space: pre;
    }

    .right-panels {
      display: grid;
      grid-template-rows: minmax(0, 1fr) minmax(0, 1fr);
      gap: 16px;
      height: 100%;
      min-height: 0;
    }

    .canvas-container {
      flex: 1;
      background: #121215;
      display: flex;
      align-items: center;
      justify-content: center;
      overflow: hidden;
      position: relative;
    }

    .canvas-container svg {
      position: absolute;
      inset: 0;
      width: 100%;
      height: 100%;
    }

    .canvas-empty {
      color: #52525b;
      font-size: 14px;
      text-align: center;
      padding: 20px;
    }

    .console-container {
      flex: 1;
      background: var(--console-bg);
      padding: 14px;
      overflow-y: auto;
      font-family: "JetBrains Mono", Consolas, monospace;
      font-size: 13px;
      line-height: 1.6;
      white-space: pre-wrap;
    }

    .console-success { color: #a7f3d0; }
    .console-error { color: #fca5a5; }
    .console-empty { color: #52525b; font-style: italic; }

    .tag {
      font-size: 11px;
      padding: 2px 8px;
      border-radius: 999px;
      background: #27272a;
      color: #a1a1aa;
    }
__SAYFA_SECICI_CSS__
  </style>
</head>
<body>

  __SAYFA_SECICI__

  <header>
    <div class="brand">
      <div class="brand-icon">🐝</div>
      <div>
        <h1>Petek Canlı Oyun Alanı</h1>
        <p>Eğitim Odaklı Türkçe Programlama Dili (.bal)</p>
      </div>
    </div>

    <div class="header-actions">
      <select id="ornek-secici" onchange="ornekYukle(this.value)">
        <option value="altin_petek">🎨 Altın Petek Çizimi</option>
        <option value="merhaba">1. Merhaba Petek</option>
        <option value="arilar">3. 🐝 Eşzamanlı İşçi Arılar</option>
        <option value="kalip">4. 🏛️ Kalıplar ve Hücreler</option>
        <option value="akis">5. 🍯 Boru Hattı & Seçim</option>
        <option value="dosya_json">6. 📁 Dosya ve JSON</option>
      </select>
      <button onclick="koduTemizle()">Temizle</button>
      <button class="btn-izle" onclick="koduIzle()">🔍 Adım Adım İzle</button>
      <button class="btn-run" onclick="koduCalistir()">▶ Çalıştır (Ctrl+Enter)</button>
    </div>
  </header>

  <main>
    <!-- Sol Panel: Kod Editörü -->
    <div class="panel">
      <div class="panel-header">
        <div style="display: flex; align-items: center; gap: 8px;">
          <span>📝 PETEK KODU (.bal)</span>
          <span id="editor-aktif-satir" class="tag" style="display: none; background: rgba(245, 158, 11, 0.2); color: #f59e0b; border: 1px solid #f59e0b;">📍 Satır: -</span>
        </div>
        <span class="tag">Girinti Tabanlı (4 Boşluk)</span>
      </div>
      <div class="editor-container">
        <textarea id="kod-alani" spellcheck="false" placeholder="Petek kodunu buraya yaz..."></textarea>
      </div>
    </div>

    <!-- Sağ Panel: Arı Çizim & Kapsam Sekmeli + Konsol -->
    <div class="right-panels">
      <!-- Arı Çizim Canvası & Bellek Kapsam Görselleştirici -->
      <div class="panel" style="display: flex; flex-direction: column;">
        <div class="panel-header" style="padding: 6px 12px; gap: 8px;">
          <div style="display: flex; gap: 6px;">
            <button id="sekme-btn-cizim" class="tab-btn active" onclick="sekmeDegistir('cizim')">🎨 Canlı Arı Çizimi</button>
            <button id="sekme-btn-izle" class="tab-btn" onclick="sekmeDegistir('izle')">🧠 Bellek ve Kapsam</button>
          </div>
          <span id="sag-ust-durum" class="tag">Beklemede</span>
        </div>

        <!-- Sekme 1: Canvas Kutusu -->
        <div class="canvas-container" id="canvas-kutusu">
          <div class="canvas-empty">
            🌸 Henüz çizim yapılmadı.<br>
            <span style="font-size: 12px; color: #71717a;">Kodunda <code>petek_çiz()</code> veya <code>ileri()</code> çalıştır.</span>
          </div>
        </div>

        <!-- Sekme 2: Bellek ve Kapsam Görselleştirici -->
        <div id="izle-kutusu" style="display: none; flex-direction: column; flex: 1; height: 100%; overflow: hidden; background: #121215;">
          <!-- Adım Denetim Çubuğu -->
          <div class="izle-denetimler">
            <button onclick="ilkAdim()" title="İlk Adım">⏮ İlk</button>
            <button onclick="oncekiAdim()" title="Önceki Adım">◀ Önceki</button>
            <button id="btn-oynat" onclick="oynatDuraklat()" title="Oynat / Duraklat" style="min-width: 85px;">⏯ Oynat</button>
            <button onclick="sonrakiAdim()" title="Sonraki Adım">Sonraki ▶</button>
            <button onclick="sonAdim()" title="Son Adım">⏭ Son</button>
            <input type="range" id="adim-kaydirici" min="1" max="1" value="1" oninput="adimaGit(parseInt(this.value))" style="flex: 1; accent-color: var(--primary); cursor: pointer; min-width: 80px;">
            <span id="adim-gosterge" class="tag" style="min-width: 85px; text-align: center; font-weight: 600;">Adım 0 / 0</span>
          </div>

          <!-- Aktif Satır Bilgisi -->
          <div id="izle-aktif-satir" style="background: rgba(245, 158, 11, 0.08); border-bottom: 1px solid var(--card-border); padding: 6px 12px; font-size: 12px; display: flex; align-items: center; gap: 8px;">
            <span style="color: var(--primary); font-weight: 700;">📍 Satır <span id="izle-satir-no">-</span>:</span>
            <code id="izle-satir-kod" style="color: #f8fafc; font-family: monospace; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;">-</code>
          </div>

          <!-- Sınır Aşımı Uyarısı -->
          <div id="izle-sinir-uyari" style="display: none; background: rgba(239, 68, 68, 0.15); border-bottom: 1px solid rgba(239, 68, 68, 0.3); color: #fca5a5; padding: 6px 12px; font-size: 12px;">
            ⚠️ Maksimum izleme adımı sınırına (500 adım) ulaşıldı; sonraki adımlar kaydedilmedi.
          </div>

          <!-- Kapsam Kutuları Listesi -->
          <div id="kapsam-listesi" style="flex: 1; overflow-y: auto; padding: 12px; display: flex; flex-direction: column; gap: 12px;">
            <div style="color: #71717a; text-align: center; padding: 30px 10px; font-size: 13px;">
              🔍 Henüz izleme başlatılmadı.<br>
              Yukarıdaki <b>"🔍 Adım Adım İzle"</b> butonuna basarak programın adım adım bellek haritasını çıkarabilirsin.
            </div>
          </div>
        </div>
      </div>

      <!-- Konsol Çıktısı -->
      <div class="panel">
        <div class="panel-header">
          <span>💻 TERMİNAL & KONSOL ÇIKTISI</span>
          <span id="konsol-durum" class="tag">Hazır</span>
        </div>
        <div class="console-container" id="konsol-alani">
          <span class="console-empty">Program çalıştırıldığında çıktılar burada görüntülenecektir...</span>
        </div>
      </div>
    </div>
  </main>

  <script>
__PETEK_MOTOR_JS__
  </script>
  <script>
    const ornekler = __ORNEKLER_JSON__;
    let izlemeAdimlari = [];
    let mevcutAdim = 0;
    let oynatmaZamanlayicisi = null;
    let aktifSekme = 'cizim';
    // Sunucu yoksa (GitHub Pages gibi statik barındırma) ilk denemeden sonra her çalıştırma doğrudan gömülü motorla
    let sunucuYok = false;
    // Adım adım izlemenin kaydını Python yorumlayıcısı tutar: sunucusuz sayfada bu not hata gibi değil, bilgi olarak gösterilir
    const IZLE_SUNUCU_NOTU = "Adım adım izleme bilgisayarındaki Petek sunucusuyla çalışır: her adımın bellek kaydını Python yorumlayıcısı tutar. "
      + "Bu sayfa sunucusuz açıldı (GitHub Pages ya da dosyadan); kod çalıştırmak ve çizim burada da çalışır. "
      + "İzlemeyi denemek için bilgisayarında 'petek --web' (ya da 'python3 ana.py web') çalıştır.";

    function izleNotuHtml() {
      return '<div style="color: #7dd3fc; text-align: center; padding: 30px 10px; font-size: 13px; line-height: 1.6;">ℹ️ ' + escapeHtml(IZLE_SUNUCU_NOTU) + '</div>';
    }

    // Petek sunucusu /ornekler adresine JSON verir; statik barındırmada bu adres yoktur
    async function sunucuyuDenetle() {
      if (window.location.protocol !== 'file:') {
        try {
          const yanit = await fetch('/ornekler');
          if (yanit.ok) { await yanit.json(); return; }
        } catch (e) {}
      }
      sunucuYok = true;
      const izleDugmesi = document.querySelector('button.btn-izle');
      izleDugmesi.title = IZLE_SUNUCU_NOTU;
      izleDugmesi.style.opacity = '0.6';
      document.getElementById('kapsam-listesi').innerHTML = izleNotuHtml();
    }

    function sekmeDegistir(sekme) {
      aktifSekme = sekme;
      const btnCizim = document.getElementById('sekme-btn-cizim');
      const btnIzle = document.getElementById('sekme-btn-izle');
      const canvas = document.getElementById('canvas-kutusu');
      const izle = document.getElementById('izle-kutusu');

      if (sekme === 'cizim') {
        btnCizim.classList.add('active');
        btnIzle.classList.remove('active');
        canvas.style.display = 'flex';
        izle.style.display = 'none';
      } else {
        btnIzle.classList.add('active');
        btnCizim.classList.remove('active');
        canvas.style.display = 'none';
        izle.style.display = 'flex';
      }
    }

    function ornekYukle(anahtar) {
      if (ornekler[anahtar]) {
        document.getElementById('kod-alani').value = ornekler[anahtar].kod;
        koduCalistir(false);
      }
    }

    function koduTemizle() {
      oynatmayiDurdur();
      izlemeAdimlari = [];
      mevcutAdim = 0;
      document.getElementById('kod-alani').value = '';
      document.getElementById('konsol-alani').innerHTML = '<span class="console-empty">Konsol temizlendi.</span>';
      document.getElementById('canvas-kutusu').innerHTML = '<div class="canvas-empty">🌸 Çizim temizlendi.</div>';
      kapsamlariTemizle();
      const sagUstDurum = document.getElementById('sag-ust-durum');
      if (sagUstDurum) { sagUstDurum.innerText = 'Beklemede'; sagUstDurum.style.color = '#a1a1aa'; }
      const sinirUyari = document.getElementById('izle-sinir-uyari');
      if (sinirUyari) sinirUyari.style.display = 'none';
    }

    async function koduIzle() {
      sekmeDegistir('izle');
      await koduCalistir(true);
    }

    async function koduCalistir(izle = false) {
      oynatmayiDurdur();
      const kod = document.getElementById('kod-alani').value;
      const konsol = document.getElementById('konsol-alani');
      const canvas = document.getElementById('canvas-kutusu');
      const konsolDurum = document.getElementById('konsol-durum');
      const sagUstDurum = document.getElementById('sag-ust-durum');

      konsolDurum.innerText = 'Çalışıyor...';
      konsolDurum.style.color = '#f59e0b';
      if (!izle && aktifSekme === 'cizim') {
        sagUstDurum.innerText = 'Çalışıyor...';
        sagUstDurum.style.color = '#f59e0b';
      }

      if (window.location.protocol === 'file:' || sunucuYok) {
        calistirIstemci(kod, konsol, canvas, konsolDurum, sagUstDurum, izle);
        return;
      }

      let veri = null;
      try {
        const yanit = await fetch('/calistir', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ kod: kod, izle: izle })
        });
        veri = await yanit.json();

        if (izle) {
          izlemeAdimlari = veri.izleme || [];
          const sinirUyari = document.getElementById('izle-sinir-uyari');
          if (sinirUyari) {
            sinirUyari.style.display = veri.izle_sinir_asildi ? 'block' : 'none';
          }
          if (izlemeAdimlari.length > 0) {
            sagUstDurum.innerText = izlemeAdimlari.length + ' Adım';
            sagUstDurum.style.color = '#38bdf8';
            const kaydirici = document.getElementById('adim-kaydirici');
            kaydirici.min = 1;
            kaydirici.max = izlemeAdimlari.length;
            adimaGit(1);
          } else {
            sagUstDurum.innerText = 'Adım Yok';
            sagUstDurum.style.color = '#a1a1aa';
            kapsamlariTemizle();
          }
        }

        // Konsol güncelleme (izleme modunda değilse doğrudan yaz)
        if (veri.basarili) {
          if (!izle) {
            konsol.innerHTML = '<span class="console-success">' + (escapeHtml(veri.cikti) || '(Program başarıyla tamamlandı, çıktı yok)') + '</span>';
          }
          konsolDurum.innerText = 'Başarılı';
          konsolDurum.style.color = '#10b981';
        } else {
          if (!izle) {
            konsol.innerHTML = '<span class="console-error">' + escapeHtml(veri.hata) + '</span>\\n' + escapeHtml(veri.cikti);
          }
          konsolDurum.innerText = 'Hata';
          konsolDurum.style.color = '#ef4444';
        }

        // SVG Canvas güncelleme
        if (veri.cizim_svg && veri.cizim_svg.trim().length > 0) {
          canvas.innerHTML = veri.cizim_svg;
          if (!izle) {
            sagUstDurum.innerText = 'Çizildi';
            sagUstDurum.style.color = '#10b981';
          }
        } else {
          canvas.innerHTML = '<div class="canvas-empty">Bu betikte görsel çizim komutu bulunmuyor.</div>';
          if (!izle) {
            sagUstDurum.innerText = 'Çizim Yok';
            sagUstDurum.style.color = '#a1a1aa';
          }
        }

      } catch (e) {
        if (veri === null) sunucuYok = true;
        calistirIstemci(kod, konsol, canvas, konsolDurum, sagUstDurum, izle);
      }
    }

    function adimaGit(adimNo) {
      if (!izlemeAdimlari || izlemeAdimlari.length === 0) return;
      if (adimNo < 1) adimNo = 1;
      if (adimNo > izlemeAdimlari.length) adimNo = izlemeAdimlari.length;
      mevcutAdim = adimNo;

      const adim = izlemeAdimlari[adimNo - 1];

      // Denetimleri güncelle
      const kaydirici = document.getElementById('adim-kaydirici');
      if (kaydirici) kaydirici.value = adimNo;
      const gosterge = document.getElementById('adim-gosterge');
      if (gosterge) gosterge.innerText = `Adım ${adimNo} / ${izlemeAdimlari.length}`;

      // Aktif satır bandı
      const satirNoEl = document.getElementById('izle-satir-no');
      const satirKodEl = document.getElementById('izle-satir-kod');
      if (satirNoEl) satirNoEl.innerText = adim.satir || '-';
      if (satirKodEl) satirKodEl.innerText = adim.kod || '';

      // Sol kod alanında odaklanma ve rozet
      satiraOdaklan(adim.satir);

      // Konsol senkronizasyonu
      const konsol = document.getElementById('konsol-alani');
      if (konsol) {
        if (adim.cikti) {
          konsol.innerHTML = '<span class="console-success">' + escapeHtml(adim.cikti) + '</span>';
        } else {
          konsol.innerHTML = '<span class="console-empty">(Bu adımda henüz konsol çıktısı yok)</span>';
        }
      }

      // Kapsamları görselleştir
      kapsamlariRenderEt(adim.kapsamlar);
    }

    function ilkAdim() { oynatmayiDurdur(); adimaGit(1); }
    function oncekiAdim() { oynatmayiDurdur(); adimaGit(mevcutAdim - 1); }
    function sonrakiAdim() { oynatmayiDurdur(); adimaGit(mevcutAdim + 1); }
    function sonAdim() { oynatmayiDurdur(); adimaGit(izlemeAdimlari.length); }

    function oynatmayiDurdur() {
      if (oynatmaZamanlayicisi) {
        clearInterval(oynatmaZamanlayicisi);
        oynatmaZamanlayicisi = null;
        const btn = document.getElementById('btn-oynat');
        if (btn) btn.innerText = '⏯ Oynat';
      }
    }

    function oynatDuraklat() {
      const btn = document.getElementById('btn-oynat');
      if (oynatmaZamanlayicisi) {
        oynatmayiDurdur();
      } else {
        if (!izlemeAdimlari || izlemeAdimlari.length === 0) return;
        if (mevcutAdim >= izlemeAdimlari.length) {
          adimaGit(1);
        }
        if (btn) btn.innerText = '⏸ Durdur';
        oynatmaZamanlayicisi = setInterval(() => {
          if (mevcutAdim < izlemeAdimlari.length) {
            adimaGit(mevcutAdim + 1);
          } else {
            oynatmayiDurdur();
          }
        }, 700);
      }
    }

    function kapsamlariRenderEt(kapsamlar) {
      const kapsayici = document.getElementById('kapsam-listesi');
      if (!kapsayici) return;

      if (!kapsamlar || kapsamlar.length === 0) {
        kapsayici.innerHTML = '<div style="color: #71717a; text-align: center; padding: 20px; font-size: 13px;">Tanımlı değişken veya aktif kapsam bulunmuyor.</div>';
        return;
      }

      let html = '';
      for (const k of kapsamlar) {
        const baslikIkon = k.kuresel ? '🌐 Küresel Kapsam' : `📦 Yerel Kapsam — ${escapeHtml(k.ad)}`;
        const degSayisi = k.degiskenler ? k.degiskenler.length : 0;

        html += `<div class="kapsam-kutu">`;
        html += `  <div class="kapsam-baslik">`;
        html += `    <span style="color: #f8fafc;">${baslikIkon}</span>`;
        html += `    <span class="tag" style="font-size: 10px;">${degSayisi} değişken</span>`;
        html += `  </div>`;
        html += `  <div style="padding: 8px; display: flex; flex-direction: column; gap: 8px;">`;

        if (!k.degiskenler || k.degiskenler.length === 0) {
          html += `    <div style="color: #52525b; font-size: 11px; font-style: italic; padding: 4px;">Değişken tanımlanmamış</div>`;
        } else {
          for (const deg of k.degiskenler) {
            const degistiSinifi = deg.degisti ? 'degisti' : '';
            html += `    <div class="degisken-kart ${degistiSinifi}">`;
            html += `      <div style="display: flex; align-items: center; justify-content: space-between; gap: 6px; margin-bottom: 4px;">`;
            html += `        <div style="display: flex; align-items: center; gap: 6px; flex-wrap: wrap;">`;
            html += `          <span style="font-weight: 700; color: #f8fafc;">${escapeHtml(deg.ad)}</span>`;
            html += `          <span class="rozet-tur">${escapeHtml(deg.tur)}</span>`;
            if (deg.sabit) {
              html += `          <span class="rozet-sabit">🔒 sabit</span>`;
            }
            html += `        </div>`;
            if (deg.degisti) {
              html += `        <span class="rozet-degisti">✨ değişti</span>`;
            }
            html += `      </div>`;

            // Detay görselleştirme
            html += detayRenderEt(deg);

            html += `    </div>`;
          }
        }

        html += `  </div>`;
        html += `</div>`;
      }

      kapsayici.innerHTML = html;
    }

    function detayRenderEt(deg) {
      const d = deg.detay;
      if (!d || d.bicim === 'ilkel') {
        return `<div style="font-family: monospace; font-size: 12px; color: #fbbf24; word-break: break-all;">${escapeHtml(deg.temsil)}</div>`;
      }

      if (d.bicim === 'liste') {
        let ic = `<div style="font-size: 11px; color: #a1a1aa; margin-bottom: 3px;">Liste (${d.uzunluk} eleman):</div>`;
        ic += `<div style="display: flex; flex-wrap: wrap; gap: 4px;">`;
        for (const oge of d.ogeler) {
          ic += `<div style="background: #1c1917; border: 1px solid #44403c; border-radius: 4px; padding: 2px 6px; font-family: monospace; font-size: 11px;">`;
          ic += `  <span style="color: #a8a29e; font-size: 10px;">[${oge.indeks}]</span> `;
          ic += `  <span style="color: #fbbf24;">${escapeHtml(oge.deger)}</span>`;
          ic += `</div>`;
        }
        if (d.uzunluk > (d.ogeler ? d.ogeler.length : 0)) {
          ic += `<span style="color: #71717a; font-size: 11px; align-self: center;">... (+${d.uzunluk - d.ogeler.length} öğe)</span>`;
        }
        ic += `</div>`;
        return ic;
      }

      if (d.bicim === 'sozluk') {
        let ic = `<div style="font-size: 11px; color: #a1a1aa; margin-bottom: 3px;">Sözlük (${d.uzunluk} çift):</div>`;
        ic += `<div style="display: flex; flex-direction: column; gap: 2px; font-family: monospace; font-size: 11px;">`;
        for (const c of d.ciftler) {
          ic += `<div style="background: #1c1917; border: 1px solid #332d29; border-radius: 4px; padding: 2px 6px; display: flex; justify-content: space-between; gap: 4px;">`;
          ic += `  <span style="color: #60a5fa;">${escapeHtml(c.anahtar)}</span>`;
          ic += `  <span style="color: #71717a;">⟶</span>`;
          ic += `  <span style="color: #fbbf24;">${escapeHtml(c.deger)}</span>`;
          ic += `</div>`;
        }
        if (d.uzunluk > (d.ciftler ? d.ciftler.length : 0)) {
          ic += `<span style="color: #71717a; font-size: 11px;">... (+${d.uzunluk - d.ciftler.length} çift)</span>`;
        }
        ic += `</div>`;
        return ic;
      }

      if (d.bicim === 'hucre') {
        let ic = `<div style="font-size: 11px; color: #c084fc; font-weight: 600; margin-bottom: 3px;">🏛️ ${escapeHtml(d.kalip)} Hücresi:</div>`;
        ic += `<div style="display: flex; flex-direction: column; gap: 2px; font-family: monospace; font-size: 11px;">`;
        for (const a of d.alanlar) {
          ic += `<div style="background: #1c1917; border: 1px solid #3b2d54; border-radius: 4px; padding: 2px 6px; display: flex; justify-content: space-between; gap: 4px;">`;
          ic += `  <span style="color: #e9d5ff;">.${escapeHtml(a.ad)}</span>`;
          ic += `  <span style="color: #71717a;">=</span>`;
          ic += `  <span style="color: #fbbf24;">${escapeHtml(a.deger)}</span>`;
          ic += `</div>`;
        }
        ic += `</div>`;
        return ic;
      }

      return `<div style="font-family: monospace; font-size: 12px; color: #fbbf24;">${escapeHtml(deg.temsil)}</div>`;
    }

    function satiraOdaklan(satirNo) {
      const textarea = document.getElementById('kod-alani');
      const rozet = document.getElementById('editor-aktif-satir');
      if (rozet) {
        if (satirNo) {
          rozet.style.display = 'inline-block';
          rozet.innerText = '📍 Satır: ' + satirNo;
        } else {
          rozet.style.display = 'none';
        }
      }
      if (!satirNo || !textarea) return;
      const satirlar = textarea.value.split('\\n');
      if (satirNo <= satirlar.length) {
        let baslangic = 0;
        for (let i = 0; i < satirNo - 1; i++) {
          baslangic += satirlar[i].length + 1;
        }
        let bitis = baslangic + satirlar[satirNo - 1].length;
        textarea.focus();
        textarea.setSelectionRange(baslangic, bitis);
      }
    }

    function kapsamlariTemizle() {
      const k = document.getElementById('kapsam-listesi');
      if (k) {
        k.innerHTML = sunucuYok ? izleNotuHtml() : '<div style="color: #71717a; text-align: center; padding: 30px 10px; font-size: 13px;">🔍 Henüz izleme başlatılmadı.<br>Yukarıdaki <b>"🔍 Adım Adım İzle"</b> butonuna basarak programın adım adım bellek haritasını çıkarabilirsin.</div>';
      }
      const satirNoEl = document.getElementById('izle-satir-no');
      const satirKodEl = document.getElementById('izle-satir-kod');
      if (satirNoEl) satirNoEl.innerText = '-';
      if (satirKodEl) satirKodEl.innerText = '-';
      satiraOdaklan(null);
    }

    function calistirIstemci(kod, konsol, canvas, konsolDurum, sagUstDurum, izle = false) {
      if (izle) {
        document.getElementById('kapsam-listesi').innerHTML = izleNotuHtml();
        konsolDurum.innerText = 'Hazır';
        konsolDurum.style.color = '';
        sagUstDurum.innerText = 'Sunucu gerekir';
        sagUstDurum.style.color = '#7dd3fc';
        return;
      }

      const veri = window.PetekMotoru.calistir(kod);

      if (veri.destek === false) {
        konsol.innerHTML = `<div style="color: #fca5a5; font-weight: 500;">${escapeHtml(veri.hata)}</div>`;
        konsolDurum.innerText = 'Desteklenmiyor (Çevrimdışı)';
        konsolDurum.style.color = '#fca5a5';
        canvas.innerHTML = '<div class="canvas-empty">Bu betik çevrimdışı motorda çalıştırılamıyor.</div>';
        sagUstDurum.innerText = 'Desteklenmiyor (Çevrimdışı)';
        sagUstDurum.style.color = '#fca5a5';
        return;
      }

      if (veri.basarili) {
        konsol.innerHTML = '<span class="console-success">' + (escapeHtml(veri.cikti) || '(Program başarıyla tamamlandı, çıktı yok)') + '</span>';
        konsolDurum.innerText = 'Çevrimdışı';
        konsolDurum.style.color = '#38bdf8';
      } else {
        konsol.innerHTML = '<span class="console-error">' + escapeHtml(veri.hata) + '</span>' + (veri.cikti ? '\\n' + escapeHtml(veri.cikti) : '');
        konsolDurum.innerText = 'Hata (Çevrimdışı)';
        konsolDurum.style.color = '#ef4444';
      }

      if (veri.cizim_svg && veri.cizim_svg.trim().length > 0) {
        canvas.innerHTML = veri.cizim_svg;
        sagUstDurum.innerText = 'Çizildi (Çevrimdışı)';
        sagUstDurum.style.color = '#38bdf8';
      } else {
        canvas.innerHTML = '<div class="canvas-empty">Bu betikte görsel çizim komutu bulunmuyor.</div>';
        sagUstDurum.innerText = 'Çizim Yok';
        sagUstDurum.style.color = '#a1a1aa';
      }
    }

    function escapeHtml(str) {
      if (!str) return '';
      return str.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
    }

    // Kısayol: Ctrl+Enter veya Cmd+Enter ile çalıştır
    document.getElementById('kod-alani').addEventListener('keydown', function(e) {
      if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') {
        e.preventDefault();
        koduCalistir(false);
      }
      if (e.key === 'Tab') {
        e.preventDefault();
        const start = this.selectionStart;
        const end = this.selectionEnd;
        this.value = this.value.substring(0, start) + "    " + this.value.substring(end);
        this.selectionStart = this.selectionEnd = start + 4;
      }
    });

    // Başlangıçta ilk örneği yükle
    window.onload = async function() {
      await sunucuyuDenetle();
      ornekYukle('altin_petek');
    };
  </script>
</body>
</html>
"""


class PetekThreadingHTTPServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def process_request(self, request, client_address):
        # Program istek iş parçacığında çalışır: sonsuz özyineleme sunucuyu düşürmesin
        with genis_c_yigini():
            super().process_request(request, client_address)


class PetekHttpIsleyici(BaseHTTPRequestHandler):
    # Yavaş ya da yarım gönderilen isteklerin iş parçacığını süresiz tutmasını önler (soket okuma zaman aşımı)
    timeout = 15

    def _hata_govdesi(self, durum_kodu, mesaj):
        self._json_yanit_gonder(durum_kodu, {
            "basarili": False,
            "hata": mesaj,
            "cikti": "",
            "cizim_svg": "",
            "izleme": [],
            "izle_sinir_asildi": False
        })

    def _ayni_kaynak_mi(self):
        """Tarayıcı başka bir siteden istek gönderiyorsa (Origin farklıysa) reddedilir (CSRF önlemi)."""
        koken = self.headers.get("Origin")
        if not koken:
            return True
        konak = self.headers.get("Host", "")
        p = urlparse(koken)
        return p.scheme in ("http", "https") and p.netloc == konak

    def _json_yanit_gonder(self, durum_kodu, veri):
        yanit_bayt = json.dumps(veri, ensure_ascii=False).encode("utf-8")
        self.send_response(durum_kodu)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(yanit_bayt)))
        self.end_headers()
        self.wfile.write(yanit_bayt)

    def _json_post_govde_oku(self):
        """POST isteğinin gövdesini Content-Length ve UTF-8 sınır kontrolleriyle okur ve JSON olarak ayrıştırır.

        Yalnız aynı kaynaktan gelen 'application/json' istekler kabul edilir: başka bir sitenin ön denetimsiz
        (text/plain) isteğiyle yerelde kod çalıştırılamaz."""
        if not self._ayni_kaynak_mi():
            self._hata_govdesi(403, "Başka bir siteden gelen istek reddedildi.")
            return None
        cl_header = self.headers.get("Content-Length")
        try:
            if cl_header is None:
                raise ValueError()
            uzunluk = int(cl_header)
            if uzunluk < 0:
                raise ValueError()
        except (ValueError, TypeError):
            self._json_yanit_gonder(400, {
                "basarili": False,
                "hata": "Geçersiz Content-Length başlığı.",
                "cikti": "",
                "cizim_svg": "",
                "izleme": [],
                "izle_sinir_asildi": False
            })
            return None

        if uzunluk > WEB_ISTEK_SINIRI:
            self._json_yanit_gonder(413, {
                "basarili": False,
                "hata": "İstek gövdesi izin verilen 1 MB sınırını aşıyor.",
                "cikti": "",
                "cizim_svg": "",
                "izleme": [],
                "izle_sinir_asildi": False
            })
            return None

        icerik_turu = (self.headers.get("Content-Type") or "").split(";")[0].strip().lower()
        if icerik_turu != "application/json":
            self._hata_govdesi(415, "İstek gövdesi JSON olmalıdır (Content-Type: application/json).")
            return None
        try:
            govde = self.rfile.read(uzunluk).decode("utf-8")
        except UnicodeDecodeError:
            self._json_yanit_gonder(400, {
                "basarili": False,
                "hata": "İstek gövdesi UTF-8 olarak çözülemedi.",
                "cikti": "",
                "cizim_svg": "",
                "izleme": [],
                "izle_sinir_asildi": False
            })
            return None

        try:
            istek = json.loads(govde)
            if not isinstance(istek, dict):
                self._json_yanit_gonder(400, {
                    "basarili": False,
                    "hata": "İstek gövdesi geçerli bir JSON nesnesi olmalıdır.",
                    "cikti": "",
                    "cizim_svg": "",
                    "izleme": [],
                    "izle_sinir_asildi": False
                })
                return None
            return istek
        except json.JSONDecodeError:
            self._hata_govdesi(400, "İstek gövdesi geçerli bir JSON metni değil.")
            return None

    def do_GET(self):
        yol = urlparse(self.path).path
        if yol in ("/", "/index.html", "/petek_oyun_alani.html"):
            html = oyun_alani_html_uret()
            html_bayt = html.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(html_bayt)))
            self.end_headers()
            self.wfile.write(html_bayt)
        elif yol in ("/ogretici", "/ogretici.html", "/tutorial", "/docs/ogretici.html"):
            from petek.ogretici import ogretici_html_uret
            html = ogretici_html_uret()
            html_bayt = html.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(html_bayt)))
            self.end_headers()
            self.wfile.write(html_bayt)
        elif yol in ("/ogretici/veri", "/ogretici/veri.json"):
            from petek.ogretici import dersler_ozeti, dokumantasyon_listesi
            veri = {
                "dersler": dersler_ozeti(),
                "dokumantasyon": dokumantasyon_listesi()
            }
            self._json_yanit_gonder(200, veri)
        elif yol == "/ornekler":
            self._json_yanit_gonder(200, ORNEKLER)
        else:
            self.send_response(404)
            self.end_headers()

    def do_POST(self):
        yol = urlparse(self.path).path
        if yol == "/calistir":
            istek = self._json_post_govde_oku()
            if istek is None:
                return
            kod = str(istek.get("kod", ""))
            izle = bool(istek.get("izle", False))
            sonuc = petek_kodu_calistir(kod, izle=izle)
            self._json_yanit_gonder(200, sonuc)
        elif yol == "/ogretici/dogrula":
            istek = self._json_post_govde_oku()
            if istek is None:
                return
            if not isinstance(istek, dict) or "ders_id" not in istek:
                self._json_yanit_gonder(400, {
                    "gecti": False,
                    "mesaj": "Geçersiz istek: 'ders_id' alanı zorunludur.",
                    "sonuc": None
                })
                return
            from petek.ogretici import ogretici_kodu_dogrula
            ders_id = str(istek["ders_id"])
            kod = str(istek.get("kod", ""))
            dogrulama_sonucu = ogretici_kodu_dogrula(ders_id, kod)
            self._json_yanit_gonder(200, dogrulama_sonucu)
        else:
            self.send_response(404)
            self.end_headers()

    def log_message(self, format, *args):
        # Konsolu sessiz tut
        return


def basamak_sinirini_geri_koy():
    """Oyun alanında Python'un tam sayı ↔ metin basamak sınırını geri koyar: dev bir sayının metne
    çevrilmesi tek parça sürer ve zaman sınırını aşabilir (Petek paketi bu sınırı kaldırır)."""
    if hasattr(sys, "set_int_max_str_digits"):
        sys.set_int_max_str_digits(getattr(sys.int_info, "default_max_str_digits", 4300))


def sunucu_baslat(port=8080, tarayici_ac=True, baslangic_yolu="/"):
    """Petek Web HTTP sunucusunu başlatır (yalnızca bu bilgisayardan erişilebilir)."""
    basamak_sinirini_geri_koy()
    sunucu = None
    son_hata = None
    son_port = min(port + 9, 65535)
    for deneme_portu in range(port, son_port + 1):  # port meşgulse sonrakileri dene
        try:
            sunucu = PetekThreadingHTTPServer(("127.0.0.1", deneme_portu), PetekHttpIsleyici)
            port = deneme_portu
            break
        except OSError as e:
            son_hata = e
    if sunucu is None:
        print(f"{boya('[Hata]', '1;31', renkli_mi())} Web sunucusu başlatılamadı ({port}–{son_port} bağlantı noktaları): "
              f"{istisna_turkce(son_hata)}", file=sys.stderr)
        sys.exit(1)

    if not baslangic_yolu.startswith("/"):
        baslangic_yolu = "/" + baslangic_yolu
    yol_eki = baslangic_yolu if baslangic_yolu != "/" else ""
    url = f"http://127.0.0.1:{port}{yol_eki}"
    baslik = "Öğretici" if "ogretici" in baslangic_yolu else "Oyun Alanı"
    print(f"\n🐝 [Petek Web {baslik}] Sunucu başlatıldı: {url}")
    print("   Durdurmak için Ctrl+C tuşlarına bas.\n")

    if tarayici_ac:
        try:
            webbrowser.open(url)
        except Exception:
            pass

    try:
        sunucu.serve_forever()
    except KeyboardInterrupt:
        print("\n🍯 Sunucu güvenle kapatıldı.")
        sunucu.server_close()


def oyun_alani_html_uret():
    """Canlı Oyun Alanı HTML metnini örnekler ve çevrimdışı güvenli motorla birlikte üretir."""
    from petek.ogretici import motor_js_uret
    ornekler_json = json.dumps(ORNEKLER, ensure_ascii=False).replace("</", "<\\/")
    secici = sayfa_secici_html("oyun-alani", {
        "oyun-alani": "#", "ogretici": "docs/ogretici.html#ogretici", "rehber": "docs/ogretici.html#rehber"})
    return (HTML_SABLONU.replace("__SAYFA_SECICI_CSS__", SAYFA_SECICI_CSS).replace("__SAYFA_SECICI__", secici)
            .replace("__ORNEKLER_JSON__", ornekler_json).replace("__PETEK_MOTOR_JS__", motor_js_uret()))


def statik_oyun_alani_olustur(hedef_yol="petek_oyun_alani.html"):
    """Dışa aktarılabilir bağımsız tek parça HTML dosyası üretir."""
    html = oyun_alani_html_uret()
    with open(hedef_yol, "w", encoding="utf-8") as f:
        f.write(html)
    return os.path.abspath(hedef_yol)


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1].isdigit() else 8080
    sunucu_baslat(port=port)
