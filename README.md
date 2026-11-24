# Apk Signer V2.4.1
<p align="center">
  <img src="https://img.shields.io/badge/Shell-Bash-4EAA25?style=for-the-badge&logo=gnubash&logoColor=white" alt="Bash"/>
  <img src="https://img.shields.io/badge/Termux-Android-000000?style=for-the-badge&logo=android&logoColor=3DDC84" alt="Termux"/>
  <img src="https://img.shields.io/badge/Linux-Compatible-FCC624?style=for-the-badge&logo=linux&logoColor=black" alt="Linux"/>
  <img src="https://img.shields.io/badge/License-MIT-blue?style=for-the-badge" alt="MIT License"/>
  <img src="https://img.shields.io/badge/version-2.4.1-22c55e?style=for-the-badge" alt="Version 2.4.1"/>
</p>

Tools Bash interaktif buat lu yang males ngetik command `apksigner` atau `keytool` panjang-panjang pas lagi ngoprek APK. Udah support full skema signature **V1 sampai V4**, bikin keystore custom (JKS/PKCS12/BKS), **key rotation (V3.1)**, sampai verifikasi APK otomatis. Gas jalan mulus di **Termux** (Android) maupun **Linux**!

---

## ✨ Fitur Unggulan

| Menu / Fitur | Penjelasan Singkat |
|------|--------|
| **[1] Buat Keystore** | Bikin `.jks` / `.p12` / `.bks` pake RSA, EC (pilih curve), atau DSA — tinggal isi, gak ribet |
| **[2] Sign APK** | Bebas racik kombinasi V1 / V2 / V3 / V4 sesuka lu |
| **[3] Sign V3.1** | Key rotation pake 2 keystore (cocok buat ganti key tanpa uninstall app lama) |
| **[4] Verifikasi APK** | Cek keaslian signature V1–V3.1 + auto-deteksi file `.idsig` (V4) |
| **[5] Sign V4** | Khusus signing V4 (incremental install Android 11+) lengkap sama kombonya |
| **[6] V3.1 + V4** | Paket komplit rotasi keystore + generate `.idsig` V4 sekali jalan |
| **⚡ Dual Mode (Menu + CLI)** | Ketik `apksigner` doang masuk menu interaktif; ketik `apksigner verify app.apk` langsung diterusin ke binary asli! |
| **🧹 Auto Strip Signature** | Deteksi & babat `META-INF` lama sebelum sign biar gak bentrok pas dicek di MT Manager dkk |
| **🔒 DN Escape & Clean Path** | Aman pake spasi, koma, tanda kurung di DN, plus tahan copy-paste path berkutip (`"..."`) |
| **⏳ Smart Spinner** | Loading rapi, otomatis nge-highlight merah `Warning:` / `WARNING:`, & bersih otomatis kalau di-`Ctrl+C` |

---

## 🔧 Changelog

### v2.4.1
- **Fix** Benerin bug *stuck loading* `[-]` (infinite self-call) waktu script dipasang langsung pake nama `apksigner` — sekarang ada deteksi `is_custom_wrapper` biar gak manggil dirinya sendiri di background
- **New** Tambah variabel `CUSTOM_APKSIGNER_BIN` di paling atas `sign.sh` — default tetep ngecek `apksigner` asli dulu, kalau gak ada (atau ketimpa wrapper) otomatis fallback ke `apksignerr` / nama custom lu
- **New** Dual Mode (CLI Passthrough) — kalau dipanggil pake argumen (contoh: `apksigner verify app.apk`), otomatis dilempar ke binary `apksigner` asli tanpa buka menu
- **Fix** `setup-terminal.sh` sekarang pinter: kalau lu install sebagai `apksigner`, binary `apksigner` bawaan Termux/Linux gak bakal kehapus, tapi otomatis di-backup dulu jadi `apksignerr`
- **Fix** Deteksi V1 di menu `[4]` sekarang ngecek file signature asli `META-INF/*.(SF|RSA|DSA|EC)` (sebelumnya cuma cek `MANIFEST.MF` yang kadang tetep nongol walau V1 mati)
- **Improve** Highlight merah sekarang nangkep `WARNING:` huruf gede dari `apksigner`, auto-strip tanda kutip pas input path APK/keystore, plus auto-cleanup proses & temp file kalau di-`Ctrl+C`

