"""Evaluacion con fotos reales (Fase C.4).

Recorre samples/, ejecuta segment_palm_lines + overlay, y genera:
- output/metrics.csv
- output/report.json
- output/{stem}_overlay.png

No auto-decide la calidad: solo mide y marca casos sospechosos para revision humana.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import time
from pathlib import Path

import cv2
import numpy as np

import infer
import overlay

ROOT = Path(__file__).resolve().parent
IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tif", ".tiff"}
LINE_KEYS = ("heart", "head", "life")


def _polyline_length(points: list[dict]) -> float:
    total = 0.0
    for i in range(1, len(points)):
        dx = points[i]["x"] - points[i - 1]["x"]
        dy = points[i]["y"] - points[i - 1]["y"]
        total += math.hypot(dx, dy)
    return total


def _suspicion_reasons(line: dict, result_line: dict, meta: dict) -> tuple[list[str], dict]:
    points = line.get("points") or []
    info = {"straightness": None, "length": 0.0}
    if len(points) < 2:
        return ["sin_puntos"], info

    length = _polyline_length(points)
    info["length"] = length
    dx = points[-1]["x"] - points[0]["x"]
    dy = points[-1]["y"] - points[0]["y"]
    endpoint_dist = math.hypot(dx, dy)
    straightness = length / endpoint_dist if endpoint_dist > 1e-6 else float("inf")
    info["straightness"] = round(straightness, 4)

    if len(points) >= 3 and endpoint_dist > 1e-6:
        ux = dx / endpoint_dist
        uy = dy / endpoint_dist
        max_dev = 0.0
        for p in points[1:-1]:
            rx = p["x"] - points[0]["x"]
            ry = p["y"] - points[0]["y"]
            max_dev = max(max_dev, abs(rx * uy - ry * ux))
        deviation_ratio = max_dev / length if length > 0 else 0.0
    else:
        deviation_ratio = 0.0
    info["deviation_ratio"] = round(deviation_ratio, 4)

    reasons: list[str] = []
    if len(points) >= 3 and length > 0.15 and deviation_ratio < 0.015:
        reasons.append("trazo_casi_recto")
    if length < 0.03:
        reasons.append("trazo_muy_corto")
    if length > 0.95:
        reasons.append("trazo_demasiado_largo")

    orig_w = meta.get("orig_w", 1)
    orig_h = meta.get("orig_h", 1)
    xs = [p["x"] for p in points]
    ys = [p["y"] for p in points]
    if max(xs) < 0.02 or min(xs) > 0.98 or max(ys) < 0.02 or min(ys) > 0.98:
        reasons.append("toca_borde_imagen")

    roi_polygon = meta.get("roi_polygon")
    if roi_polygon and not meta.get("roi_fallback"):
        poly = np.array(roi_polygon, dtype=np.float32).reshape(-1, 1, 2)
        outside = 0
        for p in points:
            px = p["x"] * orig_w
            py = p["y"] * orig_h
            dist = cv2.pointPolygonTest(poly, (float(px), float(py)), True)
            if dist < -0.02 * min(orig_w, orig_h):
                outside += 1
        if outside > 0:
            reasons.append("fuera_de_roi")

    stats = (meta.get("line_stats") or {}).get(line.get("_key", ""), {})
    if stats.get("components", 0) > 3:
        reasons.append("fragmentada")

    return reasons, info


def _fmt(value, ndigits: int = 4) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, float):
        return f"{value:.{ndigits}f}"
    return str(value)


def evaluate(samples_dir: Path, output_dir: Path) -> dict:
    output_dir.mkdir(parents=True, exist_ok=True)
    images = sorted(
        p for p in samples_dir.iterdir()
        if p.is_file() and p.suffix.lower() in IMAGE_EXTS
    ) if samples_dir.exists() else []

    rows = []
    suspicious = []
    errors = []
    total = 0
    hand_detected_count = 0
    fallback_count = 0
    three_lines = 0
    at_least_one = 0
    per_line_detected = {k: 0 for k in LINE_KEYS}
    confidences_detected = {k: [] for k in LINE_KEYS}
    confidences_all = {k: [] for k in LINE_KEYS}
    lengths_detected = {k: [] for k in LINE_KEYS}
    times_ms = []

    for img_path in images:
        total += 1
        t0 = time.perf_counter()
        try:
            result, meta = infer.segment_palm_lines_debug(img_path)
            overlay_path = output_dir / f"{img_path.stem}_overlay.png"
            overlay.draw_overlay(img_path, result, meta, overlay_path)
        except Exception as exc:  # noqa: BLE001
            elapsed_ms = (time.perf_counter() - t0) * 1000
            errors.append({"filename": img_path.name, "error": f"{type(exc).__name__}: {exc}"})
            rows.append(
                {
                    "filename": img_path.name,
                    "error": f"{type(exc).__name__}: {exc}",
                    "time_ms": round(elapsed_ms, 1),
                }
            )
            times_ms.append(elapsed_ms)
            continue
        elapsed_ms = (time.perf_counter() - t0) * 1000
        times_ms.append(elapsed_ms)

        if meta.get("hand_detected"):
            hand_detected_count += 1
        if meta.get("roi_fallback"):
            fallback_count += 1

        detected_flags = []
        row = {
            "filename": img_path.name,
            "hand_detected": meta.get("hand_detected"),
            "roi_fallback": meta.get("roi_fallback"),
            "time_ms": round(elapsed_ms, 1),
        }

        for key in LINE_KEYS:
            line = result["lines"][key]
            detected = bool(line.get("detected"))
            detected_flags.append(detected)
            points = line.get("points") or []
            length = _polyline_length(points) if detected else 0.0
            confidence = float(line.get("confidence", 0.0)) if detected else 0.0

            row[f"{key}_detected"] = detected
            row[f"{key}_confidence"] = round(confidence, 4)
            row[f"{key}_length"] = round(length, 4)

            if detected:
                per_line_detected[key] += 1
                confidences_detected[key].append(confidence)
                lengths_detected[key].append(length)
                line_with_key = dict(line)
                line_with_key["_key"] = key
                reasons, info = _suspicion_reasons(line_with_key, line, meta)
                if reasons:
                    suspicious.append(
                        {
                            "filename": img_path.name,
                            "line": key,
                            "reasons": reasons,
                            "confidence": round(confidence, 4),
                            "length": round(info["length"], 4),
                            "straightness": info["straightness"],
                            "deviation_ratio": info.get("deviation_ratio"),
                            "note": line.get("note", ""),
                        }
                    )
            confidences_all[key].append(confidence)

        if all(detected_flags):
            three_lines += 1
        if any(detected_flags):
            at_least_one += 1
        rows.append(row)

    def _mean(values: list[float]) -> float | None:
        return round(sum(values) / len(values), 4) if values else None

    all_detected_conf = [c for k in LINE_KEYS for c in confidences_detected[k]]
    all_conf = [c for k in LINE_KEYS for c in confidences_all[k]]

    report = {
        "samples_dir": str(samples_dir),
        "total_images": total,
        "errors": errors,
        "hand_detected_count": hand_detected_count,
        "hand_detected_pct": round(100 * hand_detected_count / total, 1) if total else None,
        "roi_fallback_count": fallback_count,
        "roi_fallback_pct": round(100 * fallback_count / total, 1) if total else None,
        "images_with_all_3_lines": three_lines,
        "images_with_all_3_lines_pct": round(100 * three_lines / total, 1) if total else None,
        "images_with_at_least_1_line": at_least_one,
        "images_with_at_least_1_line_pct": round(100 * at_least_one / total, 1) if total else None,
        "per_line_detected": {
            k: {
                "count": per_line_detected[k],
                "pct": round(100 * per_line_detected[k] / total, 1) if total else None,
            }
            for k in LINE_KEYS
        },
        "mean_confidence_detected": {
            **{k: _mean(confidences_detected[k]) for k in LINE_KEYS},
            "overall": _mean(all_detected_conf),
        },
        "mean_confidence_all_lines_including_undetected": {
            **{k: _mean(confidences_all[k]) for k in LINE_KEYS},
            "overall": _mean(all_conf),
        },
        "mean_line_length_detected": {k: _mean(lengths_detected[k]) for k in LINE_KEYS},
        "mean_time_ms": round(sum(times_ms) / len(times_ms), 1) if times_ms else None,
        "suspected_invented_or_odd_masks": suspicious,
        "notes": [
            "Deteccion: mascara >=30px y esqueleto >=25px en el crop 512x512.",
            "confidence = probabilidad media (softmax) de la clase sobre los pixeles de su mascara.",
            "Los flags de sospecha son heuristicas para revision humana, no veredictos.",
            "Si MediaPipe no detecta mano se usa la imagen completa como ROI (roi_fallback=true).",
        ],
    }

    fieldnames = [
        "filename",
        "heart_detected",
        "heart_confidence",
        "heart_length",
        "head_detected",
        "head_confidence",
        "head_length",
        "life_detected",
        "life_confidence",
        "life_length",
        "hand_detected",
        "roi_fallback",
        "time_ms",
        "error",
    ]
    with open(output_dir / "metrics.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({k: _fmt(row.get(k)) for k in fieldnames})

    with open(output_dir / "report.json", "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)

    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluacion Palm Line Reader con fotos reales")
    parser.add_argument("--samples", default=str(ROOT / "samples"))
    parser.add_argument("--output", default=str(ROOT / "output"))
    args = parser.parse_args()

    samples_dir = Path(args.samples)
    output_dir = Path(args.output)
    report = evaluate(samples_dir, output_dir)
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
