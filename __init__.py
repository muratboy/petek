"""
Petek - Eğitim Odaklı Türkçe Programlama Dili (.bal)
"""

import os
import sys
import importlib.util

__version__ = "0.7.0"

# Petek'te tam sayılar sınırsızdır: Python'un tam sayı ↔ metin basamak sınırı (3.11+, 4300) kaldırılır.
# Ağdan gelen kodu çalıştıran web oyun alanı sınırı geri koyar (web.sunucu_baslat).
if hasattr(sys, "set_int_max_str_digits"):
    sys.set_int_max_str_digits(0)

_dizin = os.path.dirname(os.path.abspath(__file__))

# Paket adından bağımsız içe aktarma: 'petek' sys.modules içinde değilse kaydet
if "petek" not in sys.modules:
    spec = importlib.util.spec_from_file_location(
        "petek",
        os.path.join(_dizin, "__init__.py"),
        submodule_search_locations=[_dizin],
    )
    if spec and spec.loader:
        modul = importlib.util.module_from_spec(spec)
        sys.modules["petek"] = modul
        if __name__ != "petek":
            spec.loader.exec_module(modul)

