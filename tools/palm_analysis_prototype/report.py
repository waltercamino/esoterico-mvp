"""Generación de métricas CSV y resumen JSON del prototipo."""

from __future__ import annotations

import csv
import json
import statistics
from pathlib import Path
from typing import Any

LINE_KEYS = ("heart", "head", "life")
CONFIDENCE_THRESHOLD = 0.6

CSV_COLUMNS = [
    "filename",
    "time_ms",
    "heart_detected",
    "heart_confidence",
    "head_detected",
    "head_confidence",
    "life_detected",
    "life_confidence",
    "roi_area_ratio",
]


def write_metrics_csv(results: list[dict[str, Any]], csv_path: str | Path) -> Path:
    destination = Path(csv_path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=CSV_COLUMNS)
        writer.writeheader()
        for result in results:
            analysis = result["analysis"]
            image = analysis["image"]
            roi = analysis["hand_roi"]
            lines = analysis["lines"]
            image_area = max(1, image["width"] * image["height"])
            roi_area_ratio = (roi["w"] * roi["h"]) / image_area
            writer.writerow(
                {
                    "filename": result["filename"],
                    "time_ms": round(float(analysis["processing_time_ms"]), 2),
                    "heart_detected": lines["heart"]["detected"],
                    "heart_confidence": round(
                        float(lines["heart"]["confidence"]), 4
                    ),
                    "head_detected": lines["head"]["detected"],
                    "head_confidence": round(
                        float(lines["head"]["confidence"]), 4
                    ),
                    "life_detected": lines["life"]["detected"],
                    "life_confidence": round(
                        float(lines["life"]["confidence"]), 4
                    ),
                    "roi_area_ratio": round(roi_area_ratio, 4),
                }
            )
    return destination


def build_summary(results: list[dict[str, Any]]) -> dict[str, Any]:
    total = len(results)
    detections: dict[str, dict[str, Any]] = {}

    for key in LINE_KEYS:
        confidences = [
            float(result["analysis"]["lines"][key]["confidence"])
            for result in results
            if result["analysis"]["lines"][key]["detected"]
        ]
        detections[key] = {
            "count": len(confidences),
            "mean_confidence": round(statistics.mean(confidences), 4)
            if confidences
            else 0.0,
            "median_confidence": round(statistics.median(confidences), 4)
            if confidences
            else 0.0,
        }

    all_three_above = sum(
        1
        for result in results
        if all(
            float(result["analysis"]["lines"][key]["confidence"])
            > CONFIDENCE_THRESHOLD
            for key in LINE_KEYS
        )
    )
    at_least_one_above = sum(
        1
        for result in results
        if any(
            float(result["analysis"]["lines"][key]["confidence"])
            > CONFIDENCE_THRESHOLD
            for key in LINE_KEYS
        )
    )
    times = [float(result["analysis"]["processing_time_ms"]) for result in results]

    return {
        "total_imagenes": total,
        "detecciones_por_linea": detections,
        "porcentaje_todas_3_confianza_mayor_0_6": round(
            100.0 * all_three_above / total, 2
        )
        if total
        else 0.0,
        "porcentaje_al_menos_1_confianza_mayor_0_6": round(
            100.0 * at_least_one_above / total, 2
        )
        if total
        else 0.0,
        "tiempo_promedio_ms": round(statistics.mean(times), 2) if times else 0.0,
    }


def write_report_json(
    results: list[dict[str, Any]], json_path: str | Path
) -> dict[str, Any]:
    summary = build_summary(results)
    destination = Path(json_path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("w", encoding="utf-8") as handle:
        json.dump(summary, handle, ensure_ascii=False, indent=2)
    return summary
