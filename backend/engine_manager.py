"""
Pengelola Engine Stockfish Native (UCI) untuk Windows 11 / lintas OS.
Menangani penemuan otomatis stockfish.exe, pengaturan kekuatan (Elo/Skill),
serta pencegahan munculnya jendela konsol (CREATE_NO_WINDOW) di Windows.
"""

import os
import sys
import glob
import shutil
import subprocess
import threading
from typing import Optional, Dict, Any, List
import chess
import chess.engine


def get_app_base_dir() -> str:
    """Mendapatkan direktori dasar aplikasi (lokasi .exe atau root proyek, cocok untuk file tulis seperti config.json)."""
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def get_resource_dir() -> str:
    """Mendapatkan direktori aset bundel (mendukung PyInstaller 6 _internal/sys._MEIPASS dan mode script biasa)."""
    if getattr(sys, "frozen", False):
        return getattr(sys, "_MEIPASS", os.path.dirname(sys.executable))
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def find_stockfish_binary(custom_path: Optional[str] = None) -> Optional[str]:
    """Mencari executable Stockfish secara otomatis."""
    candidates: List[str] = []
    if custom_path and os.path.isfile(custom_path):
        return os.path.abspath(custom_path)

    base = get_app_base_dir()
    res_dir = get_resource_dir()
    search_dirs = []
    for d in (
        os.path.join(base, "engine"),
        os.path.join(res_dir, "engine"),
        base,
        res_dir,
        os.getcwd(),
    ):
        if d not in search_dirs:
            search_dirs.append(d)

    patterns = ["stockfish*.exe", "stockfish*"] if os.name == "nt" else ["stockfish*"]
    for d in search_dirs:
        if not os.path.isdir(d):
            continue
        for pat in patterns:
            for match in sorted(glob.glob(os.path.join(d, pat))):
                if os.path.isfile(match):
                    # Abaikan file non-executable seperti .zip, .txt, .md, .py
                    low = match.lower()
                    if low.endswith((".zip", ".txt", ".md", ".py", ".bat", ".json")):
                        continue
                    candidates.append(match)
        # Cek juga 1 level subfolder (misal hasil ekstrak zip)
        for sub in glob.glob(os.path.join(d, "*", "stockfish*.exe" if os.name == "nt" else "stockfish*")):
            if os.path.isfile(sub) and not sub.lower().endswith((".zip", ".txt", ".md")):
                candidates.append(sub)

    if candidates:
        return os.path.abspath(candidates[0])

    # Cek PATH sistem
    in_path = shutil.which("stockfish") or shutil.which("stockfish.exe")
    if in_path:
        return os.path.abspath(in_path)

    return None


