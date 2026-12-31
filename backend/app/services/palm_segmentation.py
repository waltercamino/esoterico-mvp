from __future__ import annotations

import io
import math
from collections import deque
from pathlib import Path

import cv2
import mediapipe as mp
import numpy as np
import onnxruntime as ort
from mediapipe.tasks import python as mp_tasks
from mediapipe.tasks.python import vision as mp_vision
from PIL import Image, ImageOps

from ..core.config import settings

BACKEND_DIR = Path(__file__).resolve().parents[2]

MODEL_SIZE = 512
IMAGENET_MEAN = np.array([0.485, 0.456, 0.406], dtype=np.float32)
IMAGENET_STD = np.array([0.229, 0.224, 0.225], dtype=np.float32)
CLASS_INDEX = {"heart": 1, "head": 2, "life": 3}

WRIST = 0
MIDDLE_MCP = 9
CROP_MARGIN = 100

MIN_MASK_PIXELS = 30
MIN_SKELETON_PIXELS = 25
MAX_POINTS = 80
APPROX_EPSILON = 2.0

MODEL_NAME = "palm-line-reader-onnx"

_landmarker = None
_session = None


def _model_dir() -> Path:
    path = Path(settings.PALM_SEGMENTATION_MODEL_DIR)
    if not path.is_absolute():
        path = BACKEND_DIR / path
    return path


def get_landmarker():
    global _landmarker
    if _landmarker is None:
        model_path = _model_dir() / settings.PALM_LANDMARKER_FILE
        options = mp_vision.HandLandmarkerOptions(
            base_options=mp_tasks.BaseOptions(model_asset_path=str(model_path)),
            num_hands=1,
            min_hand_detection_confidence=0.3,
        )
        _landmarker = mp_vision.HandLandmarker.create_from_options(options)
    return _landmarker


def get_session():
    global _session
    if _session is None:
        model_path = _model_dir() / settings.PALM_SEGMENTATION_MODEL_FILE
        opts = ort.SessionOptions()
        opts.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
        _session = ort.InferenceSession(
            str(model_path),
            sess_options=opts,
            providers=["CPUExecutionProvider"],
        )
    return _session


def _load_image(image_bytes: bytes) -> np.ndarray:
    with Image.open(io.BytesIO(image_bytes)) as im:
        im = ImageOps.exif_transpose(im).convert("RGB")
        return np.array(im)


def _rotate_points(pts: np.ndarray, M: np.ndarray) -> np.ndarray:
    return pts @ M[:, :2].T + M[:, 2]


def _detect_hand(rgb: np.ndarray) -> dict:
    h, w = rgb.shape[:2]
    mp_img = mp.Image(image_format=mp.ImageFormat.SRGB, data=np.ascontiguousarray(rgb))
    res = get_landmarker().detect(mp_img)
    if not res.hand_landmarks:
        return {"detected": False}
    lm = res.hand_landmarks[0]
    pts = np.array([[p.x * w, p.y * h] for p in lm], dtype=np.float64)
    handedness = ""
    if res.handedness and res.handedness[0]:
        handedness = res.handedness[0][0].category_name
    return {"detected": True, "points": pts, "handedness": handedness}


def _crop_palm(rgb: np.ndarray, margin: int = CROP_MARGIN) -> dict:
    h, w = rgb.shape[:2]
    hand = _detect_hand(rgb)
    if not hand["detected"]:
        return {"detected": False, "orig_w": w, "orig_h": h}

    pts = hand["points"]
    v = pts[MIDDLE_MCP] - pts[WRIST]
    theta = math.degrees(math.atan2(v[0], -v[1]))
    center = tuple(pts.mean(axis=0))

    best_M = None
    best_dx = None
    for ang in (theta, -theta):
        M = cv2.getRotationMatrix2D(center, ang, 1.0)
        rp = _rotate_points(pts, M)
        if rp[MIDDLE_MCP][1] >= rp[WRIST][1]:
            continue
        dx = abs(rp[MIDDLE_MCP][0] - rp[WRIST][0])
        if best_dx is None or dx < best_dx:
            best_dx = dx
            best_M = M
    if best_M is None:
        best_M = cv2.getRotationMatrix2D(center, theta, 1.0)

    rp = _rotate_points(pts, best_M)
    x0, y0 = rp.min(axis=0) - margin
    x1, y1 = rp.max(axis=0) + margin
    out_w = max(1, int(math.ceil(x1 - x0)))
    out_h = max(1, int(math.ceil(y1 - y0)))

    M = best_M.copy()
    M[0, 2] -= x0
    M[1, 2] -= y0
    crop = cv2.warpAffine(rgb, M, (out_w, out_h), flags=cv2.INTER_LINEAR)

    flipped = hand["handedness"] != "Left"
    if flipped:
        crop = crop[:, ::-1, :]

    M_inv = cv2.invertAffineTransform(M)
    return {
        "detected": True,
        "crop": np.ascontiguousarray(crop),
        "M_inv": M_inv,
        "out_w": out_w,
        "out_h": out_h,
        "flipped": bool(flipped),
        "orig_w": w,
        "orig_h": h,
    }


