"""Overlay de diagnostico (Fase C.4).

Dibuja sobre la foto ORIGINAL:
- ROI de MediaPipe (verde)
- corazon (cobre #C49A73)
- cabeza (verde profundo #3D4435)
- vida (burgundy #713F4C)
Solo dibuja lineas detected=True. Curvas suaves (cadena de Bezier cubicas).
"""

from __future__ import annotations

import argparse
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

import infer

ROOT = Path(__file__).resolve().parent
DEFAULT_OUTPUT_DIR = ROOT / "output"

ROI_COLOR = (0, 200, 0)
LINE_COLORS = {
    "heart": (196, 154, 115),
    "head": (61, 68, 53),
    "life": (113, 63, 76),
}


def _bezier_chain(points: list[dict], samples_per_segment: int = 18) -> np.ndarray:
    """Convierte una polilinea en una cadena de Bezier cubicas (Catmull-Rom -> Bezier)."""
    pts = np.array([[p["x"], p["y"]] for p in points], dtype=np.float64)
    n = len(pts)
    if n == 0:
        return np.empty((0, 2), dtype=np.float64)
    if n <= 2:
        return pts

    ext = np.vstack([pts[0], pts, pts[-1]])
    curve = []
    for i in range(n - 1):
        p0, p1, p2, p3 = ext[i], ext[i + 1], ext[i + 2], ext[i + 3]
        c1 = p1 + (p2 - p0) / 6.0
        c2 = p2 - (p3 - p1) / 6.0
        ts = np.linspace(0.0, 1.0, samples_per_segment, endpoint=(i == n - 2))
        for t in ts:
            mt = 1.0 - t
            pt = (
                (mt ** 3) * p1
                + 3 * (mt ** 2) * t * c1
                + 3 * mt * (t ** 2) * c2
                + (t ** 3) * p2
            )
            curve.append(pt)
    return np.array(curve, dtype=np.float64)


def draw_overlay(
    image_path: str | Path,
    result: dict,
    meta: dict,
    output_path: str | Path | None = None,
) -> Path:
    rgb = infer.load_image(image_path)
    h, w = rgb.shape[:2]
    canvas = rgb.copy()
    thickness = max(2, int(round(min(w, h) / 250)))

    roi_polygon = meta.get("roi_polygon")
    if roi_polygon:
        poly = np.array(roi_polygon, dtype=np.float64)
        poly[:, 0] = np.clip(poly[:, 0], 0, w - 1)
        poly[:, 1] = np.clip(poly[:, 1], 0, h - 1)
        pts = np.round(poly).astype(np.int32).reshape(-1, 1, 2)
        cv2.polylines(canvas, [pts], isClosed=True, color=ROI_COLOR, thickness=thickness)

    for key in ("heart", "head", "life"):
        line = result.get("lines", {}).get(key, {})
        if not line.get("detected"):
            continue
        points = line.get("points") or []
        if len(points) < 2:
            continue
        curve = _bezier_chain(points)
        curve[:, 0] = np.clip(curve[:, 0] * w, 0, w - 1)
        curve[:, 1] = np.clip(curve[:, 1] * h, 0, h - 1)
        pts = np.round(curve).astype(np.int32).reshape(-1, 1, 2)
        cv2.polylines(
            canvas,
            [pts],
            isClosed=False,
            color=LINE_COLORS[key],
            thickness=thickness + 1,
            lineType=cv2.LINE_AA,
        )
        cv2.circle(canvas, tuple(pts[0][0]), thickness + 1, LINE_COLORS[key], -1)
        cv2.circle(canvas, tuple(pts[-1][0]), thickness + 1, LINE_COLORS[key], -1)

    if output_path is None:
        output_path = DEFAULT_OUTPUT_DIR / f"{Path(image_path).stem}_overlay.png"
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(canvas).save(output_path)
    return output_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Overlay de diagnostico Palm Line Reader")
    parser.add_argument("image")
    parser.add_argument("--out", default=None)
    args = parser.parse_args()

    result, meta = infer.segment_palm_lines_debug(args.image)
    out = draw_overlay(args.image, result, meta, args.out)
    print(out)


if __name__ == "__main__":
    main()