def _popen_kwargs() -> Dict[str, Any]:
    """Menyembunyikan jendela CMD hitam di Windows saat menjalankan Stockfish."""
    if os.name == "nt":
        return {"creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)}
    return {}


class EngineManager:
    """Mengelola instance Stockfish UCI untuk bermain (play) dan analisis."""

    def __init__(self, stockfish_path: Optional[str] = None):
        self._lock = threading.RLock()
        self.engine_path: Optional[str] = find_stockfish_binary(stockfish_path)
        self.engine_name: str = "Belum terdeteksi"
        self.threads: int = max(1, min(4, (os.cpu_count() or 2) // 2))
        self.hash_mb: int = 128
        self._play_engine: Optional[chess.engine.SimpleEngine] = None

        if self.engine_path:
            self._probe_engine_name()

    def _probe_engine_name(self) -> None:
        if not self.engine_path or not os.path.isfile(self.engine_path):
            self.engine_name = "Belum terdeteksi"
            return
        try:
            eng = chess.engine.SimpleEngine.popen_uci(self.engine_path, **_popen_kwargs())
            self.engine_name = eng.id.get("name", os.path.basename(self.engine_path))
            eng.quit()
        except Exception as e:
            self.engine_name = f"Error: {e}"

    def set_engine_path(self, path: str) -> Dict[str, Any]:
        with self._lock:
            self.close_play_engine()
            if not path or not os.path.isfile(path):
                return {"ok": False, "error": "File tidak ditemukan."}
            try:
                eng = chess.engine.SimpleEngine.popen_uci(path, **_popen_kwargs())
                name = eng.id.get("name", os.path.basename(path))
                eng.quit()
                self.engine_path = os.path.abspath(path)
                self.engine_name = name
                return {"ok": True, "path": self.engine_path, "name": self.engine_name}
            except Exception as e:
                return {"ok": False, "error": f"File bukan engine UCI yang valid: {e}"}

    def update_config(self, threads: Optional[int] = None, hash_mb: Optional[int] = None) -> Dict[str, Any]:
        with self._lock:
            if threads is not None:
                self.threads = max(1, min(os.cpu_count() or 16, int(threads)))
            if hash_mb is not None:
                self.hash_mb = max(16, min(4096, int(hash_mb)))
            if self._play_engine is not None:
                try:
                    self._apply_base_options(self._play_engine)
                except Exception:
                    self.close_play_engine()
            return self.get_status()

    def get_status(self) -> Dict[str, Any]:
        return {
            "ready": bool(self.engine_path and os.path.isfile(self.engine_path) and not self.engine_name.startswith("Error:")),
            "path": self.engine_path or "",
            "name": self.engine_name,
            "threads": self.threads,
            "hash_mb": self.hash_mb,
            "cpu_count": os.cpu_count() or 2,
        }

    def _apply_base_options(self, engine: chess.engine.SimpleEngine) -> None:
        opts: Dict[str, Any] = {}
        if "Threads" in engine.options:
            opts["Threads"] = self.threads
        if "Hash" in engine.options:
            opts["Hash"] = self.hash_mb
        if opts:
            engine.configure(opts)

    def _ensure_play_engine(self) -> chess.engine.SimpleEngine:
        if not self.engine_path or not os.path.isfile(self.engine_path):
            raise FileNotFoundError(
                "stockfish.exe belum ditemukan! Taruh stockfish.exe di folder engine/ atau pilih lewat Pengaturan."
            )
        if self._play_engine is None:
            self._play_engine = chess.engine.SimpleEngine.popen_uci(
                self.engine_path, **_popen_kwargs()
            )
            self._apply_base_options(self._play_engine)
        return self._play_engine

    def create_dedicated_engine(self, threads: Optional[int] = None, hash_mb: Optional[int] = None) -> chess.engine.SimpleEngine:
        """Membuat instance Stockfish terpisah khusus untuk Game Review agar tidak mengganggu permainan."""
        if not self.engine_path or not os.path.isfile(self.engine_path):
            raise FileNotFoundError(
                "stockfish.exe belum ditemukan! Taruh stockfish.exe di folder engine/ atau pilih lewat Pengaturan."
            )
        eng = chess.engine.SimpleEngine.popen_uci(self.engine_path, **_popen_kwargs())
        opts: Dict[str, Any] = {}
        if "Threads" in eng.options:
            opts["Threads"] = threads if threads is not None else self.threads
        if "Hash" in eng.options:
            opts["Hash"] = hash_mb if hash_mb is not None else self.hash_mb
        if "UCI_ShowWDL" in eng.options:
            opts["UCI_ShowWDL"] = True
        if opts:
            eng.configure(opts)
        return eng

    def get_ai_move(
        self,
        board: chess.Board,
        elo: int = 1600,
        style: str = "balanced",
        movetime_ms: int = 350,
    ) -> chess.Move:
        """
        Meminta langkah AI dari Stockfish dengan dukungan Elo & gaya bermain.
        style: 'balanced' | 'aggressive' | 'solid' | 'gm' | 'chaotic'
        """
        with self._lock:
            eng = self._ensure_play_engine()
            try:
                opts: Dict[str, Any] = {}
                if style == "gm" or elo >= 3000:
                    if "UCI_LimitStrength" in eng.options:
                        opts["UCI_LimitStrength"] = False
                    if "Skill Level" in eng.options:
                        opts["Skill Level"] = 20
                else:
                    clamped_elo = max(1320, min(3190, int(elo)))
                    if "UCI_LimitStrength" in eng.options and "UCI_Elo" in eng.options:
                        # Stockfish modern mendukung UCI_Elo mulai ~1320
                        opts["UCI_LimitStrength"] = True
                        opts["UCI_Elo"] = clamped_elo
                    elif "Skill Level" in eng.options:
                        skill = max(0, min(20, int((elo - 600) / 110)))
                        opts["Skill Level"] = skill

                if opts:
                    eng.configure(opts)

                # Untuk Elo sangat rendah (<1320) atau gaya 'chaotic'/'aggressive', gunakan MultiPV sampling
                if elo < 1320 or style in ("aggressive", "chaotic"):
                    multipv = 4 if (elo < 1100 or style == "chaotic") else 3
                    limit = chess.engine.Limit(time=max(0.08, movetime_ms / 1000.0), depth=12 if elo >= 1200 else 6)
                    infos = eng.analyse(board, limit, multipv=multipv)
                    if not isinstance(infos, list):
                        infos = [infos]
                    candidates = [inf["pv"][0] for inf in infos if inf.get("pv")]
                    if not candidates:
                        return next(iter(board.legal_moves))

                    if style == "aggressive":
                        # Pilih langkah dari kandidat top yang memakan bidak atau memberi skak atau maju
                        for mv in candidates[:2]:
                            if board.is_capture(mv) or board.gives_check(mv):
                                return mv
                        return candidates[0]
                    elif style == "chaotic" or elo < 1000:
                        import random
                        weights = [0.45, 0.30, 0.15, 0.10][:len(candidates)]
                        return random.choices(candidates, weights=weights, k=1)[0]
                    else:
                        import random
                        weights = [0.65, 0.25, 0.10][:len(candidates)]
                        return random.choices(candidates, weights=weights, k=1)[0]

                # Gaya normal / solid / gm
                time_sec = max(0.1, movetime_ms / 1000.0)
                if style == "gm":
                    limit = chess.engine.Limit(time=max(0.45, time_sec))
                else:
                    limit = chess.engine.Limit(time=time_sec)

                result = eng.play(board, limit)
                if result.move is None:
                    return next(iter(board.legal_moves))
                return result.move
            except chess.engine.EngineTerminatedError:
                self._play_engine = None
                raise

    def close_play_engine(self) -> None:
        with self._lock:
            if self._play_engine is not None:
                try:
                    self._play_engine.quit()
                except Exception:
                    try:
                        self._play_engine.close()
                    except Exception:
                        pass
                self._play_engine = None