### v2.4 (Beta)
- **New** Auto-strip signature lama — sebelum signing, script deteksi META-INF di APK, kasih pilihan hapus atau skip (mencegah konflik V2 verify di MT Manager dkk)
- **New** Escape karakter khusus di DN — support spasi, koma `,`, tanda kurung `( )`, dan backslash `\` di CN/OU/O/L/ST (fix `java.io.IOException: Incorrect AVA format`)
- **Fix** Spinner & output handling — command output di-redirect ke temp file, hanya tampil kalau ada error/warning; warning ditampilkan dengan warna merah otomatis
- **Fix** Hapus `eval` di `run_with_spinner` — panggil command langsung pake `"$@"` biar argumen dengan spasi & karakter khusus gak pecah
- **Security** Semua panggilan `apksigner` dan `keytool` pakai `env` untuk password — gak bocor di `ps aux`

### v2.3 (Beta)
- **Fix** Verifikasi APK — tidak error `Missing META-INF/MANIFEST.MF` saat V1 disabled, auto-deteksi V1 via isi APK
- **Fix** `mktemp` pakai default temp directory sistem — fix permission denied di Termux
- **Security** Password signing tidak bocor di `ps aux`, ditangani via environment variable (`env:APKSIGNER_KS_PASS`)
- **Improve** Install `apksigner` via `pkg install` / `apt install` (hapus wget URL)
- **Improve** Auto-verify setelah sign di semua mode

### v2.2 (Beta)
- **Fix** Menu [1] Buat Keystore — sigalg sekarang disesuaikan per key algorithm (RSA → `withRSA`, EC → `withECDSA`, DSA → `withDSA`), sebelumnya selalu `withRSA` dan error kalau pilih EC/DSA
- **Fix** EC keystore — flag `-keysize -curve` yang salah diganti jadi `-groupname <curve>` sesuai syntax keytool yang bener
- **Improve** Menu [1] di-refactor jadi function `create_keystore_menu()` tersendiri
- **Improve** EC sekarang punya menu pilihan curve sendiri (secp256r1 / secp384r1 / secp521r1 / prime256v1)
- **Improve** DSA sekarang punya menu pilihan sigalg sendiri (SHA256withDSA / SHA224withDSA)
- **Improve** Summary keystore di akhir tampilin `Type | Algo | Sig` buat konfirmasi

### v2.1
- **Fix** Menu [2] Sign APK — tambah flag `--v4-signing-enabled` eksplisit supaya V4 gak ikut ke-generate kalau gak dipilih
- **Fix** Menu [3] Sign V3.1 — sebelumnya hardcoded V1+V2+V3=true semua, sekarang pakai `ask_sign_versions` biar bisa custom + tambah flag V4
- **Fix** Echo hasil di menu [3] sekarang tampilin semua versi termasuk V4

### v2.0
- Rilis awal dengan fitur lengkap: buat keystore, sign V1–V4, V3.1 rotation, verifikasi APK
- Support Termux & Linux dengan auto-detect environment
- Auto-install dependencies

---

## 📋 Bahan yang Dibutuhin

- `java` / `keytool` (OpenJDK 17+)
- `apksigner` (Android Build Tools)

> Santai, kalau di device lu belum ke-install, script-nya bakal otomatis nginstallin pas pertama kali jalan!

---

## 🚀 Cara Pakai

### 1. Jalanin Langsung
```bash
git clone https://github.com/XyncTeam/Apk-Signer.git
cd Apk-Signer
chmod +x sign.sh setup-terminal.sh
./sign.sh
```

### 2. Pasang Jadi Command Global (Bisa Dipanggil dari Folder Mana Aja)
Biar gak capek bolak-balik masuk folder repo tiap mau sign APK, tinggal gas:
```bash
./setup-terminal.sh
```
> Tenang aja, kalau di Termux/Linux lu udah ada `apksigner` bawaan, `setup-terminal.sh` bakal otomatis nge-backup binary aslinya jadi `apksignerr` dulu biar gak ketimpa!
>
> Habis kepasang:
> - Ketik `apksigner` → langsung nongol **Menu Interaktif V2.4.1**
> - Ketik `apksigner verify nama.apk` → jalan normal kayak `apksigner` CLI asli

### 📱 Manual Install Dependency (Kalau Mau Install Duluan)
**Termux (Android):**
```bash
pkg install openjdk-17 apksigner -y
```

**Linux (Debian/Ubuntu/Kali):**
```bash
sudo apt install default-jdk apksigner -y
```

---

## ⚠️ Catatan Penting Buat V4

Kalau lu pake mode **V4**, file `.idsig` hasil signing **wajib ada di satu folder yang sama** bareng file `.apk`-nya pas mau di-install atau diverifikasi V4.

---

## 📱 Kontak & Lapor Bug

Nemu bug aneh, error, atau mau request fitur baru? Langsung colek aja:
- **Telegram:** [@SkTeamProject29](https://t.me/SkTeamProject29)

---

## 📄 License

**MIT License** — bebas lu pakai, oprek, modif, atau sebarin ulang yang penting tetep cantumin kredit aslinya.
