#!/usr/bin/env python3
"""Eklenti simgesini (eklenti-ikon.png) .bal dosya simgesinden (petek-ikon.svg) üretir.

Dosya simgesi Gezgin'deki 16 piksellik görünüm için geniş kenar boşluğuyla çizilir. Eklenti listesinde
küçük kalmasın diye eklenti simgesi aynı çizimi kareye sıkıca kırpar. Simge değişince yeniden çalıştır:

    python3 editor/vscode-petek/images/eklenti_ikonu_uret.py

Inkscape 1.x gerekir. VS Code eklenti simgesi PNG olmalıdır (en az 128 x 128 piksel).
"""
import os
import shutil
import subprocess
import sys
from pathlib import Path

DIZIN = Path(__file__).resolve().parent
KAYNAK = DIZIN / "petek-ikon.svg"
HEDEF = DIZIN / "eklenti-ikon.png"
BOYUT = 256   # piksel: yüksek çözünürlüklü ekranlar için 128'in iki katı
PAY = 0.06    # çizimin her yanında bırakılan boşluk, kare kenarının oranı olarak


def cizim_siniri(inkscape):
    """Çizimin görünen sınır kutusu (x, y, genişlik, yükseklik). Sorgunun ilk satırı belgenin köküdür."""
    cikti = subprocess.run([inkscape, "--query-all", str(KAYNAK)],
                           capture_output=True, text=True, check=True).stdout
    return tuple(float(deger) for deger in cikti.splitlines()[0].split(",")[1:5])


def main():
    inkscape = shutil.which("inkscape")
    if not inkscape:
        sys.exit("Inkscape bulunamadı. Eklenti simgesini üretmek için Inkscape 1.x kur.")
    x, y, genislik, yukseklik = cizim_siniri(inkscape)
    kenar = max(genislik, yukseklik) / (1 - 2 * PAY)
    orta_x, orta_y = x + genislik / 2, y + yukseklik / 2
    alan = ":".join(f"{v:.3f}" for v in (orta_x - kenar / 2, orta_y - kenar / 2,
                                          orta_x + kenar / 2, orta_y + kenar / 2))
    # Inkscape alanı yerel sayı biçimiyle okur (Türkçede ondalık ayırıcı virgül); okuyamayınca da
    # 0 koduyla çıkar. Bu yüzden sayı yereli C yapılır ve dosyanın yazıldığı ayrıca denetlenir.
    ortam = {ad: deger for ad, deger in os.environ.items() if ad != "LC_ALL"}
    ortam["LC_NUMERIC"] = "C"
    HEDEF.unlink(missing_ok=True)
    sonuc = subprocess.run([inkscape, str(KAYNAK), "--export-type=png", f"--export-filename={HEDEF}",
                            f"--export-area={alan}", f"--export-width={BOYUT}", f"--export-height={BOYUT}",
                            "--export-background-opacity=0"], capture_output=True, text=True, env=ortam)
    if sonuc.returncode != 0 or not HEDEF.is_file():
        sys.exit(f"Inkscape simgeyi yazamadı:\n{sonuc.stderr.strip()}")
    print(f"{HEDEF.name}: {BOYUT} x {BOYUT} piksel, alan {alan}")


if __name__ == "__main__":
    main()
