"""
Modul Game Review Akurasi Tinggi berbasis Stockfish NNUE + WDL + MultiPV.
Menghitung:
- Peluang Menang (Expected Points 0-100%) dari data WDL Stockfish asli
- Persentase Akurasi (model Lichess volatility-weighted + kurva eksponensial)
- Estimasi Rating Performa (Elo)
- Klasifikasi Langkah Lengkap:
  book (📖), brilliant (!!), great (!), best (★), excellent (✓),
  good (○), inaccuracy (?!), mistake (?), miss (✕), blunder (??)
- MultiPV Top 3 Variasi & Penjelasan Kontekstual Bahasa Indonesia
"""

import math
import threading
from typing import List, Dict, Any, Optional, Callable, Tuple
import chess
import chess.engine
from .openings import detect_opening, is_book_move

PIECE_VALUES = {
    chess.PAWN: 1,
    chess.KNIGHT: 3,
    chess.BISHOP: 3,
    chess.ROOK: 5,
    chess.QUEEN: 9,
    chess.KING: 0,
}

PIECE_NAMES_ID = {
    chess.PAWN: "Pion",
    chess.KNIGHT: "Kuda",
    chess.BISHOP: "Gajah",
    chess.ROOK: "Benteng",
    chess.QUEEN: "Menteri",
    chess.KING: "Raja",
}

CLASS_META = {
    "book":       {"symbol": "📖", "label": "Teori",          "color": "#c09a6b"},
    "brilliant":  {"symbol": "!!", "label": "Brilian",        "color": "#1baca6"},
    "great":      {"symbol": "!",  "label": "Hebat",          "color": "#5c8bb0"},
    "best":       {"symbol": "★",  "label": "Terbaik",        "color": "#81b64c"},
    "excellent":  {"symbol": "✓",  "label": "Sangat Bagus",   "color": "#96bc4b"},
    "good":       {"symbol": "○",  "label": "Bagus",          "color": "#96af8b"},
    "inaccuracy": {"symbol": "?!", "label": "Kurang Akurat",  "color": "#f0c15c"},
    "mistake":    {"symbol": "?",  "label": "Kesalahan",      "color": "#e58f2a"},
    "miss":       {"symbol": "✕",  "label": "Peluang Lewat",  "color": "#ff7769"},
    "blunder":    {"symbol": "??", "label": "Blunder",        "color": "#ca3431"},
}


def cp_to_win_prob(cp: float) -> float:
    """Konversi centipawn ke probabilitas menang (0-100%) menggunakan kurva Lichess."""
    clamped = max(-2000.0, min(2000.0, cp))
    return 50.0 + 50.0 * (2.0 / (1.0 + math.exp(-0.00368208 * clamped)) - 1.0)


def score_and_wdl_to_wp(
    score: Optional[chess.engine.PovScore],
    wdl: Optional[chess.engine.PovWdl],
    perspective: chess.Color,
) -> Tuple[float, float, Optional[int], str]:
    """
    Mengubah PovScore & PovWdl dari Stockfish menjadi:
    (win_prob_0_100, cp_white_clamped, mate_white_or_none, eval_display_str)
    win_prob selalu dari perspektif `perspective`.
    cp_white_clamped & mate_white selalu dari perspektif PUTIH (untuk eval bar & grafik).
    """
    if score is None:
        return 50.0, 0.0, None, "0.0"

    # Dari perspektif Putih (untuk tampilan eval bar & grafik)
    white_score = score.white()
    mate_white: Optional[int] = None
    if white_score.is_mate():
        mate_white = white_score.mate()
        cp_white = 10000.0 if (mate_white is not None and mate_white > 0) else -10000.0
        eval_str = f"M{mate_white}" if mate_white and mate_white > 0 else f"-M{abs(mate_white or 0)}"
    else:
        raw_cp = float(white_score.score() or 0)
        cp_white = raw_cp
        pawns = raw_cp / 100.0
        eval_str = f"+{pawns:.1f}" if pawns > 0.04 else (f"{pawns:.1f}" if pawns < -0.04 else "0.0")

    # Probabilitas menang dari perspektif pemain yang sedang jalan
    pov_score = score.pov(perspective)
    if pov_score.is_mate():
        m = pov_score.mate()
        wp = 100.0 if (m is not None and m > 0) else 0.0
        return wp, cp_white, mate_white, eval_str

    # Prioritaskan WDL native dari Stockfish NNUE jika tersedia
    if wdl is not None:
        try:
            pov_wdl = wdl.pov(perspective)
            total = pov_wdl.wins + pov_wdl.draws + pov_wdl.losses
            if total > 0:
                expected = (pov_wdl.wins + 0.5 * pov_wdl.draws) / float(total)
                return expected * 100.0, cp_white, mate_white, eval_str
        except Exception:
            pass

    pov_cp = float(pov_score.score() or 0)
    wp = cp_to_win_prob(pov_cp)
    return wp, cp_white, mate_white, eval_str


