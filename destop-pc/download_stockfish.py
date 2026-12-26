"""
Pengunduh Otomatis Stockfish Resmi (Windows x86-64) dari GitHub Releases.
Menempatkan executable langsung di folder engine/stockfish.exe.
"""

import os
import sys
import json
import zipfile
import shutil
import urllib.request

API_URL = "https://api.github.com/repos/official-stockfish/Stockfish/releases/latest"
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ENGINE_DIR = os.path.join(BASE_DIR, "engine")
TARGET_EXE = os.path.join(ENGINE_DIR, "stockfish.exe")


def main():
    os.makedirs(ENGINE_DIR, exist_ok=True)
    if os.path.isfile(TARGET_EXE):
        print(f"[OK] Stockfish sudah ada di: {TARGET_EXE}")
        return 0

    print("[INFO] Mencari rilis Stockfish terbaru dari GitHub resmi...")
    headers = {"User-Agent": "CaturProDesktop/1.0", "Accept": "application/vnd.github+json"}
    gh_token = os.environ.get("GITHUB_TOKEN", "").strip()
    if gh_token:
        headers["Authorization"] = f"Bearer {gh_token}"
    req = urllib.request.Request(API_URL, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            release = json.loads(resp.read().decode("utf-8"))
    except Exception as e:
        print(f"[GAGAL] Tidak bisa menghubungi GitHub: {e}")
        print("Silakan unduh manual dari https://stockfishchess.org/download/windows/")
        print(f"lalu ekstrak dan taruh file stockfish*.exe ke folder: {ENGINE_DIR}")
        return 1

    tag = release.get("tag_name", "latest")
    assets = release.get("assets", [])

    # Prioritas Windows x86-64 paling kompatibel di Windows 11 modern: avx2 -> sse41-popcnt -> x86-64
    priorities = [
        "windows-x86-64-avx2.zip",
        "windows-x86-64-sse41-popcnt.zip",
        "windows-x86-64.zip",
    ]
    chosen = None
    for suffix in priorities:
        for a in assets:
            if a.get("name", "").lower().endswith(suffix):
                chosen = a
                break
        if chosen:
            break

    if not chosen:
        print("[GAGAL] Paket Windows x86-64 tidak ditemukan pada rilis terbaru.")
        print("Silakan unduh manual dari https://stockfishchess.org/download/windows/")
        return 1

    url = chosen["browser_download_url"]
    zip_path = os.path.join(ENGINE_DIR, chosen["name"])
    print(f"[INFO] Mengunduh Stockfish {tag} ({chosen['name']})...")

    try:
        dl_req = urllib.request.Request(url, headers={"User-Agent": "CaturProDesktop/1.0"})
        with urllib.request.urlopen(dl_req, timeout=120) as resp, open(zip_path, "wb") as out:
            total = int(resp.headers.get("Content-Length", 0))
            downloaded = 0
            while True:
                chunk = resp.read(65536)
                if not chunk:
                    break
                out.write(chunk)
                downloaded += len(chunk)
                if total > 0:
                    pct = int(downloaded * 100 / total)
                    print(f"\r[UNDUH] {pct}% ({downloaded // (1024*1024)} MB / {total // (1024*1024)} MB)", end="", flush=True)
        print()
    except Exception as e:
        print(f"\n[GAGAL] Gagal mengunduh Stockfish: {e}")
        return 1

    print("[INFO] Mengekstrak stockfish.exe...")
    extracted = False
    try:
        with zipfile.ZipFile(zip_path, "r") as zf:
            for member in zf.namelist():
                if member.lower().endswith(".exe") and "stockfish" in os.path.basename(member).lower():
                    with zf.open(member) as src, open(TARGET_EXE, "wb") as dst:
                        shutil.copyfileobj(src, dst)
                    extracted = True
                    break
    except Exception as e:
        print(f"[GAGAL] Gagal mengekstrak zip: {e}")
        return 1
    finally:
        if os.path.isfile(zip_path):
            try:
                os.remove(zip_path)
            except Exception:
                pass

    if extracted:
        print(f"[SUKSES] Stockfish berhasil dipasang di: {TARGET_EXE}")
        return 0

    print("[GAGAL] File .exe tidak ditemukan di dalam arsip.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
