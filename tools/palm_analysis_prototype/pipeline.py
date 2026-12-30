"""Pipeline OpenCV experimental para detectar lineas de la palma.

Hipótesis a medir: segmentación de piel por HSV -> ROI de la mano ->
crestas por gradiente Sobel + umbral adaptativo -> esqueleto -> polilíneas
-> clasificación anatómica heurística. No integrado a la aplicación.
"""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from PIL import Image, ImageOps

MIN_SKIN_AREA_RATIO = 0.01
MAX_SKELETON_ITERATIONS = 60

LINE_KEYS = ("heart", "head", "life")

_NEIGHBOR_OFFSETS = (
    (-1, -1),
    (-1, 0),
    (-1, 1),
    (0, -1),
    (0, 1),
    (1, -1),
    (1, 0),
    (1, 1),
)


def load_image_bgr(image_path: str | Path) -> tuple[np.ndarray, bool]:
    """Carga una imagen corrigiendo orientación EXIF con PIL."""
    path = Path(image_path)
    with Image.open(path) as pil_image:
        try:
            exif = pil_image.getexif()
            orientation = exif.get(274, 1) if exif else 1
        except Exception:
            orientation = 1

        corrected = ImageOps.exif_transpose(pil_image)
        if corrected.mode in ("RGBA", "LA") or "transparency" in corrected.info:
            rgba = corrected.convert("RGBA")
            background = Image.new("RGB", rgba.size, (255, 255, 255))
            background.paste(rgba, mask=rgba.split()[-1])
            rgb_image = background
        else:
            rgb_image = corrected.convert("RGB")
        rgb = np.asarray(rgb_image)

    bgr = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
    return bgr, orientation not in (None, 1)


def _skin_mask(bgr: np.ndarray) -> np.ndarray:
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
    lower_a = np.array([0, 40, 80], dtype=np.uint8)
    upper_a = np.array([25, 170, 220], dtype=np.uint8)
    lower_b = np.array([160, 40, 80], dtype=np.uint8)
    upper_b = np.array([180, 170, 220], dtype=np.uint8)

    mask_a = cv2.inRange(hsv, lower_a, upper_a)
    mask_b = cv2.inRange(hsv, lower_b, upper_b)
    mask = cv2.bitwise_or(mask_a, mask_b)

    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel, iterations=2)
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel, iterations=1)
    return mask


def _find_hand_roi(
    mask: np.ndarray,
) -> tuple[tuple[int, int, int, int], np.ndarray | None]:
    height, width = mask.shape[:2]
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if contours:
        largest = max(contours, key=cv2.contourArea)
        area = cv2.contourArea(largest)
        x, y, w, h = cv2.boundingRect(largest)
        if area >= MIN_SKIN_AREA_RATIO * height * width and w > 0 and h > 0:
            return (int(x), int(y), int(w), int(h)), largest
    return (0, 0, int(width), int(height)), None


def _hand_interior_mask(
    shape: tuple[int, ...],
    contour: np.ndarray | None,
    roi: tuple[int, int, int, int],
) -> np.ndarray:
    mask = np.zeros(shape[:2], dtype=np.uint8)
    if contour is None:
        mask[:] = 255
        return mask

    cv2.drawContours(mask, [contour], -1, 255, thickness=cv2.FILLED)
    _, _, roi_w, roi_h = roi
    margin = max(3, int(round(min(roi_w, roi_h) * 0.03)))

    distance = cv2.distanceTransform(mask, cv2.DIST_L2, 5)
    eroded = np.where(distance > margin, 255, 0).astype(np.uint8)
    if cv2.countNonZero(eroded) < 0.2 * roi_w * roi_h:
        eroded = np.where(distance > 3, 255, 0).astype(np.uint8)
    return eroded


