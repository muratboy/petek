# Kurulum

Petek saf Python ile yazılmıştır: çalıştırmak için **Python 3.10 ya da üstü** yeter, başka bir Python paketi gerekmez. Yerel koda derleme ve editör desteği gibi ek özellikler isteğe bağlı bileşenler ister.

## Gereksinimler

| Bileşen | Gerekli mi? | Ne için |
|---|---|---|
| Python 3.10+ | **Evet** | Petek'in kendisi: yorumlayıcı, kabuk, öğretici, oyun alanı, defter, denetleyici, dil sunucusu |
| C derleyicisi (`gcc` ya da `clang`) | İsteğe bağlı | [`petek derle`](DERLEME.md) ile yerel koda derleme |
| libmpdec | İsteğe bağlı | Derlenmiş programlarda ondalıklı sayıları yorumlayıcıyla birebir hesaplama |
| libgc (Boehm GC) | İsteğe bağlı | Derlenmiş programlarda kullanılmayan belleği çalışırken geri kazanma |
| VS Code ya da VSCodium | İsteğe bağlı | Renklendirme, dil sunucusu, Test Gezgini ve defter görünümü sunan eklenti |
| Node.js | Yalnız geliştirme | Tarayıcı motorunun ve eklentinin testleri |

Python sürümünü öğrenmek için: `python3 --version`.

## 1. Petek'i indir

Depoyu GitHub sayfasından **Code → Download ZIP** ile indirip aç ya da `git` ile klonla:

```bash
git clone https://github.com/muratboy/petek.git
cd petek
```

## 2. Çalıştır: iki yol

### Kurmadan çalıştırmak

Deponun klasöründe `petek` yerine `python3 ana.py` yazarak her şeyi kurulum yapmadan kullanabilirsin:

```bash
python3 ana.py --sürüm
python3 ana.py ornekler/01_merhaba.bal
python3 ana.py                     # etkileşimli kabuk
```

### `petek` komutunu kurmak

Her klasörden `petek` diye çalıştırmak için paketi kur. Önerilen yol, Petek'i kendine ait bir ortama kuran `pipx`'tir:

```bash
pipx install .
petek --sürüm
```

`pipx` yoksa bir sanal ortam kullan:

```bash
python3 -m venv .venv
. .venv/bin/activate               # Windows: .venv\Scripts\activate
python3 -m pip install .
petek --sürüm
```

Petek'in kendisini geliştiriyorsan düzenlenebilir kurulum yap; kaynakta yaptığın değişiklik yeniden kurmadan geçerli olur:

```bash
python3 -m pip install -e .
```

## 3. Kurulumu doğrula

```bash
petek --sürüm                      # Petek 0.8.0
petek ornekler/01_merhaba.bal      # ilk örnek program
petek test ornekler/               # örneklerin sınamaları
```

Her şey yolundaysa sıradaki adım: [12 derslik öğretici](OGRETICI.md) (`petek ogretici`) ya da [Dil Rehberi](DIL_REHBERI.md).

## Derleyici için isteğe bağlı bileşenler

`petek derle` bir C derleyicisi ister. Ondalıklı sayı kullanan programlar ayrıca libmpdec'e bağlanır; yalnız tam sayı kullananlar bağlanmaz. libgc kuruluysa `petek derle` onu kendiliğinden bulur ve kullanır.

| Dağıtım | C derleyicisi | libmpdec | libgc |
|---|---|---|---|
| Debian, Ubuntu | `build-essential` | `libmpdec-dev` | `libgc-dev` |
| Fedora | `gcc` | `mpdecimal-devel` | `gc-devel` |
| Arch, Manjaro | `base-devel` | `mpdecimal` | `gc` |

Örneğin Debian ya da Ubuntu'da:

```bash
sudo apt install build-essential libmpdec-dev libgc-dev
```

macOS'ta C derleyicisi `xcode-select --install`, kütüphaneler Homebrew ile gelir (`brew install mpdecimal bdw-gc`). Derleyici Linux'ta sınanmaktadır. Kütüphaneler derleyicinin aramadığı bir yerdeyse `CPATH` (başlık dosyaları) ve `LIBRARY_PATH` (kütüphaneler) ortam değişkenleriyle gösterilebilir.

Derlemeyi denemek için:

```bash
echo 'yazdır(0.1 + 0.2)' > deneme.bal
petek derle deneme.bal && ./deneme      # 0.3
```

