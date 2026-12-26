"""
Database Pembukaan Catur (ECO Opening Book) lokal.
Memetakan urutan langkah UCI awal ke kode ECO dan nama pembukaan.
"""

from typing import Optional, Tuple, List

# Format: "uci1 uci2 ...": ("ECO", "Nama Pembukaan")
OPENING_BOOK = {
    # A00 - A99 (Flank Openings, English, Reti, Dutch, Benoni, Indian)
    "g1f3": ("A04", "Pembukaan Reti"),
    "g1f3 d7d5": ("A06", "Pembukaan Reti"),
    "g1f3 d7d5 c2c4": ("A09", "Gambit Reti"),
    "g1f3 g8f6 c2c4": ("A05", "Pembukaan Reti: Simetris"),
    "c2c4": ("A10", "Pembukaan Inggris (English Opening)"),
    "c2c4 e7e5": ("A20", "Pembukaan Inggris: Sisilia Terbalik"),
    "c2c4 e7e5 b1c3 g8f6": ("A28", "Pembukaan Inggris: Empat Kuda"),
    "c2c4 c7c5": ("A30", "Pembukaan Inggris: Variasi Simetris"),
    "c2c4 g8f6": ("A15", "Pembukaan Inggris: Anglo-Indian"),
    "d2d4 g8f6": ("A45", "Pertahanan India"),
    "d2d4 g8f6 c2c4 c7c5 d4d5": ("A60", "Pertahanan Benoni Modern"),
    "d2d4 g8f6 c2c4 c7c5 d4d5 b7b5": ("A57", "Gambit Benko"),
    "d2d4 f7f5": ("A80", "Pertahanan Belanda (Dutch Defense)"),
    "d2d4 f7f5 c2c4 g8f6 g2g3 e7e6 f1g2": ("A85", "Pertahanan Belanda: Leningrad/Klasik"),
    "f2f4": ("A02", "Pembukaan Bird"),
    "b2b3": ("A01", "Serangan Nimzo-Larsen"),

    # B00 - B99 (Semi-Open Games: Sicilian, Caro-Kann, French, Pirc, Scandinavian)
    "e2e4 d7d5": ("B01", "Pertahanan Skandinavia"),
    "e2e4 d7d5 e4d5 d8d5": ("B01", "Pertahanan Skandinavia: Variasi Menteri"),
    "e2e4 d7d5 e4d5 g8f6": ("B01", "Pertahanan Skandinavia: Variasi Modern"),
    "e2e4 g8f6": ("B02", "Pertahanan Alekhine"),
    "e2e4 g8f6 e4e5 f6d5 d2d4 d7d6": ("B03", "Pertahanan Alekhine: Variasi Modern"),
    "e2e4 g7g6": ("B06", "Pertahanan Modern"),
    "e2e4 d7d6 d2d4 g8f6 b1c3 g7g6": ("B07", "Pertahanan Pirc"),
    "e2e4 c7c6": ("B10", "Pertahanan Caro-Kann"),
    "e2e4 c7c6 d2d4 d7d5": ("B12", "Pertahanan Caro-Kann"),
    "e2e4 c7c6 d2d4 d7d5 e4e5": ("B12", "Caro-Kann: Variasi Advance"),
    "e2e4 c7c6 d2d4 d7d5 e4d5 c6d5": ("B13", "Caro-Kann: Variasi Pertukaran"),
    "e2e4 c7c6 d2d4 d7d5 b1c3 d5e4 c3e4": ("B15", "Caro-Kann: Variasi Klasik"),
    "e2e4 c7c6 d2d4 d7d5 b1c3 d5e4 c3e4 c8f5": ("B18", "Caro-Kann: Variasi Klasik (Bf5)"),
    "e2e4 c7c5": ("B20", "Pertahanan Sisilia (Sicilian Defense)"),
    "e2e4 c7c5 c2c3": ("B22", "Sisilia: Variasi Alapin"),
    "e2e4 c7c5 b1c3": ("B23", "Sisilia: Variasi Tertutup"),
    "e2e4 c7c5 g1f3": ("B27", "Pertahanan Sisilia"),
    "e2e4 c7c5 g1f3 b8c6 d2d4 c5d4 f3d4": ("B32", "Sisilia Terbuka"),
    "e2e4 c7c5 g1f3 b8c6 f1b5": ("B30", "Sisilia: Serangan Rossolimo"),
    "e2e4 c7c5 g1f3 e7e6 d2d4 c5d4 f3d4": ("B40", "Sisilia: Variasi Taimanov/Kan"),
    "e2e4 c7c5 g1f3 d7d6 d2d4 c5d4 f3d4 g8f6 b1c3": ("B54", "Sisilia Terbuka"),
    "e2e4 c7c5 g1f3 d7d6 d2d4 c5d4 f3d4 g8f6 b1c3 g7g6": ("B70", "Sisilia: Variasi Naga (Dragon)"),
    "e2e4 c7c5 g1f3 d7d6 d2d4 c5d4 f3d4 g8f6 b1c3 a7a6": ("B90", "Sisilia: Variasi Najdorf"),
    "e2e4 c7c5 g1f3 d7d6 d2d4 c5d4 f3d4 g8f6 b1c3 b8c6": ("B56", "Sisilia: Variasi Klasik"),
    "e2e4 c7c5 g1f3 d7d6 f1b5": ("B51", "Sisilia: Serangan Moscow"),
    "e2e4 c7c5 d2d4 c5d4 c2c3": ("B21", "Sisilia: Gambit Smith-Morra"),

    # C00 - C99 (French Defense & Open Games 1.e4 e5)
    "e2e4 e7e6": ("C00", "Pertahanan Prancis (French Defense)"),
    "e2e4 e7e6 d2d4 d7d5": ("C00", "Pertahanan Prancis"),
    "e2e4 e7e6 d2d4 d7d5 e4d5 e6d5": ("C01", "Prancis: Variasi Pertukaran"),
    "e2e4 e7e6 d2d4 d7d5 e4e5": ("C02", "Prancis: Variasi Advance"),
    "e2e4 e7e6 d2d4 d7d5 b1d2": ("C03", "Prancis: Variasi Tarrasch"),
    "e2e4 e7e6 d2d4 d7d5 b1c3 f8b4": ("C15", "Prancis: Variasi Winawer"),
    "e2e4 e7e6 d2d4 d7d5 b1c3 g8f6": ("C11", "Prancis: Variasi Klasik"),
    "e2e4 e7e5": ("C20", "Permainan Pion Raja (Open Game)"),
    "e2e4 e7e5 f1c4": ("C23", "Pembukaan Gajah (Bishop's Opening)"),
    "e2e4 e7e5 b1c3": ("C25", "Permainan Wina (Vienna Game)"),
    "e2e4 e7e5 f2f4": ("C30", "Gambit Raja (King's Gambit)"),
    "e2e4 e7e5 f2f4 e5f4": ("C33", "Gambit Raja Diterima"),
    "e2e4 e7e5 g1f3": ("C40", "Pembukaan Kuda Raja"),
    "e2e4 e7e5 g1f3 d7d6": ("C41", "Pertahanan Philidor"),
    "e2e4 e7e5 g1f3 g8f6": ("C42", "Pertahanan Petrov (Russian Game)"),
    "e2e4 e7e5 g1f3 b8c6": ("C44", "Permainan Kuda Raja"),
    "e2e4 e7e5 g1f3 b8c6 d2d4": ("C44", "Permainan Skotlandia (Scotch Game)"),
    "e2e4 e7e5 g1f3 b8c6 d2d4 e5d4 f3d4": ("C45", "Permainan Skotlandia"),
    "e2e4 e7e5 g1f3 b8c6 b1c3 g8f6": ("C47", "Permainan Empat Kuda (Four Knights)"),
    "e2e4 e7e5 g1f3 b8c6 f1c4": ("C50", "Pembukaan Italia (Italian Game)"),
    "e2e4 e7e5 g1f3 b8c6 f1c4 f8c5": ("C50", "Italia: Giuoco Piano"),
    "e2e4 e7e5 g1f3 b8c6 f1c4 f8c5 b2b4": ("C51", "Gambit Evans"),
    "e2e4 e7e5 g1f3 b8c6 f1c4 f8c5 c2c3 g8f6 d2d4": ("C54", "Giuoco Piano: Variasi Klasik"),
    "e2e4 e7e5 g1f3 b8c6 f1c4 f8c5 d2d3": ("C50", "Italia: Giuoco Pianissimo"),
    "e2e4 e7e5 g1f3 b8c6 f1c4 g8f6": ("C55", "Pertahanan Dua Kuda"),
    "e2e4 e7e5 g1f3 b8c6 f1c4 g8f6 f3g5": ("C57", "Pertahanan Dua Kuda: Serangan Fried Liver"),
    "e2e4 e7e5 g1f3 b8c6 f1b5": ("C60", "Ruy Lopez (Pembukaan Spanyol)"),
    "e2e4 e7e5 g1f3 b8c6 f1b5 g8f6": ("C65", "Ruy Lopez: Pertahanan Berlin"),
    "e2e4 e7e5 g1f3 b8c6 f1b5 a7a6": ("C70", "Ruy Lopez: Pertahanan Morphy"),
    "e2e4 e7e5 g1f3 b8c6 f1b5 a7a6 b5c6 d7c6": ("C68", "Ruy Lopez: Variasi Pertukaran"),
    "e2e4 e7e5 g1f3 b8c6 f1b5 a7a6 b5a4 g8f6 e1g1 f8e7": ("C84", "Ruy Lopez: Variasi Tertutup"),
    "e2e4 e7e5 g1f3 b8c6 f1b5 a7a6 b5a4 g8f6 e1g1 f6e4": ("C80", "Ruy Lopez: Variasi Terbuka"),

    # D00 - D99 (Closed Games: Queen's Gambit, London, Slav, Grunfeld)
    "d2d4 d7d5": ("D00", "Permainan Pion Menteri"),
    "d2d4 d7d5 c1f4": ("D00", "Sistem London (London System)"),
    "d2d4 g8f6 c1f4": ("D02", "Sistem London"),
    "d2d4 d7d5 g1f3 g8f6 c1f4": ("D02", "Sistem London"),
    "d2d4 d7d5 c2c4": ("D06", "Gambit Menteri (Queen's Gambit)"),
    "d2d4 d7d5 c2c4 c7c6": ("D10", "Pertahanan Slavia (Slav Defense)"),
    "d2d4 d7d5 c2c4 c7c6 g1f3 g8f6 b1c3 d5c4": ("D15", "Pertahanan Slavia: Variasi Utama"),
    "d2d4 d7d5 c2c4 d5c4": ("D20", "Gambit Menteri Diterima (QGA)"),
    "d2d4 d7d5 c2c4 e7e6": ("D30", "Gambit Menteri Ditolak (QGD)"),
    "d2d4 d7d5 c2c4 e7e6 b1c3 g8f6": ("D35", "Gambit Menteri Ditolak"),
    "d2d4 d7d5 c2c4 e7e6 b1c3 g8f6 c4d5 e6d5": ("D35", "QGD: Variasi Pertukaran"),
    "d2d4 d7d5 c2c4 e7e6 b1c3 g8f6 c1g5": ("D50", "QGD: Variasi Ortodoks"),
    "d2d4 d7d5 c2c4 e7e6 g1f3 g8f6 b1c3 c7c6": ("D43", "Pertahanan Semi-Slavia"),
    "d2d4 g8f6 c2c4 g7g6 b1c3 d7d5": ("D80", "Pertahanan Grunfeld"),
    "d2d4 g8f6 c2c4 g7g6 b1c3 d7d5 c4d5 f6d5 e2e4": ("D85", "Grunfeld: Variasi Pertukaran"),

    # E00 - E99 (Catalan, Nimzo-Indian, Queen's Indian, King's Indian)
    "d2d4 g8f6 c2c4 e7e6 g2g3": ("E01", "Pembukaan Catalan"),
    "d2d4 g8f6 c2c4 e7e6 g2g3 d7d5 f1g2": ("E04", "Pembukaan Catalan: Terbuka/Tertutup"),
    "d2d4 g8f6 c2c4 e7e6 g1f3 b7b6": ("E12", "Pertahanan Hindia Menteri (Queen's Indian)"),
    "d2d4 g8f6 c2c4 e7e6 b1c3 f8b4": ("E20", "Pertahanan Nimzo-India"),
    "d2d4 g8f6 c2c4 e7e6 b1c3 f8b4 e2e3": ("E40", "Nimzo-India: Variasi Rubinstein"),
    "d2d4 g8f6 c2c4 e7e6 b1c3 f8b4 d1c2": ("E32", "Nimzo-India: Variasi Klasik"),
    "d2d4 g8f6 c2c4 g7g6": ("E60", "Pertahanan Hindia Raja (King's Indian)"),
    "d2d4 g8f6 c2c4 g7g6 b1c3 f8g7 e2e4 d7d6": ("E60", "Pertahanan Hindia Raja"),
    "d2d4 g8f6 c2c4 g7g6 b1c3 f8g7 e2e4 d7d6 g1f3 e8g8 f1e2": ("E90", "Hindia Raja: Variasi Klasik"),
    "d2d4 g8f6 c2c4 g7g6 b1c3 f8g7 e2e4 d7d6 f2f3": ("E80", "Hindia Raja: Variasi Samisch"),
}


def detect_opening(uci_moves: List[str]) -> Optional[Tuple[str, str]]:
    """
    Mencari kecocokan pembukaan terpanjang dari daftar langkah UCI.
    Mengembalikan (eco_code, nama_pembukaan) atau None.
    """
    best_match = None
    max_len = min(len(uci_moves), 16)
    for length in range(1, max_len + 1):
        key = " ".join(uci_moves[:length])
        if key in OPENING_BOOK:
            best_match = OPENING_BOOK[key]
    return best_match


def is_book_move(uci_moves_up_to_ply: List[str]) -> bool:
    """
    Mengecek apakah posisi hingga ply saat ini masih berada tepat dalam teori opening book.
    """
    if len(uci_moves_up_to_ply) > 14:
        return False
    key = " ".join(uci_moves_up_to_ply)
    if key in OPENING_BOOK:
        return True
    # Cek apakah key adalah prefix dari salah satu jalur di OPENING_BOOK
    prefix = key + " "
    for book_line in OPENING_BOOK:
        if book_line.startswith(prefix):
            return True
    return False