def _ridge_binary(roi_bgr: np.ndarray, interior_roi: np.ndarray) -> np.ndarray:
    gray = cv2.cvtColor(roi_bgr, cv2.COLOR_BGR2GRAY)

    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    enhanced = clahe.apply(gray)
    smoothed = cv2.bilateralFilter(enhanced, 9, 75, 75)

    grad_x = cv2.Sobel(smoothed, cv2.CV_32F, 1, 0, ksize=3)
    grad_y = cv2.Sobel(smoothed, cv2.CV_32F, 0, 1, ksize=3)
    magnitude = cv2.magnitude(grad_x, grad_y)
    magnitude_u8 = cv2.normalize(magnitude, None, 0, 255, cv2.NORM_MINMAX).astype(np.uint8)
    magnitude_u8 = cv2.GaussianBlur(magnitude_u8, (5, 5), 0)

    binary = cv2.adaptiveThreshold(
        magnitude_u8,
        255,
        cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
        cv2.THRESH_BINARY,
        31,
        5,
    )
    close_kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    open_kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    binary = cv2.morphologyEx(binary, cv2.MORPH_CLOSE, close_kernel, iterations=1)
    binary = cv2.morphologyEx(binary, cv2.MORPH_OPEN, open_kernel, iterations=1)
    binary = cv2.bitwise_and(binary, interior_roi)
    return binary


def zhang_suen_thinning(binary: np.ndarray) -> np.ndarray:
    """Esqueleto Zhang-Suen vectorizado como respaldo de cv2.ximgproc."""
    image = (binary > 0).astype(np.uint8)
    if image.size == 0 or not image.any():
        return np.zeros_like(image) * 255

    padded = np.pad(image, 2, mode="constant", constant_values=0)
    for _ in range(MAX_SKELETON_ITERATIONS):
        changed = False
        for step in (0, 1):
            center = padded[2:-2, 2:-2]
            p2 = padded[1:-3, 2:-2]
            p3 = padded[1:-3, 3:-1]
            p4 = padded[2:-2, 3:-1]
            p5 = padded[3:-1, 3:-1]
            p6 = padded[3:-1, 2:-2]
            p7 = padded[3:-1, 1:-3]
            p8 = padded[2:-2, 1:-3]
            p9 = padded[1:-3, 1:-3]

            neighbors = [p2, p3, p4, p5, p6, p7, p8, p9, p2]
            neighbor_count = sum(neighbors[:8])
            transitions = np.zeros_like(center)
            for index in range(8):
                transitions += (
                    (neighbors[index] == 0) & (neighbors[index + 1] == 1)
                ).astype(np.uint8)

            if step == 0:
                condition_a = (p2 * p4 * p6) == 0
                condition_b = (p4 * p6 * p8) == 0
            else:
                condition_a = (p2 * p4 * p8) == 0
                condition_b = (p2 * p6 * p8) == 0

            remove = (
                (center == 1)
                & (neighbor_count >= 2)
                & (neighbor_count <= 6)
                & (transitions == 1)
                & condition_a
                & condition_b
            )
            if np.any(remove):
                center[remove] = 0
                changed = True
        if not changed:
            break

    skeleton = padded[2:-2, 2:-2]
    return (skeleton * 255).astype(np.uint8)


def skeletonize(binary: np.ndarray) -> np.ndarray:
    if hasattr(cv2, "ximgproc") and hasattr(cv2.ximgproc, "thinning"):
        try:
            return cv2.ximgproc.thinning(binary)
        except Exception:
            pass
    return zhang_suen_thinning(binary)


