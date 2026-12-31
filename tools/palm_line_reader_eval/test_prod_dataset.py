import json
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageOps

from app.services.palm_segmentation import segment_palm_lines

ROOT = Path(__file__).resolve().parent
SAMPLES = ROOT / "samples" / "dataset_palmprint"
OUT = ROOT / "output" / "prod_dataset"
OUT.mkdir(parents=True, exist_ok=True)

LINE_COLORS = {
    "heart": (196, 154, 115),
    "head": (61, 68, 53),
    "life": (113, 63, 76),
}
LINE_KEYS = ("heart", "head", "life")


def _bezier(points, samples_per_seg=24):
    pts = np.array([[p["x"], p["y"]] for p in points], dtype=np.float64)
    n = len(pts)
    if n == 0:
        return pts
    if n <= 2:
        return pts
    ext = np.vstack([pts[0], pts, pts[-1]])
    curve = []
    for i in range(n - 1):
        p0, p1, p2, p3 = ext[i], ext[i + 1], ext[i + 2], ext[i + 3]
        c1 = p1 + (p2 - p0) / 6.0
        c2 = p2 - (p3 - p1) / 6.0
        ts = np.linspace(0.0, 1.0, samples_per_seg, endpoint=(i == n - 2))
        for t in ts:
            mt = 1.0 - t
            curve.append(
                (mt**3) * p1 + 3 * (mt**2) * t * c1 + 3 * mt * (t**2) * c2 + (t**3) * p2
            )
    return np.array(curve, dtype=np.float64)


def _length(points):
    return sum(
        math.hypot(points[i]["x"] - points[i - 1]["x"], points[i]["y"] - points[i - 1]["y"])
        for i in range(1, len(points))
    ) if len(points) >= 2 else 0.0


def _straightness(points):
    if len(points) < 3:
        return None
    dx = points[-1]["x"] - points[0]["x"]
    dy = points[-1]["y"] - points[0]["y"]
    end = math.hypot(dx, dy)
    if end < 1e-6:
        return None
    ux, uy = dx / end, dy / end
    max_dev = 0.0
    for p in points[1:-1]:
        rx, ry = p["x"] - points[0]["x"], p["y"] - points[0]["y"]
        max_dev = max(max_dev, abs(rx * uy - ry * ux))
    length = _length(points)
    return round(max_dev / length, 4) if length > 0 else None


def draw_overlay(rgb, res):
    h, w = rgb.shape[:2]
    canvas = Image.fromarray(rgb)
    d = ImageDraw.Draw(canvas)
    thick = max(3, int(round(min(w, h) / 220)))
    for key in LINE_KEYS:
        line = res["lines"][key]
        if not line.get("detected"):
            continue
        curve = _bezier(line["points"])
        if len(curve) < 2:
            continue
        xs = np.clip(curve[:, 0] * w, 0, w - 1).astype(int)
        ys = np.clip(curve[:, 1] * h, 0, h - 1).astype(int)
        for i in range(len(xs) - 1):
            d.line([(int(xs[i]), int(ys[i])), (int(xs[i + 1]), int(ys[i + 1]))],
                   fill=LINE_COLORS[key], width=thick)
        r = thick + 2
        for cx, cy in ((int(xs[0]), int(ys[0])), (int(xs[-1]), int(ys[-1]))):
            d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=LINE_COLORS[key])
    return np.array(canvas)


def main():
    files = sorted(p for p in SAMPLES.iterdir() if p.suffix.lower() in (".jpg", ".jpeg", ".png"))
    results = []
    stats = {"total": 0, "palm_visible": 0, "all3": 0, "atleast1": 0}
    for f in files:
        with Image.open(f) as im:
            rgb = np.array(ImageOps.exif_transpose(im).convert("RGB"))
        res = segment_palm_lines(f.read_bytes())
        stats["total"] += 1
        if res.get("quality", {}).get("palm_visible"):
            stats["palm_visible"] += 1
        det = [res["lines"][k]["detected"] for k in LINE_KEYS]
        if all(det):
            stats["all3"] += 1
        if any(det):
            stats["atleast1"] += 1

        out = draw_overlay(rgb, res)
        Image.fromarray(out).save(OUT / f"{f.stem}_overlay.png")

        entry = {
            "file": f.name,
            "palm_visible": res.get("quality", {}).get("palm_visible"),
            "lines": {
                k: {
                    "detected": res["lines"][k]["detected"],
                    "confidence": res["lines"][k]["confidence"],
                    "length": round(_length(res["lines"][k]["points"]), 4),
                    "straightness": _straightness(res["lines"][k]["points"]),
                }
                for k in LINE_KEYS
            },
            "ok_humano": None,
        }
        results.append(entry)
        print(f"{f.name}: palm={entry['palm_visible']} n={sum(det)} -> {OUT / (f.stem + '_overlay.png')}")

    (OUT / "results.json").write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    print("\nSTATS", json.dumps(stats, indent=2))


if __name__ == "__main__":
    main()