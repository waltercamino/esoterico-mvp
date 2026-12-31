from __future__ import annotations

import urllib.request
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
MODEL_DIR = BACKEND_DIR / "models" / "palm"

DOWNLOADS = {
    "student_fp16.onnx": (
        "https://raw.githubusercontent.com/samuelwbarber/palm-line-reader/main/models/student_fp16.onnx",
        11284720,
    ),
    "hand_landmarker.task": (
        "https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task",
        7819105,
    ),
}


def _download(url: str, dest: Path, expected_size: int) -> None:
    tmp = dest.with_name(dest.name + ".part")
    request = urllib.request.Request(url, headers={"User-Agent": "esoterico-mvp/1.0"})
    try:
        with urllib.request.urlopen(request, timeout=120) as response, open(tmp, "wb") as handle:
            while True:
                chunk = response.read(1024 * 1024)
                if not chunk:
                    break
                handle.write(chunk)
        size = tmp.stat().st_size
        if expected_size and size != expected_size:
            raise RuntimeError(
                f"tamano inesperado para {dest.name}: {size} != {expected_size}"
            )
        tmp.replace(dest)
    finally:
        if tmp.exists():
            tmp.unlink()


def ensure_file(name: str) -> Path:
    url, expected_size = DOWNLOADS[name]
    dest = MODEL_DIR / name
    if dest.exists() and dest.stat().st_size == expected_size:
        print(f"[ok] {name} ya existe ({expected_size} bytes)")
        return dest
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    print(f"[download] {name} <- {url}")
    _download(url, dest, expected_size)
    print(f"[ok] {name} ({dest.stat().st_size} bytes)")
    return dest


def main() -> None:
    for name in DOWNLOADS:
        ensure_file(name)


if __name__ == "__main__":
    main()