libmpdec yoksa `petek derle` bunu açıkça söyler; o zaman paketi kur ya da `--hızlı-gerçek` seçeneğiyle donanımın `double` türünü kullan. libgc'nin neden önemli olduğu ve ölçümler: [Derleme → Bellek](DERLEME.md#bellek).

## Editör desteği

### VS Code ve VSCodium

`editor/vscode-petek` klasöründeki eklenti; sözdizimi ve anlamsal renklendirme, iki renk teması, `.bal` ve `.defter` dosya simgeleri, kod parçacıkları, dil sunucusu (tanılama, tamamlama, tanıma git, yeniden adlandırma, hızlı düzeltme...), Test Gezgini, defter görünümü ve çalıştır/derle düğmeleri sunar. Ek bir bağımlılık gerektirmez. Deponun kök klasöründeyken eklentiyi editörün eklenti klasörüne bağla:

```bash
# VS Code
ln -sfn "$(pwd)/editor/vscode-petek" ~/.vscode/extensions/petek.petek-dili-0.1.0
# VSCodium
ln -sfn "$(pwd)/editor/vscode-petek" ~/.vscode-oss/extensions/petek.petek-dili-0.1.0
```

Sonra editörde `Ctrl+Shift+P` → **Developer: Reload Window**. Renk teması için `Ctrl+K Ctrl+T` → **Petek Koyu** ya da **Petek Açık**.

Petek'i güncellediğinde (ör. `git pull`) dil sunucusu kendiliğinden yeniden başlar. Eklentinin kendisi değiştiyse pencereyi yeniden yükle.

Eklenti `petek` komutunu kullanır. Petek'i kurmadıysan ya da `petek` yolda (PATH) değilse ayarlara depodaki çalıştırıcıyı yaz:

```json
"petek.sunucu.komut": ["python3", "/tam/yol/petek/ana.py", "lsp"]
```

Bütün özellikler ve ayarlar: [eklentinin belgesi](../editor/vscode-petek/README.md).

### Diğer editörler

Dil Sunucusu Protokolü (LSP) destekleyen her editör `petek lsp` komutunu kullanabilir: dosya uzantısı `.bal`, dil adı `petek`, sunucu standart girdi/çıktıdan konuşur. Örneğin Neovim (0.8 ve üstü) için `init.lua`:

```lua
vim.filetype.add({ extension = { bal = "petek" } })
vim.api.nvim_create_autocmd("FileType", {
  pattern = "petek",
  callback = function(olay)
    vim.lsp.start({ name = "petek", cmd = { "petek", "lsp" }, root_dir = vim.fs.dirname(olay.file) })
  end,
})
```

Yalnız sözdizimi hatalarını görmek istersen istemcinin başlatma seçeneklerinde `{"denetim": false}` gönder.

## Sorun giderme

| Belirti | Çözüm |
|---|---|
| `pip install` **externally-managed-environment** hatası veriyor | Dağıtımın sistem Python'una paket kurmayı engelliyor. `pipx install .` ya da bir sanal ortam kullan ([yukarıda](#petek-komutunu-kurmak)). |
| `petek: komut bulunamadı` | `pipx ensurepath` çalıştırıp terminali yeniden aç, ya da sanal ortamı etkinleştir. Kurmadan da çalışabilirsin: `python3 ana.py`. |
| Python sürümü 3.10'dan eski | Dağıtımının paket yöneticisinden daha yeni bir Python kur. |
| Türkçe harfler ya da arı simgesi bozuk görünüyor | Terminalin UTF-8 kullanmalı (`locale` çıktısında `UTF-8` görünmeli). |
| `petek derle`: **C derleyicisi bulunamadı** | `gcc` ya da `clang` kur ([tablo](#derleyici-için-isteğe-bağlı-bileşenler)). |
| `petek derle`: **libmpdec gerekiyor ama bulunamadı** | libmpdec paketini kur ya da `petek derle program.bal --hızlı-gerçek` kullan. |
| Editör geçerli koda kırmızı çizgi çekiyor, yeni bir yapıyı tanımıyor | Dil sunucusu eski sürümle çalışıyor olabilir. Durum çubuğundaki **Petek** öğesine tıkla (sunucu yeniden başlar) ya da **Developer: Reload Window** çalıştır. |
| `Petek İç Hatası` iletisi | Bu Petek'in kendi hatasıdır. `PETEK_HATA_AYIKLA=1 petek program.bal` ile ayrıntıyı alıp bildir ([Katkı](../CONTRIBUTING.md)). |