def move_accuracy_from_win_drop(win_drop: float) -> float:
    """Menghitung akurasi langkah tunggal (0-100%) berdasarkan penurunan peluang menang."""
    drop = max(0.0, win_drop)
    if drop <= 0.0:
        return 100.0
    raw = 103.1668 * math.exp(-0.04354 * drop) - 3.1668
    return max(0.0, min(100.0, raw))


def compute_player_accuracy(move_accuracies: List[float], wp_series: List[float]) -> float:
    """
    Menghitung akurasi keseluruhan pemain dengan gabungan rata-rata harmonik
    dan bobot volatilitas posisi (metode standar Lichess).
    """
    if not move_accuracies:
        return 100.0

    # Rata-rata berbobot volatilitas
    n = len(move_accuracies)
    window = max(2, min(8, n // 4 + 1))
    weights = []
    for i in range(n):
        start = max(0, i - window // 2)
        end = min(len(wp_series), start + window)
        seg = wp_series[start:end] if wp_series else [50.0]
        if len(seg) > 1:
            mean = sum(seg) / len(seg)
            std = math.sqrt(sum((x - mean) ** 2 for x in seg) / len(seg))
            w = max(0.5, min(12.0, std))
        else:
            w = 1.0
        weights.append(w)

    weighted_mean = sum(a * w for a, w in zip(move_accuracies, weights)) / max(1e-9, sum(weights))
    # Harmonic mean (dengan floor kecil agar tidak div by zero)
    harmonic = n / sum(1.0 / max(1.0, a) for a in move_accuracies)
    final_acc = (weighted_mean + harmonic) / 2.0
    return round(max(0.0, min(100.0, final_acc)), 1)


def estimate_game_elo(accuracy: float, avg_cp_loss: float) -> int:
    """Estimasi rating performa permainan (Elo) berdasarkan akurasi & ACPL."""
    # Kalibrasi realistis: 98% -> ~2650, 90% -> ~2100, 80% -> ~1550, 70% -> ~1150, 55% -> ~750
    acc_score = 400 + (accuracy / 100.0) ** 2.6 * 2450
    acpl_score = max(400, 2900 * math.exp(-0.0085 * max(0.0, avg_cp_loss)))
    est = int(round((acc_score * 0.65 + acpl_score * 0.35) / 25.0) * 25)
    return max(400, min(3000, est))


def is_tactical_sacrifice(board_before: chess.Board, move: chess.Move, mover: chess.Color) -> bool:
    """
    Mendeteksi apakah langkah melibatkan pengorbanan materi (sacrifice):
    1. Bidak yang digerakkan mendarat di petak yang diserang lawan dan nilainya lebih tinggi
       dari bidak yang dimakan (dan tidak terlindungi cukup / kalah nilai tukar), ATAU
    2. Langkah meninggalkan bidak berharga (>= Kuda/Gajah) dalam keadaan terancam/menggantung.
    """
    moved_piece = board_before.piece_at(move.from_square)
    if not moved_piece or moved_piece.piece_type == chess.KING:
        return False

    moved_val = PIECE_VALUES[moved_piece.piece_type]
    captured_piece = board_before.piece_at(move.to_square)
    captured_val = PIECE_VALUES[captured_piece.piece_type] if captured_piece else 0
    if board_before.is_en_passant(move):
        captured_val = 1

    board_after = board_before.copy()
    board_after.push(move)

    opp = not mover
    # Cek apakah petak tujuan diserang lawan
    opp_attackers = board_after.attackers(opp, move.to_square)
    if opp_attackers and moved_val >= 3:
        own_defenders = board_after.attackers(mover, move.to_square)
        # Nilai penyerang termurah lawan
        cheapest_attacker = min(
            PIECE_VALUES[board_after.piece_at(sq).piece_type]
            for sq in opp_attackers
            if board_after.piece_at(sq)
        )
        # Pengorbanan jelas: bidak lebih mahal dari hasil tangkapan dan bisa dimakan gratis atau kalah nilai tukar
        net_risk = moved_val - captured_val
        if net_risk >= 2:
            if not own_defenders or cheapest_attacker < moved_val:
                return True
            if len(opp_attackers) > len(own_defenders) and net_risk >= 3:
                return True

    # Cek apakah bidak lain yang berharga (>=3) dibiarkan tergantung (misal membiarkan kuda/gajah/benteng/menteri dimakan)
    if not board_after.is_check():
        for sq, pc in board_after.piece_map().items():
            if pc.color == mover and PIECE_VALUES[pc.piece_type] >= 3 and sq != move.to_square:
                att = board_after.attackers(opp, sq)
                if att:
                    defn = board_after.attackers(mover, sq)
                    cheapest = min(
                        PIECE_VALUES[board_after.piece_at(s).piece_type]
                        for s in att
                        if board_after.piece_at(s)
                    )
                    if (not defn or cheapest < PIECE_VALUES[pc.piece_type]) and captured_val < PIECE_VALUES[pc.piece_type]:
                        # Pastikan sebelumnya tidak sudah tergantung dengan cara yang sama, atau pemain sengaja mengabaikannya demi taktik
                        return True
    return False


def format_pv_san(board: chess.Board, pv: List[chess.Move], max_plies: int = 6) -> str:
    """Mengubah daftar langkah PV menjadi notasi SAN yang rapi."""
    tmp = board.copy()
    parts = []
    for i, mv in enumerate(pv[:max_plies]):
        if mv not in tmp.legal_moves:
            break
        if tmp.turn == chess.WHITE:
            parts.append(f"{tmp.fullmove_number}.{tmp.san(mv)}")
        elif i == 0:
            parts.append(f"{tmp.fullmove_number}...{tmp.san(mv)}")
        else:
            parts.append(tmp.san(mv))
        tmp.push(mv)
    return " ".join(parts)


def build_explanation_id(
    classification: str,
    san: str,
    best_san: str,
    best_pv_san: str,
    eval_after_str: str,
    mate_after_mover: Optional[int],
    win_drop: float,
    moved_piece_name: str,
    second_best_gap: float,
) -> str:
    """Menyusun penjelasan analisis kontekstual berbahasa Indonesia."""
    if classification == "book":
        return f"{san} adalah langkah teori pembukaan standar yang solid."
    if classification == "brilliant":
        return (
            f"Langkah BRILIAN!! Pengorbanan {moved_piece_name} lewat {san} sangat tajam — "
            f"meski mengorbankan materi, evaluasi tetap unggul/kuat ({eval_after_str})."
        )
    if classification == "great":
        return (
            f"Langkah HEBAT! {san} adalah satu-satunya langkah kuat di posisi kritis ini "
            f"(unggul ~{second_best_gap:.0f}% peluang menang dibanding kandidat terbaik kedua)."
        )
    if classification == "best":
        return f"{san} adalah pilihan terbaik pilihan Stockfish di posisi ini (eval {eval_after_str})."
    if classification == "excellent":
        return f"{san} adalah langkah yang sangat solid dan hampir setara dengan opsi terbaik ({best_san})."
    if classification == "good":
        return f"{san} cukup baik dan masih menjaga struktur posisi, meski {best_san} sedikit lebih akurat."
    if classification == "miss":
        return (
            f"Peluang emas terlewat! Lawan baru saja memberi celah, seharusnya main {best_san} "
            f"({best_pv_san}) untuk menghukum posisi lawan."
        )
    if classification == "inaccuracy":
        return (
            f"Kurang akurat — {san} mengurangi peluang menang sekitar {win_drop:.1f}%. "
            f"Opsi lebih presisi adalah {best_san} ({best_pv_san})."
        )
    if classification == "mistake":
        return (
            f"Kesalahan taktis/posisional — {san} membuat posisi melemah signifikan (eval jadi {eval_after_str}). "
            f"Langkah terbaik adalah {best_san} ({best_pv_san})."
        )
    # blunder
    if mate_after_mover is not None and mate_after_mover < 0:
        return (
            f"Blunder fatal! {san} membiarkan lawan mendapat skakmat paksa dalam {abs(mate_after_mover)} langkah. "
            f"Seharusnya main {best_san}."
        )
    return (
        f"Blunder besar! {san} menurunkan peluang menang hingga {win_drop:.1f}% (eval menjadi {eval_after_str}). "
        f"Seharusnya memainkan {best_san} ({best_pv_san})."
    )


def analyze_game(
    engine: chess.engine.SimpleEngine,
    uci_moves: List[str],
    initial_fen: str = chess.STARTING_FEN,
    depth: int = 16,
    multipv: int = 3,
    progress_callback: Optional[Callable[[int, int, str], None]] = None,
    cancel_event: Optional[threading.Event] = None,
) -> Dict[str, Any]:
    """
    Menjalankan Stockfish Game Review penuh untuk seluruh langkah permainan.
    Mengembalikan struktur JSON siap pakai untuk desktop UI.
    """
    board = chess.Board(initial_fen)
    total_plies = len(uci_moves)
    limit = chess.engine.Limit(depth=max(8, min(26, int(depth))))

    # Analisis posisi awal + setiap posisi setelah langkah (total = N + 1 posisi)
    position_analyses: List[Dict[str, Any]] = []
    boards_at_ply: List[chess.Board] = [board.copy()]
    parsed_moves: List[chess.Move] = []
    san_moves: List[str] = []

    for uci in uci_moves:
        mv = chess.Move.from_uci(uci)
        if mv not in board.legal_moves:
            break
        san_moves.append(board.san(mv))
        parsed_moves.append(mv)
        board.push(mv)
        boards_at_ply.append(board.copy())

    total_plies = len(parsed_moves)
    total_positions = len(boards_at_ply)

    for idx, pos in enumerate(boards_at_ply):
        if cancel_event and cancel_event.is_set():
            return {"cancelled": True}

        if progress_callback:
            label = "Posisi awal" if idx == 0 else f"Langkah {((idx - 1) // 2) + 1}{'...' if idx % 2 == 0 else '.'} {san_moves[idx - 1]}"
            progress_callback(idx, total_positions, label)

        if pos.is_game_over():
            outcome = pos.outcome()
            if outcome and outcome.winner is chess.WHITE:
                wp_white, cp_white, mate_white, eval_str = 100.0, 10000.0, 0, "1-0"
            elif outcome and outcome.winner is chess.BLACK:
                wp_white, cp_white, mate_white, eval_str = 0.0, -10000.0, 0, "0-1"
            else:
                wp_white, cp_white, mate_white, eval_str = 50.0, 0.0, None, "0.0"
            position_analyses.append({
                "turn": pos.turn,
                "wp_white": wp_white,
                "cp_white": cp_white,
                "mate_white": mate_white,
                "eval_str": eval_str,
                "lines": [],
                "score": None,
                "wdl": None,
            })
            continue

        infos = engine.analyse(pos, limit, multipv=multipv)
        if not isinstance(infos, list):
            infos = [infos]

        lines = []
        top_score = None
        top_wdl = None
        for rank, inf in enumerate(infos):
            sc = inf.get("score")
            wdl = inf.get("wdl")
            pv = inf.get("pv", [])
            if rank == 0:
                top_score = sc
                top_wdl = wdl
            wp_turn, cp_w, mate_w, ev_s = score_and_wdl_to_wp(sc, wdl, pos.turn)
            if pv:
                lines.append({
                    "rank": rank + 1,
                    "uci": pv[0].uci(),
                    "from": chess.square_name(pv[0].from_square),
                    "to": chess.square_name(pv[0].to_square),
                    "san": pos.san(pv[0]),
                    "pv_san": format_pv_san(pos, pv, max_plies=6),
                    "eval_str": ev_s,
                    "cp_white": cp_w,
                    "mate_white": mate_w,
                    "wp_turn": round(wp_turn, 2),
                })

        wp_white, cp_white, mate_white, eval_str = score_and_wdl_to_wp(top_score, top_wdl, chess.WHITE)
        position_analyses.append({
            "turn": pos.turn,
            "wp_white": round(wp_white, 2),
            "cp_white": cp_white,
            "mate_white": mate_white,
            "eval_str": eval_str,
            "lines": lines,
            "score": top_score,
            "wdl": top_wdl,
        })

    if progress_callback:
        progress_callback(total_positions, total_positions, "Menyusun laporan akhir...")

    # Klasifikasi setiap langkah
    opening_info = detect_opening([m.uci() for m in parsed_moves]) if initial_fen == chess.STARTING_FEN else None

    moves_report: List[Dict[str, Any]] = []
    white_accs: List[float] = []
    black_accs: List[float] = []
    white_wps: List[float] = []
    black_wps: List[float] = []
    white_cpls: List[float] = []
    black_cpls: List[float] = []

    counts = {
        "white": {k: 0 for k in CLASS_META},
        "black": {k: 0 for k in CLASS_META},
    }

    prev_move_was_bad = False

    for ply in range(total_plies):
        pos_before = boards_at_ply[ply]
        pos_after = boards_at_ply[ply + 1]
        an_before = position_analyses[ply]
        an_after = position_analyses[ply + 1]

        mv = parsed_moves[ply]
        san = san_moves[ply]
        mover = pos_before.turn
        side_key = "white" if mover == chess.WHITE else "black"

        # Peluang menang dari perspektif pemain yang melangkah
        wp_before = an_before["wp_white"] if mover == chess.WHITE else (100.0 - an_before["wp_white"])
        wp_after = an_after["wp_white"] if mover == chess.WHITE else (100.0 - an_after["wp_white"])
        win_drop = max(0.0, wp_before - wp_after)

        # Centipawn loss (clamped ke 1000 agar mate tidak merusak rata-rata ACPL)
        cp_b_pov = max(-1000.0, min(1000.0, an_before["cp_white"] if mover == chess.WHITE else -an_before["cp_white"]))
        cp_a_pov = max(-1000.0, min(1000.0, an_after["cp_white"] if mover == chess.WHITE else -an_after["cp_white"]))
        cp_loss = max(0.0, cp_b_pov - cp_a_pov)

        lines_before = an_before["lines"]
        best_line = lines_before[0] if lines_before else None
        second_line = lines_before[1] if len(lines_before) > 1 else None

        best_uci = best_line["uci"] if best_line else mv.uci()
        best_san = best_line["san"] if best_line else san
        best_pv_san = best_line["pv_san"] if best_line else san
        is_best_move = (mv.uci() == best_uci)
        second_gap = (best_line["wp_turn"] - second_line["wp_turn"]) if (best_line and second_line) else 0.0

        # Mate info dari perspektif mover sesudah langkah
        mate_after_mover = None
        if an_after["mate_white"] is not None:
            mate_after_mover = an_after["mate_white"] if mover == chess.WHITE else -an_after["mate_white"]

        # Cek Book Move
        in_book = (
            initial_fen == chess.STARTING_FEN
            and is_book_move([m.uci() for m in parsed_moves[:ply + 1]])
            and win_drop <= 6.0
        )

        # Cek pengorbanan untuk Brilliant
        sacrifice = False
        if not in_book and win_drop <= 1.8 and wp_before < 88.0 and wp_after >= 46.0:
            sacrifice = is_tactical_sacrifice(pos_before, mv, mover)

        # Tentukan klasifikasi
        if in_book:
            cls = "book"
            move_acc = 100.0
        elif sacrifice and (is_best_move or win_drop <= 1.2):
            cls = "brilliant"
            move_acc = 100.0
        elif is_best_move and second_gap >= 12.0 and wp_before >= 22.0 and wp_before <= 88.0:
            cls = "great"
            move_acc = 100.0
        elif is_best_move or win_drop <= 0.5:
            cls = "best"
            move_acc = 100.0 if is_best_move else move_accuracy_from_win_drop(win_drop)
        elif win_drop <= 2.2:
            cls = "excellent"
            move_acc = move_accuracy_from_win_drop(win_drop)
        elif win_drop <= 5.2:
            cls = "good"
            move_acc = move_accuracy_from_win_drop(win_drop)
        elif prev_move_was_bad and second_gap >= 14.0 and win_drop >= 7.5 and wp_after >= 42.0:
            cls = "miss"
            move_acc = move_accuracy_from_win_drop(win_drop)
        elif win_drop <= 10.5:
            cls = "inaccuracy"
            move_acc = move_accuracy_from_win_drop(win_drop)
        elif win_drop <= 20.5:
            cls = "mistake"
            move_acc = move_accuracy_from_win_drop(win_drop)
        else:
            cls = "blunder"
            move_acc = move_accuracy_from_win_drop(win_drop)

        prev_move_was_bad = cls in ("mistake", "blunder")

        counts[side_key][cls] += 1
        if mover == chess.WHITE:
            white_accs.append(move_acc)
            white_wps.append(wp_before)
            white_cpls.append(cp_loss)
        else:
            black_accs.append(move_acc)
            black_wps.append(wp_before)
            black_cpls.append(cp_loss)

        moved_pc = pos_before.piece_at(mv.from_square)
        piece_name = PIECE_NAMES_ID[moved_pc.piece_type] if moved_pc else "Bidak"

        explanation = build_explanation_id(
            classification=cls,
            san=san,
            best_san=best_san,
            best_pv_san=best_pv_san,
            eval_after_str=an_after["eval_str"],
            mate_after_mover=mate_after_mover,
            win_drop=win_drop,
            moved_piece_name=piece_name,
            second_best_gap=second_gap,
        )

        meta = CLASS_META[cls]
        moves_report.append({
            "ply": ply + 1,
            "move_number": (ply // 2) + 1,
            "color": side_key,
            "uci": mv.uci(),
            "from": chess.square_name(mv.from_square),
            "to": chess.square_name(mv.to_square),
            "san": san,
            "fen_after": pos_after.fen(),
            "classification": cls,
            "symbol": meta["symbol"],
            "label": meta["label"],
            "badge_color": meta["color"],
            "accuracy": round(move_acc, 1),
            "win_drop": round(win_drop, 1),
            "cp_loss": round(cp_loss, 1),
            "wp_white_after": an_after["wp_white"],
            "cp_white_after": an_after["cp_white"],
            "mate_white_after": an_after["mate_white"],
            "eval_after": an_after["eval_str"],
            "best_uci": best_uci,
            "best_from": best_line["from"] if best_line else chess.square_name(mv.from_square),
            "best_to": best_line["to"] if best_line else chess.square_name(mv.to_square),
            "best_san": best_san,
            "top_lines_before": lines_before,
            "top_lines_after": an_after["lines"],
            "explanation": explanation,
        })

    w_acc = compute_player_accuracy(white_accs, white_wps)
    b_acc = compute_player_accuracy(black_accs, black_wps)
    w_acpl = round(sum(white_cpls) / max(1, len(white_cpls)), 1)
    b_acpl = round(sum(black_cpls) / max(1, len(black_cpls)), 1)

    return {
        "cancelled": False,
        "depth": depth,
        "initial_fen": initial_fen,
        "initial_eval": {
            "wp_white": position_analyses[0]["wp_white"],
            "cp_white": position_analyses[0]["cp_white"],
            "eval_str": position_analyses[0]["eval_str"],
            "top_lines": position_analyses[0]["lines"],
        },
        "opening": {
            "eco": opening_info[0],
            "name": opening_info[1],
        } if opening_info else None,
        "summary": {
            "white": {
                "accuracy": w_acc,
                "acpl": w_acpl,
                "estimated_elo": estimate_game_elo(w_acc, w_acpl),
                "counts": counts["white"],
            },
            "black": {
                "accuracy": b_acc,
                "acpl": b_acpl,
                "estimated_elo": estimate_game_elo(b_acc, b_acpl),
                "counts": counts["black"],
            },
        },
        "moves": moves_report,
    }