def _extract_candidates(
    skeleton: np.ndarray,
    roi_w: int,
    roi_h: int,
) -> list[dict[str, Any]]:
    binary = (skeleton > 0).astype(np.uint8)
    component_count, labels = cv2.connectedComponents(binary, connectivity=8)
    epsilon = max(1.0, 0.005 * max(roi_w, roi_h))
    min_length = 0.15 * roi_w
    candidates: list[dict[str, Any]] = []

    for label in range(1, component_count):
        ys, xs = np.where(labels == label)
        if len(xs) < 2:
            continue
        points = list(zip(xs.tolist(), ys.tolist()))
        coord_set = set(points)

        adjacency_lists: dict[tuple[int, int], list[tuple[int, int]]] = {
            point: [] for point in points
        }
        for x, y in points:
            for dx, dy in _NEIGHBOR_OFFSETS:
                neighbor = (x + dx, y + dy)
                if neighbor in coord_set:
                    adjacency_lists[(x, y)].append(neighbor)

        degrees = {
            point: len(neighbors) for point, neighbors in adjacency_lists.items()
        }
        adjacency = {point: set(neighbors) for point, neighbors in adjacency_lists.items()}
        edges: set[tuple[tuple[int, int], tuple[int, int]]] = set()
        for point, neighbors in adjacency.items():
            for neighbor in neighbors:
                if point < neighbor:
                    edges.add((point, neighbor))

        raw_paths: list[list[tuple[int, int]]] = []
        while edges:
            start = next(
                (point for point, neighbors in adjacency.items() if len(neighbors) == 1),
                None,
            )
            if start is None:
                start = next(
                    (point for point, neighbors in adjacency.items() if neighbors),
                    None,
                )
            if start is None:
                break

            path = [start]
            current = start
            previous: tuple[int, int] | None = None
            while adjacency[current]:
                options = sorted(adjacency[current])
                if previous is not None and previous in options and len(options) > 1:
                    options.remove(previous)
                if previous is not None and len(options) > 1:
                    direction_x = current[0] - previous[0]
                    direction_y = current[1] - previous[1]
                    direction_norm = max(
                        1e-9, (direction_x**2 + direction_y**2) ** 0.5
                    )

                    def _continue_score(
                        candidate: tuple[int, int],
                        current_point: tuple[int, int] = current,
                        dir_x: int = direction_x,
                        dir_y: int = direction_y,
                        dir_norm: float = direction_norm,
                    ) -> float:
                        step_x = candidate[0] - current_point[0]
                        step_y = candidate[1] - current_point[1]
                        step_norm = max(1e-9, (step_x**2 + step_y**2) ** 0.5)
                        return (
                            dir_x * step_x + dir_y * step_y
                        ) / (dir_norm * step_norm)

                    options.sort(key=_continue_score, reverse=True)
                nxt = options[0]
                adjacency[current].remove(nxt)
                adjacency[nxt].remove(current)
                edges.discard((current, nxt) if current < nxt else (nxt, current))
                path.append(nxt)
                previous = current
                current = nxt
            raw_paths.append(path)

        for raw_path in raw_paths:
            if len(raw_path) < 2:
                continue
            contour = np.array(raw_path, dtype=np.float32).reshape(-1, 1, 2)
            approximated = cv2.approxPolyDP(contour, epsilon, False).reshape(-1, 2)
            if len(approximated) < 2:
                approximated = np.array(
                    [raw_path[0], raw_path[-1]], dtype=np.float32
                )
            approximated = approximated.astype(np.float32)

            deltas = np.diff(approximated, axis=0)
            length = float(np.hypot(deltas[:, 0], deltas[:, 1]).sum())
            if length < min_length:
                continue

            centroid_x = float(approximated[:, 0].mean())
            centroid_y = float(approximated[:, 1].mean())
            centered = approximated.astype(np.float64) - np.array(
                [centroid_x, centroid_y], dtype=np.float64
            )
            covariance = np.cov(centered.T)
            eigenvalues, eigenvectors = np.linalg.eigh(covariance)
            principal = eigenvectors[:, int(np.argmax(eigenvalues))]
            angle = abs(float(np.degrees(np.arctan2(principal[1], principal[0]))))
            if angle > 90:
                angle = 180 - angle

            chord = float(
                np.hypot(
                    approximated[-1, 0] - approximated[0, 0],
                    approximated[-1, 1] - approximated[0, 1],
                )
            )
            curvature = length / chord if chord > 0 else 1.0
            clean_pixel_ratio = float(
                np.mean(
                    [1.0 if 1 <= degrees[point] <= 2 else 0.0 for point in raw_path]
                )
            )
            continuity = 0.5 + 0.5 * clean_pixel_ratio

            candidates.append(
                {
                    "points": approximated,
                    "length": length,
                    "length_ratio": length / max(roi_w, roi_h),
                    "continuity": max(0.0, min(1.0, continuity)),
                    "centroid_x": centroid_x,
                    "centroid_y": centroid_y,
                    "cx": centroid_x / roi_w,
                    "cy": centroid_y / roi_h,
                    "top_y": float(approximated[:, 1].min()) / roi_h,
                    "bottom_y": float(approximated[:, 1].max()) / roi_h,
                    "angle": angle,
                    "curvature": curvature,
                }
            )
    return candidates


