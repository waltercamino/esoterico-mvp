"""Dibuja overlays de diagnóstico sobre la foto original."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import cv2
import numpy as np

from pipeline import load_image_bgr

ROI_COLOR = (117, 136, 133)  # #858875 en RGB -> BGR
LINE_STYLES: dict[str, tuple[tuple[int, int, int], str]] = {
    "heart": ((115, 154, 196), "Corazon"),  # #C49A73
    "head": ((53, 68, 61), "Cabeza"),  # #3D4435
    "life": ((76, 63, 113), "Vida"),  # #713F4C
}


def _to_pixels(
    normalized_points: list[list[float]],
    width: int,
    height: int,
) -> np.ndarray:
    if not normalized_points:
        return np.empty((0, 2), dtype=np.int32)
    points = [
        [
            int(round(point[0] * (width - 1))),
            int(round(point[1] * (height - 1))),
        ]
        for point in normalized_points
    ]
    return np.array(points, dtype=np.int32)


def render_overlay(
    image_path: str | Path,
    analysis: dict[str, Any],
    output_path: str | Path,
) -> Path:
    """Guarda un PNG con ROI, líneas detectadas y etiquetas de confianza."""
    bgr, _ = load_image_bgr(image_path)
    canvas = bgr.copy()
    height, width = canvas.shape[:2]

    roi = analysis.get("hand_roi", {})
    roi_x = int(roi.get("x", 0))
    roi_y = int(roi.get("y", 0))
    roi_w = int(roi.get("w", 0))
    roi_h = int(roi.get("h", 0))
    if roi_w > 0 and roi_h > 0:
        cv2.rectangle(
            canvas,
            (roi_x, roi_y),
            (roi_x + roi_w - 1, roi_y + roi_h - 1),
            ROI_COLOR,
            2,
        )

    lines = analysis.get("lines", {})
    for key, (color, label) in LINE_STYLES.items():
        line_info = lines.get(key, {})
        if not line_info.get("detected"):
            continue
        points = _to_pixels(line_info.get("points", []), width, height)
        if len(points) < 2:
            continue
        cv2.polylines(
            canvas,
            [points.reshape(-1, 1, 2)],
            False,
            color,
            3,
            lineType=cv2.LINE_AA,
        )

        confidence = float(line_info.get("confidence", 0.0))
        text = f"{label} {confidence:.2f}"
        anchor_index = int(np.argmin(points[:, 1]))
        text_x = int(points[anchor_index, 0])
        text_y = max(14, int(points[anchor_index, 1]) - 8)
        cv2.putText(
            canvas,
            text,
            (text_x, text_y),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.45,
            (255, 255, 255),
            3,
            lineType=cv2.LINE_AA,
        )
        cv2.putText(
            canvas,
            text,
            (text_x, text_y),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.45,
            color,
            1,
            lineType=cv2.LINE_AA,
        )

    destination = Path(output_path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    if not cv2.imwrite(str(destination), canvas):
        raise RuntimeError(f"No se pudo guardar el overlay en {destination}")
    return destination
