# ♟️ Catur Pro Desktop (Windows 11)
**Aplikasi Catur Desktop Native + Analisis Akurasi Tinggi berbasis Stockfish NNUE, WDL & MultiPV.**

---

## ✨ Fitur Utama
- **Otak Analisis Stockfish Asli (NNUE + WDL + MultiPV=3):**
  - Menghitung **Akurasi (%)** berdasarkan penurunan probabilitas menang (*Expected Points / WDL*), bukan sekadar selisih centipawn mentah.
  - Klasifikasi 10 kategori lengkap: **Teori (`📖`), Brilian (`!!`), Hebat (`!`), Terbaik (`★`), Sangat Bagus (`✓`), Bagus (`○`), Peluang Terlewat (`✕`), Kurang Akurat (`?!`), Kesalahan (`?`), dan Blunder (`??`)**.
  - **Estimasi Rating Performa (Elo)** & Average Centipawn Loss (ACPL) untuk Putih dan Hitam.
  - **Top 3 Variasi Stockfish (MultiPV)** lengkap dengan panah multi-warna di atas papan.
  - **Grafik Evaluasi Interaktif** yang bisa diklik untuk langsung melompat ke momen kritis.
  - **Penjelasan Kontekstual Bahasa Indonesia** untuk setiap langkah.
- **Zero Lag Saat Bermain:** Saat sedang main (Pemain vs Stockfish, 2 Pemain Lokal, atau AI vs AI), tidak ada lencana analisis atau evaluasi berjalan di latar belakang sehingga animasi meluncur mulus. Seluruh fitur analisis muncul khusus di **Mode Game Review**.
- **Impor & Ekspor PGN / FEN:** Tempel PGN dari Chess.com / Lichess atau buka file `.pgn` dari komputer, lalu jalankan analisis Stockfish lokal tanpa batas kuota! Ekspor kembali ke `.pgn` lengkap dengan anotasi & komentar analisis.

---

## ☁️ Opsi 1: Build `.EXE` Otomatis di Cloud (Tanpa Install Python!)
Cocok jika kamu tidak ingin memasang Python sama sekali di Windows 11:

1. Ekstrak ZIP ini, lalu buka folder `catur_pro_desktop/`.
2. Buat repositori baru di [github.com/new](https://github.com/new) (boleh **Private** atau **Public**).
3. Unggah **seluruh isi di dalam folder `catur_pro_desktop/`** ke root repositori tersebut (pastikan folder `.github/workflows/build-windows-exe.yml` ikut terunggah di root repo).
4. Buka tab **Actions** di repositori GitHub kamu — workflow **Build Catur Pro Desktop (Windows EXE)** akan otomatis berjalan (~2–3 menit) dan langsung mengunduh Stockfish serta mengompilasi `.exe`.
5. Setelah statusnya hijau (centang), klik hasil run-nya lalu unduh bagian **Artifacts → `CaturProDesktop-Windows11`**.
6. Ekstrak hasil unduhan tersebut di Windows 11, lalu klik dua kali **`CaturProDesktop.exe`** — langsung jalan tanpa Python!

> **Tips Upload di Web GitHub:** Jika folder `.github` tersembunyi di File Explorer Windows, aktifkan dulu menu **View → Show → Hidden items** sebelum drag-and-drop ke halaman *Upload files* GitHub.

---

## 🚀 Opsi 2: Jalankan Langsung di Windows 11 (Pakai Python)
1. Pastikan **Python 3.10+** sudah terpasang (centang *"Add python.exe to PATH"* saat instalasi, atau install dari Microsoft Store).
2. Ekstrak seluruh isi file ZIP ini ke satu folder (misal: `C:\Games\CaturProDesktop`).
3. Klik dua kali **`setup_and_run.bat`**.
   - Script otomatis membuat environment, memasang `python-chess` & `pywebview`, mengunduh **Stockfish Windows resmi** ke folder `engine/`, dan langsung membuka aplikasi desktop.
4. *(Opsional)* Jalankan **`build_exe.bat`** setelah setup selesai jika ingin membuat `.exe` secara lokal di `dist\CaturProDesktop\CaturProDesktop.exe`.

> **Jika unduhan otomatis Stockfish terhalang internet/firewall:**
> 1. Unduh Stockfish Windows di [stockfishchess.org/download/windows](https://stockfishchess.org/download/windows/).
> 2. Ekstrak file `.exe`-nya dan taruh ke dalam folder `engine/` (atau pilih langsung dari tombol **⚙️ Engine** di dalam aplikasi).
