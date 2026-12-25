Fitur Utama
- **Otak Analisis Stockfish Asli (NNUE + WDL + MultiPV=3):**
  - Menghitung **Akurasi (%)** berdasarkan penurunan probabilitas menang (*Expected Points / WDL*), bukan sekadar selisih centipawn mentah.
  - Klasifikasi 10 kategori lengkap: **Teori (`📖`), Brilian (`!!`), Hebat (`!`), Terbaik (`★`), Sangat Bagus (`✓`), Bagus (`○`), Peluang Terlewat (`✕`), Kurang Akurat (`?!`), Kesalahan (`?`), dan Blunder (`??`)**.
  - **Estimasi Rating Performa (Elo)** & Average Centipawn Loss (ACPL) untuk Putih dan Hitam.
  - **Top 3 Variasi Stockfish (MultiPV)** lengkap dengan panah multi-warna di atas papan.
  - **Grafik Evaluasi Interaktif** yang bisa diklik untuk langsung melompat ke momen kritis.
  - **Penjelasan Kontekstual Bahasa Indonesia** untuk setiap langkah.
- **Zero Lag Saat Bermain:** Saat sedang main (Pemain vs Stockfish, 2 Pemain Lokal, atau AI vs AI), tidak ada lencana analisis atau evaluasi berjalan di latar belakang sehingga animasi meluncur mulus. Seluruh fitur analisis muncul khusus di **Mode Game Review**.
- **Impor & Ekspor PGN / FEN:** Tempel PGN dari Chess.com / Lichess atau buka file `.pgn` dari komputer, lalu jalankan analisis Stockfish lokal tanpa batas kuota! Ekspor kembali ke `.pgn` lengkap dengan anotasi & komentar analisis.