def _evaluate_for_concept(concept: str, candidate: dict[str, Any]) -> float | None:
    cx = candidate["cx"]
    cy = candidate["cy"]
    angle = candidate["angle"]
    curvature = candidate["curvature"]
    bottom_extent = candidate["bottom_y"] - cy
    vertical_span = candidate["bottom_y"] - candidate["top_y"]

    if concept == "heart":
        if cy >= 0.45 or angle >= 30:
            return None
        position = max(0.0, 1.0 - abs(cy - 0.28) / 0.28)
        orientation = max(0.0, 1.0 - angle / 30.0)
        return 0.65 * position + 0.35 * orientation

    if concept == "head":
        if not (0.45 <= cy < 0.65) or angle >= 30:
            return None
        position = max(0.0, 1.0 - abs(cy - 0.55) / 0.20)
        orientation = max(0.0, 1.0 - angle / 30.0)
        return 0.60 * position + 0.40 * orientation

    if concept == "life":
        vertical_or_curved = angle >= 60 or curvature >= 1.25
        extends_downward = bottom_extent >= 0.12 and vertical_span >= 0.20
        starts_in_palm = candidate["top_y"] >= 0.20
        if (
            cx >= 0.40
            or not vertical_or_curved
            or not extends_downward
            or not starts_in_palm
        ):
            return None
        position = 1.0 - 0.5 * (cx / 0.40)
        angle_score = max(0.0, min(1.0, (angle - 45.0) / 45.0))
        curvature_score = max(0.0, min(1.0, (curvature - 1.0) / 0.5))
        vertical_score = max(angle_score, curvature_score)
        downward_score = max(0.0, min(1.0, vertical_span / 0.35))
        return 0.35 * position + 0.35 * vertical_score + 0.30 * downward_score

    return None


def _normalize_points(
    points: np.ndarray,
    roi: tuple[int, int, int, int],
    image_width: int,
    image_height: int,
) -> list[list[float]]:
    roi_x, roi_y, _, _ = roi
    normalized: list[list[float]] = []
    for x, y in points:
        norm_x = (float(x) + roi_x) / image_width
        norm_y = (float(y) + roi_y) / image_height
        normalized.append(
            [
                round(max(0.0, min(1.0, norm_x)), 4),
                round(max(0.0, min(1.0, norm_y)), 4),
            ]
        )
    return normalized


def analyze_palm(image_path: str | Path) -> dict[str, Any]:
    """Ejecuta el pipeline experimental sobre una foto de palma."""
    start = time.perf_counter()
    bgr, orientation_corrected = load_image_bgr(image_path)
    image_height, image_width = bgr.shape[:2]

    mask = _skin_mask(bgr)
    roi, contour = _find_hand_roi(mask)
    roi_x, roi_y, roi_w, roi_h = roi
    roi_bgr = bgr[roi_y : roi_y + roi_h, roi_x : roi_x + roi_w]

    interior_mask = _hand_interior_mask(bgr.shape, contour, roi)
    interior_roi = interior_mask[roi_y : roi_y + roi_h, roi_x : roi_x + roi_w]

    binary = _ridge_binary(roi_bgr, interior_roi)
    skeleton = skeletonize(binary)
    candidates = _extract_candidates(skeleton, roi_w, roi_h)

    lines: dict[str, dict[str, Any]] = {
        key: {
            "detected": False,
            "confidence": 0.0,
            "points": [],
            "length_ratio": 0.0,
        }
        for key in LINE_KEYS
    }

    max_dimension = max(roi_w, roi_h)
    for key in LINE_KEYS:
        best_candidate: dict[str, Any] | None = None
        best_confidence = 0.0

        for candidate in candidates:
            coherence = _evaluate_for_concept(key, candidate)
            if coherence is None:
                continue
            length_normalized = min(
                1.0, candidate["length"] / (0.35 * max_dimension)
            )
            confidence = max(
                0.0,
                min(
                    1.0,
                    length_normalized
                    * candidate["continuity"]
                    * max(0.0, min(1.0, coherence)),
                ),
            )
            if confidence > best_confidence:
                best_confidence = confidence
                best_candidate = candidate

        if best_candidate is not None:
            lines[key] = {
                "detected": True,
                "confidence": round(best_confidence, 4),
                "points": _normalize_points(
                    best_candidate["points"], roi, image_width, image_height
                ),
                "length_ratio": round(float(best_candidate["length_ratio"]), 4),
            }

    elapsed_ms = (time.perf_counter() - start) * 1000.0
    return {
        "image": {
            "width": int(image_width),
            "height": int(image_height),
            "orientation_corrected": bool(orientation_corrected),
        },
        "hand_roi": {
            "x": int(roi_x),
            "y": int(roi_y),
            "w": int(roi_w),
            "h": int(roi_h),
        },
        "lines": lines,
        "processing_time_ms": round(elapsed_ms, 2),
    }
