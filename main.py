"""
Catur Pro Desktop — Aplikasi Catur & Analisis Stockfish NNUE untuk Windows 11.
Dibangun dengan Python + python-chess + Stockfish (UCI) + pywebview (Edge WebView2).
"""

import io
import os
import sys
import json
import threading
import datetime
from typing import Optional, Dict, Any, List

import chess
import chess.pgn

if os.name == "nt" and getattr(sys, "frozen", False):
    for root_dir in {os.path.dirname(sys.executable), getattr(sys, "_MEIPASS", "")}:
        if not root_dir or not os.path.isdir(root_dir):
            continue
        for dirpath, _, filenames in os.walk(root_dir):
            for fname in filenames:
                try:
                    os.remove(os.path.join(dirpath, fname) + ":Zone.Identifier")
                except OSError:
                    pass
                    
import webview

from backend.engine_manager import EngineManager, get_app_base_dir, get_resource_dir
from backend.analyzer import analyze_game
from backend.openings import detect_opening

CONFIG_FILE = os.path.join(get_app_base_dir(), "config.json")

NAG_MAP = {
    "brilliant": chess.pgn.NAG_BRILLIANT_MOVE,       # $3
    "great": chess.pgn.NAG_GOOD_MOVE,                # $1
    "inaccuracy": chess.pgn.NAG_DUBIOUS_MOVE,        # $6
    "mistake": chess.pgn.NAG_MISTAKE,                # $2
    "miss": chess.pgn.NAG_MISTAKE,                   # $2
    "blunder": chess.pgn.NAG_BLUNDER,                # $4
}


def _load_config() -> Dict[str, Any]:
    if os.path.isfile(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {}


def _save_config(cfg: Dict[str, Any]) -> None:
    try:
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=2)
    except Exception:
        pass


def _dialog_type(kind: str):
    """Kompatibel dengan pywebview v4, v5, dan v6."""
    fd = getattr(webview, "FileDialog", None)
    if kind == "open":
        return getattr(fd, "OPEN", None) if fd else getattr(webview, "OPEN_DIALOG", 10)
    return getattr(fd, "SAVE", None) if fd else getattr(webview, "SAVE_DIALOG", 30)