def _preprocess(crop_rgb: np.ndarray) -> np.ndarray:
    img = cv2.resize(crop_rgb, (MODEL_SIZE, MODEL_SIZE), interpolation=cv2.INTER_LINEAR)
    x = img.astype(np.float32) / 255.0
    x = (x - IMAGENET_MEAN) / IMAGENET_STD
    return np.transpose(x, (2, 0, 1))[None, ...]


def _run_model(crop_rgb: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    session = get_session()
    inp = _preprocess(crop_rgb)
    input_name = session.get_inputs()[0].name
    logits = session.run(None, {input_name: inp})[0]
    logits = np.asarray(logits, dtype=np.float32)[0]
    shifted = logits - logits.max(axis=0, keepdims=True)
    exp = np.exp(shifted)
    probs = exp / exp.sum(axis=0, keepdims=True)
    mask = np.argmax(probs, axis=0).astype(np.uint8)
    return mask, probs


def _largest_component(binary: np.ndarray) -> np.ndarray:
    n, labels, stats, _ = cv2.connectedComponentsWithStats(binary.astype(np.uint8), connectivity=8)
    if n <= 1:
        return binary.astype(np.uint8)
    areas = stats[1:, cv2.CC_STAT_AREA]
    best = int(np.argmax(areas)) + 1
    return (labels == best).astype(np.uint8)


def _morphological_skeleton(binary: np.ndarray) -> np.ndarray:
    img = (binary * 255).astype(np.uint8)
    skel = np.zeros_like(img)
    element = cv2.getStructuringElement(cv2.MORPH_CROSS, (3, 3))
    while cv2.countNonZero(img) > 0:
        eroded = cv2.erode(img, element)
        temp = cv2.dilate(eroded, element)
        temp = cv2.subtract(img, temp)
        skel = cv2.bitwise_or(skel, temp)
        img = eroded
    return skel


def _skeletonize(binary: np.ndarray) -> np.ndarray:
    try:
        return cv2.ximgproc.thinning(
            (binary * 255).astype(np.uint8), thinningType=cv2.ximgproc.THINNING_ZHANGSUEN
        ) > 0
    except Exception:
        return _morphological_skeleton(binary.astype(np.uint8)) > 0


def _neighbors(p, pixels):
    x, y = p
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            if dx == 0 and dy == 0:
                continue
            q = (x + dx, y + dy)
            if q in pixels:
                yield q


def _bfs(start, pixels):
    prev = {start: None}
    dist = {start: 0}
    q = deque([start])
    farthest = start
    while q:
        p = q.popleft()
        if dist[p] > dist[farthest]:
            farthest = p
        for nb in _neighbors(p, pixels):
            if nb not in dist:
                dist[nb] = dist[p] + 1
                prev[nb] = p
                q.append(nb)
    return farthest, prev


def _ordered_centerline(skeleton: np.ndarray) -> list[tuple[int, int]] | None:
    ys, xs = np.nonzero(skeleton)
    if len(xs) == 0:
        return None
    pixels = set(zip(xs.tolist(), ys.tolist()))
    start = next(iter(pixels))
    a, _ = _bfs(start, pixels)
    b, prev = _bfs(a, pixels)
    path = []
    cur = b
    while cur is not None:
        path.append(cur)
        cur = prev[cur]
    path.reverse()
    return path


def _simplify_path(path: list[tuple[int, int]]) -> list[tuple[float, float]]:
    pts = np.array(path, dtype=np.float32).reshape(-1, 1, 2)
    epsilon = APPROX_EPSILON
    simplified = pts
    while epsilon > 0.5:
        simplified = cv2.approxPolyDP(pts, epsilon, False)
        if 3 <= len(simplified) <= MAX_POINTS:
            break
        if len(simplified) < 3 and len(path) >= 3:
            break
        epsilon *= 0.75
    out = [(float(p[0][0]), float(p[0][1])) for p in simplified]
    if len(out) == 2 and len(path) >= 3:
        mid = path[len(path) // 2]
        out = [out[0], (float(mid[0]), float(mid[1])), out[1]]
    if len(out) > MAX_POINTS:
        idx = np.linspace(0, len(out) - 1, MAX_POINTS).round().astype(int)
        out = [out[i] for i in sorted(set(idx.tolist()))]
    return out


def _map_points_to_original(points_512, crop_info) -> list[dict]:
    out_w = crop_info["out_w"]
    out_h = crop_info["out_h"]
    flipped = crop_info["flipped"]
    M_inv = crop_info["M_inv"]
    orig_w = crop_info["orig_w"]
    orig_h = crop_info["orig_h"]

    mapped = []
    for x, y in points_512:
        xc = (x + 0.5) * out_w / MODEL_SIZE - 0.5
        yc = (y + 0.5) * out_h / MODEL_SIZE - 0.5
        if flipped:
            xc = (out_w - 1) - xc
        p = M_inv[:, :2] @ np.array([xc, yc]) + M_inv[:, 2]
        nx = float(np.clip(p[0] / orig_w, 0.0, 1.0))
        ny = float(np.clip(p[1] / orig_h, 0.0, 1.0))
        mapped.append({"x": round(nx, 4), "y": round(ny, 4)})
    return mapped


def _quality(rgb: np.ndarray, palm_visible: bool) -> dict:
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    lap_var = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    sharpness = float(np.clip(lap_var / 500.0, 0.0, 1.0))
    gray_mean = float(gray.mean()) / 255.0
    lighting = float(np.clip(1.0 - abs(gray_mean - 0.5) / 0.5, 0.0, 1.0))
    return {
        "sharpness": round(sharpness, 4),
        "lighting": round(lighting, 4),
        "palm_visible": bool(palm_visible),
    }


def _empty_lines(note: str) -> dict:
    return {
        key: {"detected": False, "confidence": 0.0, "points": [], "note": note}
        for key in CLASS_INDEX
    }


def segment_palm_lines(image_bytes: bytes) -> dict:
    rgb = _load_image(image_bytes)
    crop_info = _crop_palm(rgb)
    if not crop_info["detected"]:
        return {
            "lines": _empty_lines("mano no detectada por MediaPipe"),
            "quality": _quality(rgb, False),
            "hand_shape": "indeterminada",
            "model_used": MODEL_NAME,
        }

    mask, probs = _run_model(crop_info["crop"])
    lines = {}
    for key, cls_idx in CLASS_INDEX.items():
        cls_mask = (mask == cls_idx).astype(np.uint8)
        area = int(cls_mask.sum())
        if area < MIN_MASK_PIXELS:
            lines[key] = {
                "detected": False,
                "confidence": 0.0,
                "points": [],
                "note": "sin mascara suficiente",
            }
            continue

        mean_prob = float(probs[cls_idx][cls_mask > 0].mean())
        largest = _largest_component(cls_mask)
        skeleton = _skeletonize(largest)
        path = _ordered_centerline(skeleton)
        if not path or len(path) < MIN_SKELETON_PIXELS:
            lines[key] = {
                "detected": False,
                "confidence": 0.0,
                "points": [],
                "note": "esqueleto insuficiente",
            }
            continue

        simplified = _simplify_path(path)
        points = _map_points_to_original(simplified, crop_info)
        lines[key] = {
            "detected": True,
            "confidence": round(mean_prob, 4),
            "points": points,
            "note": f"area={area}px, skel={len(path)}px",
        }

    return {
        "lines": lines,
        "quality": _quality(rgb, True),
        "hand_shape": "indeterminada",
        "model_used": MODEL_NAME,
    }