class ChessDesktopApi:
    """
    Bridge API antara Frontend (WebView2) dan Backend Python + Stockfish.
    Catatan pywebview: semua atribut internal diawali '_' agar tidak diserialisasi.
    """

    def __init__(self):
        self._lock = threading.RLock()
        self._window = None
        self._cfg = _load_config()

        self._engine_mgr = EngineManager(self._cfg.get("stockfish_path"))
        if "threads" in self._cfg or "hash_mb" in self._cfg:
            self._engine_mgr.update_config(
                threads=self._cfg.get("threads"),
                hash_mb=self._cfg.get("hash_mb"),
            )

        self._initial_fen: str = chess.STARTING_FEN
        self._board: chess.Board = chess.Board()
        self._move_history: List[Dict[str, Any]] = []
        self._game_version: int = 1

        # State Game Review
        self._review_thread: Optional[threading.Thread] = None
        self._cancel_review = threading.Event()
        self._last_analysis: Optional[Dict[str, Any]] = None
        self._review_error: Optional[str] = None
        self._review_running: bool = False

    def attach_window(self, window) -> None:
        self._window = window

    def _emit_js(self, fn_name: str, payload: Any = None) -> None:
        if not self._window:
            return
        try:
            if payload is None:
                self._window.evaluate_js(f"window.{fn_name} && window.{fn_name}()")
            else:
                encoded = json.dumps(payload, ensure_ascii=False)
                self._window.evaluate_js(f"window.{fn_name} && window.{fn_name}({encoded})")
        except Exception:
            pass

    def _compute_captured(self) -> Dict[str, List[str]]:
        """Menghitung bidak yang termakan dibandingkan posisi standar."""
        start_counts = {
            chess.WHITE: {chess.PAWN: 8, chess.KNIGHT: 2, chess.BISHOP: 2, chess.ROOK: 2, chess.QUEEN: 1},
            chess.BLACK: {chess.PAWN: 8, chess.KNIGHT: 2, chess.BISHOP: 2, chess.ROOK: 2, chess.QUEEN: 1},
        }
        cur = {
            chess.WHITE: {p: 0 for p in start_counts[chess.WHITE]},
            chess.BLACK: {p: 0 for p in start_counts[chess.BLACK]},
        }
        for pc in self._board.piece_map().values():
            if pc.piece_type in cur[pc.color]:
                cur[pc.color][pc.piece_type] += 1

        sym_map = {chess.QUEEN: "q", chess.ROOK: "r", chess.BISHOP: "b", chess.KNIGHT: "n", chess.PAWN: "p"}
        # captured_by_white = bidak hitam yang hilang
        by_white = []
        by_black = []
        for pt in (chess.QUEEN, chess.ROOK, chess.BISHOP, chess.KNIGHT, chess.PAWN):
            diff_b = max(0, start_counts[chess.BLACK][pt] - cur[chess.BLACK][pt])
            by_white.extend([sym_map[pt]] * diff_b)
            diff_w = max(0, start_counts[chess.WHITE][pt] - cur[chess.WHITE][pt])
            by_black.extend([sym_map[pt].upper()] * diff_w)
        return {"by_white": by_white, "by_black": by_black}

    def _game_status_info(self) -> Dict[str, Any]:
        if not self._board.is_game_over(claim_draw=True):
            return {"over": False, "result": "*", "reason": ""}

        outcome = self._board.outcome(claim_draw=True)
        if outcome is None:
            return {"over": True, "result": "1/2-1/2", "reason": "Remis"}

        reason_map = {
            chess.Termination.CHECKMATE: "Skakmat",
            chess.Termination.STALEMATE: "Pat (Stalemate)",
            chess.Termination.INSUFFICIENT_MATERIAL: "Materi Tidak Cukup",
            chess.Termination.SEVENTYFIVE_MOVES: "Aturan 75 Langkah",
            chess.Termination.FIVEFOLD_REPETITION: "Pengulangan 5 Kali",
            chess.Termination.FIFTY_MOVES: "Aturan 50 Langkah",
            chess.Termination.THREEFOLD_REPETITION: "Pengulangan 3 Kali",
        }
        reason = reason_map.get(outcome.termination, "Permainan Selesai")
        if outcome.winner is chess.WHITE:
            winner_txt = "Putih Menang"
        elif outcome.winner is chess.BLACK:
            winner_txt = "Hitam Menang"
        else:
            winner_txt = "Remis"
        return {
            "over": True,
            "result": outcome.result(),
            "winner": "white" if outcome.winner is chess.WHITE else ("black" if outcome.winner is chess.BLACK else "draw"),
            "reason": f"{winner_txt} — {reason}",
        }

    def _build_state(self) -> Dict[str, Any]:
        legal = {}
        for mv in self._board.legal_moves:
            frm = chess.square_name(mv.from_square)
            to = chess.square_name(mv.to_square)
            legal.setdefault(frm, []).append({
                "to": to,
                "uci": mv.uci(),
                "promo": chess.piece_symbol(mv.promotion) if mv.promotion else None,
            })

        uci_list = [m["uci"] for m in self._move_history]
        op = detect_opening(uci_list) if self._initial_fen == chess.STARTING_FEN else None
        king_sq = self._board.king(self._board.turn)

        return {
            "game_version": self._game_version,
            "initial_fen": self._initial_fen,
            "fen": self._board.fen(),
            "turn": "white" if self._board.turn == chess.WHITE else "black",
            "in_check": self._board.is_check(),
            "check_square": chess.square_name(king_sq) if (self._board.is_check() and king_sq is not None) else None,
            "legal_moves": legal,
            "history": self._move_history,
            "captured": self._compute_captured(),
            "opening": {"eco": op[0], "name": op[1]} if op else None,
            "status": self._game_status_info(),
            "engine": self._engine_mgr.get_status(),
            "has_analysis": self._last_analysis is not None,
        }

    # ==================== PUBLIC JS API ====================

    def get_initial_state(self) -> Dict[str, Any]:
        with self._lock:
            return self._build_state()

    def new_game(self, initial_fen: Optional[str] = None) -> Dict[str, Any]:
        with self._lock:
            self._cancel_review.set()
            self._game_version += 1
            self._last_analysis = None
            self._review_error = None
            if initial_fen and initial_fen.strip():
                try:
                    self._board = chess.Board(initial_fen.strip())
                    self._initial_fen = self._board.fen()
                except Exception as e:
                    return {"ok": False, "error": f"FEN tidak valid: {e}"}
            else:
                self._initial_fen = chess.STARTING_FEN
                self._board = chess.Board()
            self._move_history = []
            return {"ok": True, "state": self._build_state()}

    def make_move(self, uci: str) -> Dict[str, Any]:
        with self._lock:
            try:
                mv = chess.Move.from_uci(uci)
            except Exception:
                return {"ok": False, "error": "Format langkah tidak valid."}

            if mv not in self._board.legal_moves:
                return {"ok": False, "error": "Langkah ilegal."}

            is_capture = self._board.is_capture(mv)
            is_castle = self._board.is_castling(mv)
            is_promo = mv.promotion is not None
            san = self._board.san(mv)
            mover = "white" if self._board.turn == chess.WHITE else "black"
            move_num = self._board.fullmove_number

            self._board.push(mv)
            is_check = self._board.is_check()
            self._last_analysis = None

            entry = {
                "ply": len(self._move_history) + 1,
                "move_number": move_num,
                "color": mover,
                "uci": mv.uci(),
                "from": chess.square_name(mv.from_square),
                "to": chess.square_name(mv.to_square),
                "san": san,
                "fen_after": self._board.fen(),
                "capture": is_capture,
                "castle": is_castle,
                "promo": is_promo,
                "check": is_check,
            }
            self._move_history.append(entry)
            return {"ok": True, "move": entry, "state": self._build_state()}

    def undo_move(self, steps: int = 1) -> Dict[str, Any]:
        with self._lock:
            self._game_version += 1
            self._last_analysis = None
            popped = 0
            for _ in range(max(1, int(steps))):
                if self._move_history and self._board.move_stack:
                    self._board.pop()
                    self._move_history.pop()
                    popped += 1
            return {"ok": True, "popped": popped, "state": self._build_state()}

    def request_ai_move(
        self,
        elo: int = 1600,
        style: str = "balanced",
        movetime_ms: int = 320,
        expected_version: Optional[int] = None,
    ) -> Dict[str, Any]:
        with self._lock:
            if expected_version is not None and expected_version != self._game_version:
                return {"ok": False, "stale": True}
            if self._board.is_game_over(claim_draw=True):
                return {"ok": False, "error": "Permainan sudah selesai."}
            board_copy = self._board.copy()
            ver = self._game_version

        # Jalankan Stockfish di luar board lock agar UI tetap responsif
        try:
            mv = self._engine_mgr.get_ai_move(
                board_copy,
                elo=int(elo),
                style=str(style),
                movetime_ms=int(movetime_ms),
            )
        except Exception as e:
            return {"ok": False, "error": str(e)}

        with self._lock:
            if ver != self._game_version or self._board.fen() != board_copy.fen():
                return {"ok": False, "stale": True}
            return self.make_move(mv.uci())

    def get_hint(self, depth: int = 14) -> Dict[str, Any]:
        with self._lock:
            if self._board.is_game_over(claim_draw=True):
                return {"ok": False, "error": "Permainan sudah selesai."}
            board_copy = self._board.copy()

        try:
            mv = self._engine_mgr.get_ai_move(board_copy, elo=3000, style="gm", movetime_ms=400)
            san = board_copy.san(mv)
            return {
                "ok": True,
                "uci": mv.uci(),
                "from": chess.square_name(mv.from_square),
                "to": chess.square_name(mv.to_square),
                "san": san,
            }
        except Exception as e:
            return {"ok": False, "error": str(e)}

    # ==================== GAME REVIEW (STOCKFISH NNUE + WDL) ====================

    def start_game_review(self, depth: int = 16) -> Dict[str, Any]:
        with self._lock:
            if self._review_running:
                return {"ok": False, "error": "Analisis sedang berjalan."}
            if not self._move_history:
                return {"ok": False, "error": "Belum ada langkah untuk dianalisis."}
            if not self._engine_mgr.get_status()["ready"]:
                return {
                    "ok": False,
                    "error": "Stockfish belum terdeteksi! Pilih stockfish.exe di menu Pengaturan Engine.",
                }

            uci_moves = [m["uci"] for m in self._move_history]
            initial_fen = self._initial_fen
            self._cancel_review.clear()
            self._last_analysis = None
            self._review_error = None
            self._review_running = True

        def _worker():
            eng = None
            try:
                eng = self._engine_mgr.create_dedicated_engine()

                def _progress(done: int, total: int, label: str):
                    pct = int(round((done / max(1, total)) * 100))
                    self._emit_js("onReviewProgress", {
                        "done": done,
                        "total": total,
                        "percent": pct,
                        "label": label,
                    })

                result = analyze_game(
                    engine=eng,
                    uci_moves=uci_moves,
                    initial_fen=initial_fen,
                    depth=int(depth),
                    multipv=3,
                    progress_callback=_progress,
                    cancel_event=self._cancel_review,
                )

                with self._lock:
                    self._review_running = False
                    if result.get("cancelled"):
                        self._emit_js("onReviewCancelled")
                    else:
                        self._last_analysis = result
                        self._emit_js("onReviewReady")
            except Exception as e:
                with self._lock:
                    self._review_running = False
                    self._review_error = str(e)
                self._emit_js("onReviewError", {"error": str(e)})
            finally:
                if eng is not None:
                    try:
                        eng.quit()
                    except Exception:
                        pass

        self._review_thread = threading.Thread(target=_worker, daemon=True)
        self._review_thread.start()
        return {"ok": True}

    def cancel_game_review(self) -> Dict[str, Any]:
        self._cancel_review.set()
        return {"ok": True}

    def get_last_analysis(self) -> Dict[str, Any]:
        with self._lock:
            if self._last_analysis is None:
                return {"ok": False, "error": self._review_error or "Belum ada hasil analisis."}
            return {"ok": True, "analysis": self._last_analysis}

    # ==================== PGN / FEN IMPORT & EXPORT ====================

    def import_pgn_or_fen(self, text: str) -> Dict[str, Any]:
        raw = (text or "").strip()
        if not raw:
            return {"ok": False, "error": "Teks PGN atau FEN kosong."}

        # Cek apakah ini FEN (satu baris, 6 bagian atau ada '/')
        if "\n" not in raw and raw.count("/") == 7:
            try:
                chess.Board(raw)
                return self.new_game(initial_fen=raw)
            except Exception:
                pass

        # Parse sebagai PGN
        try:
            game = chess.pgn.read_game(io.StringIO(raw))
            if game is None:
                return {"ok": False, "error": "Format PGN tidak dapat dibaca."}

            board = game.board()
            init_fen = board.fen()
            moves_list = list(game.mainline_moves())
            if not moves_list and init_fen == chess.STARTING_FEN:
                return {"ok": False, "error": "Tidak ada langkah ditemukan di dalam PGN."}

            with self._lock:
                self._cancel_review.set()
                self._game_version += 1
                self._last_analysis = None
                self._initial_fen = init_fen
                self._board = chess.Board(init_fen)
                self._move_history = []

                for mv in moves_list:
                    if mv not in self._board.legal_moves:
                        break
                    is_capture = self._board.is_capture(mv)
                    is_castle = self._board.is_castling(mv)
                    is_promo = mv.promotion is not None
                    san = self._board.san(mv)
                    mover = "white" if self._board.turn == chess.WHITE else "black"
                    move_num = self._board.fullmove_number
                    self._board.push(mv)
                    self._move_history.append({
                        "ply": len(self._move_history) + 1,
                        "move_number": move_num,
                        "color": mover,
                        "uci": mv.uci(),
                        "from": chess.square_name(mv.from_square),
                        "to": chess.square_name(mv.to_square),
                        "san": san,
                        "fen_after": self._board.fen(),
                        "capture": is_capture,
                        "castle": is_castle,
                        "promo": is_promo,
                        "check": self._board.is_check(),
                    })
                return {"ok": True, "state": self._build_state(), "moves_loaded": len(self._move_history)}
        except Exception as e:
            return {"ok": False, "error": f"Gagal membaca PGN: {e}"}

    def open_pgn_file(self) -> Dict[str, Any]:
        if not self._window:
            return {"ok": False, "error": "Window tidak tersedia."}
        try:
            result = self._window.create_file_dialog(
                _dialog_type("open"),
                allow_multiple=False,
                file_types=("File PGN Catur (*.pgn)", "Semua File (*.*)"),
            )
            if not result:
                return {"ok": False, "cancelled": True}
            path = result[0] if isinstance(result, (list, tuple)) else result
            with open(path, "r", encoding="utf-8", errors="ignore") as f:
                content = f.read()
            return self.import_pgn_or_fen(content)
        except Exception as e:
            return {"ok": False, "error": str(e)}

    def export_pgn_file(self) -> Dict[str, Any]:
        if not self._window:
            return {"ok": False, "error": "Window tidak tersedia."}
        with self._lock:
            game = chess.pgn.Game()
            game.headers["Event"] = "Catur Pro Desktop"
            game.headers["Site"] = "Windows 11 Local"
            game.headers["Date"] = datetime.date.today().strftime("%Y.%m.%d")
            game.headers["White"] = "Putih"
            game.headers["Black"] = "Hitam"
            game.headers["Result"] = self._game_status_info()["result"]
            if self._initial_fen != chess.STARTING_FEN:
                game.setup(chess.Board(self._initial_fen))

            if self._last_analysis and self._last_analysis.get("opening"):
                game.headers["ECO"] = self._last_analysis["opening"]["eco"]
                game.headers["Opening"] = self._last_analysis["opening"]["name"]

            node = game
            analysis_moves = self._last_analysis["moves"] if self._last_analysis else []
            for idx, m in enumerate(self._move_history):
                mv = chess.Move.from_uci(m["uci"])
                node = node.add_variation(mv)
                if idx < len(analysis_moves):
                    am = analysis_moves[idx]
                    cls = am["classification"]
                    if cls in NAG_MAP:
                        node.nags.add(NAG_MAP[cls])
                    node.comment = f"[%eval {am['eval_after']}] {am['label']}: {am['explanation']}"

            exporter = chess.pgn.StringExporter(headers=True, variations=True, comments=True)
            pgn_str = game.accept(exporter)

        try:
            save_path = self._window.create_file_dialog(
                _dialog_type("save"),
                save_filename=f"catur_analisis_{datetime.datetime.now().strftime('%Y%m%d_%H%M')}.pgn",
                file_types=("File PGN Catur (*.pgn)",),
            )
            if not save_path:
                return {"ok": False, "cancelled": True}
            if isinstance(save_path, (list, tuple)):
                save_path = save_path[0]
            with open(save_path, "w", encoding="utf-8") as f:
                f.write(pgn_str)
            return {"ok": True, "path": save_path}
        except Exception as e:
            return {"ok": False, "error": str(e)}

    # ==================== PENGATURAN ENGINE ====================

    def browse_stockfish(self) -> Dict[str, Any]:
        if not self._window:
            return {"ok": False, "error": "Window tidak tersedia."}
        try:
            ft = ("Stockfish Executable (*.exe)", "Semua File (*.*)") if os.name == "nt" else ("Semua File (*.*)",)
            result = self._window.create_file_dialog(
                _dialog_type("open"),
                allow_multiple=False,
                file_types=ft,
            )
            if not result:
                return {"ok": False, "cancelled": True}
            path = result[0] if isinstance(result, (list, tuple)) else result
            res = self._engine_mgr.set_engine_path(path)
            if res.get("ok"):
                self._cfg["stockfish_path"] = res["path"]
                _save_config(self._cfg)
            res["engine"] = self._engine_mgr.get_status()
            return res
        except Exception as e:
            return {"ok": False, "error": str(e)}

    def update_engine_settings(self, threads: int, hash_mb: int) -> Dict[str, Any]:
        status = self._engine_mgr.update_config(threads=threads, hash_mb=hash_mb)
        self._cfg["threads"] = status["threads"]
        self._cfg["hash_mb"] = status["hash_mb"]
        _save_config(self._cfg)
        return {"ok": True, "engine": status}

    def cleanup(self) -> None:
        self._cancel_review.set()
        self._engine_mgr.close_play_engine()


def main():
    api = ChessDesktopApi()
    ui_path = os.path.join(get_resource_dir(), "ui", "index.html")
    if not os.path.isfile(ui_path):
        ui_path = os.path.join(get_app_base_dir(), "ui", "index.html")
    window = webview.create_window(
        title="Catur Pro Desktop — Stockfish NNUE & Game Review",
        url=ui_path,
        js_api=api,
        width=1360,
        height=860,
        min_size=(1060, 700),
        background_color="#161512",
    )
    api.attach_window(window)
    window.events.closed += api.cleanup
    webview.start(debug=False)


if __name__ == "__main__":
    main()
