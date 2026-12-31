"""Inferencia local aislada de Palm Line Reader (Fase C.4).

Reproduce el pipeline de vendor/pipeline/hand_preprocess.py + vendor/web/palmLines.js
en Python con onnxruntime, y devuelve el mismo contrato que consume el frontend
(backend/app/services/palm_vision_service.py).

NO modifica la aplicacion. Solo evaluacion tecnica.
"""

from __future__ import annotations

import math
import time
from collections import deque
from pathlib import Path

import cv2
import mediapipe as mp
import numpy as np
import onnxruntime as ort
from mediapipe.tasks import python as mp_tasks
from mediapipe.tasks.python import vision as mp_vision
from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parent
VENDOR = ROOT / "vendor"
MODEL_FP32 = VENDOR / "models" / "student_fp32.onnx"
MODEL_FP16 = VENDOR / "models" / "student_fp16.onnx"
LANDMARKER_MODEL = ROOT / "models" / "hand_landmarker.task"
if not LANDMARKER_MODEL.exists():
    LANDMARKER_MODEL = VENDOR / "pipeline" / "hand_landmarker.task"

MODEL_SIZE = 512
IMAGENET_MEAN = np.array([0.485, 0.456, 0.406], dtype=np.float32)
IMAGENET_STD = np.array([0.229, 0.224, 0.225], dtype=np.float32)
CLASS_INDEX = {"heart": 1, "head": 2, "life": 3}
CLASS_NAMES = {0: "background", 1: "heart", 2: "head", 3: "life"}

WRIST = 0
MIDDLE_MCP = 9
CROP_MARGIN = 100

MIN_MASK_PIXELS = 30
MIN_SKELETON_PIXELS = 25
MAX_POINTS = 80
APPROX_EPSILON = 2.0
ALLOW_FULL_IMAGE_FALLBACK = True

_landmarker = None
_session = None


def _get_landmarker():
    global _landmarker
    if _landmarker is None:
        options = mp_vision.HandLandmarkerOptions(
            base_options=mp_tasks.BaseOptions(model_asset_path=str(LANDMARKER_MODEL)),
            num_hands=1,
            min_hand_detection_confidence=0.3,
        )
        _landmarker = mp_vision.HandLandmarker.create_from_options(options)
    return _landmarker


def _get_session():
    global _session
    if _session is None:
        if MODEL_FP32.exists():
            model_path = MODEL_FP32
        else:
            model_path = MODEL_FP16
        opts = ort.SessionOptions()
        opts.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
        _session = ort.InferenceSession(
            str(model_path),
            sess_options=opts,
            providers=["CPUExecutionProvider"],
        )
    return _session


def load_image(image_path: str | Path) -> np.ndarray:
    """Carga RGB con correccion EXIF via PIL."""
    with Image.open(image_path) as im:
        im = ImageOps.exif_transpose(im).convert("RGB")
        return np.array(im)


def _rotate_points(pts: np.ndarray, M: np.ndarray) -> np.ndarray:
    return pts @ M[:, :2].T + M[:, 2]


def detect_hand(rgb: np.ndarray) -> dict:
    """MediaPipe HandLandmarker -> landmarks normalizados (pixeles)."""
    h, w = rgb.shape[:2]
    mp_img = mp.Image(image_format=mp.ImageFormat.SRGB, data=np.ascontiguousarray(rgb))
    res = _get_landmarker().detect(mp_img)
    if not res.hand_landmarks:
        return {"detected": False}
    lm = res.hand_landmarks[0]
    pts = np.array([[p.x * w, p.y * h] for p in lm], dtype=np.float64)
    handedness = ""
    if res.handedness and res.handedness[0]:
        handedness = res.handedness[0][0].category_name
    return {"detected": True, "points": pts, "handedness": handedness}


def crop_palm(rgb: np.ndarray, margin: int = CROP_MARGIN) -> dict:
    """Replica crop_and_rotate_hand de vendor/pipeline/hand_preprocess.py.

    Devuelve el recorte RGB fingers-up (espejado a mano "Left" si aplica) y la
    transformacion para volver a coordenadas de la imagen original.
    """
    h, w = rgb.shape[:2]
    hand = detect_hand(rgb)
    if not hand["detected"]:
        return {"detected": False}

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

    roi_corners = np.array(
        [[0, 0, 1], [out_w, 0, 1], [out_w, out_h, 1], [0, out_h, 1]], dtype=np.float64
    )
    if flipped:
        roi_corners[:, 0] = (out_w - 1) - roi_corners[:, 0]
    M_inv = cv2.invertAffineTransform(M)
    roi_poly = (roi_corners[:, :2] @ M_inv[:, :2].T + M_inv[:, 2]).tolist()

    return {
        "detected": True,
        "crop": np.ascontiguousarray(crop),
        "M": M,
        "M_inv": M_inv,
        "out_w": out_w,
        "out_h": out_h,
        "flipped": bool(flipped),
        "handedness": hand["handedness"],
        "roi_polygon": roi_poly,
        "orig_w": w,
        "orig_h": h,
        "landmarks": pts.tolist(),
    }


def _full_image_crop(rgb: np.ndarray) -> dict:
    h, w = rgb.shape[:2]
    identity = np.array([[1.0, 0.0, 0.0], [0.0, 1.0, 0.0]], dtype=np.float64)
    return {
        "detected": False,
        "crop": np.ascontiguousarray(rgb),
        "M": identity,
        "M_inv": identity.copy(),
        "out_w": w,
        "out_h": h,
        "flipped": False,
        "handedness": "",
        "roi_polygon": [[0.0, 0.0], [float(w), 0.0], [float(w), float(h)], [0.0, float(h)]],
        "orig_w": w,
        "orig_h": h,
        "landmarks": None,
    }


def preprocess(crop_rgb: np.ndarray) -> np.ndarray:
    img = cv2.resize(crop_rgb, (MODEL_SIZE, MODEL_SIZE), interpolation=cv2.INTER_LINEAR)
    x = img.astype(np.float32) / 255.0
    x = (x - IMAGENET_MEAN) / IMAGENET_STD
    return np.transpose(x, (2, 0, 1))[None, ...]


def run_model(crop_rgb: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Devuelve (mask 512x512 uint8, softmax probs 4x512x512 float32)."""
    session = _get_session()
    inp = preprocess(crop_rgb)
    input_name = session.get_inputs()[0].name
    logits = session.run(None, {input_name: inp})[0]
    logits = np.asarray(logits, dtype=np.float32)[0]  # 4,512,512
    shifted = logits - logits.max(axis=0, keepdims=True)
    exp = np.exp(shifted)
    probs = exp / exp.sum(axis=0, keepdims=True)
    mask = np.argmax(probs, axis=0).astype(np.uint8)
    return mask, probs


def _largest_component(binary: np.ndarray) -> tuple[np.ndarray, int]:
    n, labels, stats, _ = cv2.connectedComponentsWithStats(binary.astype(np.uint8), connectivity=8)
    if n <= 1:
        return binary.astype(np.uint8), 0
    areas = stats[1:, cv2.CC_STAT_AREA]
    best = int(np.argmax(areas)) + 1
    return (labels == best).astype(np.uint8), n - 1


def _skeletonize(binary: np.ndarray) -> np.ndarray:
    try:
        return cv2.ximgproc.thinning(
            (binary * 255).astype(np.uint8), thinningType=cv2.ximgproc.THINNING_ZHANGSUEN
        ) > 0
    except Exception:
        return _morphological_skeleton(binary.astype(np.uint8)) > 0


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
    return farthest, prev, dist


def _ordered_centerline(skeleton: np.ndarray) -> list[tuple[int, int]] | None:
    ys, xs = np.nonzero(skeleton)
    if len(xs) == 0:
        return None
    pixels = set(zip(xs.tolist(), ys.tolist()))
    start = next(iter(pixels))
    a, _, _ = _bfs(start, pixels)
    b, prev, _ = _bfs(a, pixels)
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


def segment_palm_lines_debug(image_path: str | Path) -> tuple[dict, dict]:
    """Devuelve (resultado_contrato, metadatos_para_overlay/medicion)."""
    t0 = time.perf_counter()
    rgb = load_image(image_path)
    orig_h, orig_w = rgb.shape[:2]

    crop_info = crop_palm(rgb)
    roi_fallback = False
    if not crop_info["detected"] and ALLOW_FULL_IMAGE_FALLBACK:
        crop_info = _full_image_crop(rgb)
        roi_fallback = True
    elif not crop_info["detected"]:
        result = {
            "lines": {
                k: {
                    "detected": False,
                    "confidence": 0.0,
                    "points": [],
                    "note": "mano no detectada por MediaPipe",
                }
                for k in ("heart", "head", "life")
            },
            "quality": _quality(rgb, False),
            "hand_shape": "indeterminada",
            "model_used": "palm-line-reader-onnx",
            "source": "segmentation",
        }
        meta = {
            "hand_detected": False,
            "roi_polygon": None,
            "mask": None,
            "crop": None,
            "inference_ms": round((time.perf_counter() - t0) * 1000, 1),
            "orig_w": orig_w,
            "orig_h": orig_h,
            "heart_mask": None,
            "head_mask": None,
            "life_mask": None,
            "roi_fallback": False,
            "line_stats": {},
        }
        return result, meta

    mask, probs = run_model(crop_info["crop"])
    total_px = MODEL_SIZE * MODEL_SIZE
    lines = {}
    debug_masks = {}
    line_stats = {}

    for key, cls_idx in CLASS_INDEX.items():
        cls_mask = (mask == cls_idx).astype(np.uint8)
        area = int(cls_mask.sum())
        debug_masks[key] = cls_mask

        if area < MIN_MASK_PIXELS:
            line_stats[key] = {
                "area": area,
                "skeleton_px": 0,
                "components": 0,
                "mean_prob": 0.0,
                "detected": False,
            }
            lines[key] = {
                "detected": False,
                "confidence": 0.0,
                "points": [],
                "note": f"sin mascara suficiente (px={area})",
            }
            continue

        mean_prob = float(probs[cls_idx][cls_mask > 0].mean())
        largest, n_components = _largest_component(cls_mask)
        skeleton = _skeletonize(largest)
        path = _ordered_centerline(skeleton)
        line_stats[key] = {
            "area": area,
            "skeleton_px": len(path) if path else 0,
            "components": int(n_components),
            "mean_prob": round(mean_prob, 4),
            "detected": bool(path and len(path) >= MIN_SKELETON_PIXELS),
        }
        if not path or len(path) < MIN_SKELETON_PIXELS:
            lines[key] = {
                "detected": False,
                "confidence": 0.0,
                "points": [],
                "note": f"esqueleto insuficiente (px={area}, skel={0 if not path else len(path)})",
            }
            continue

        simplified = _simplify_path(path)
        points = _map_points_to_original(simplified, crop_info)
        lines[key] = {
            "detected": True,
            "confidence": round(mean_prob, 4),
            "points": points,
            "note": (
                f"area={area}px ({area / total_px:.4%}), skel={len(path)}px, "
                f"components={n_components}, mean_prob={mean_prob:.3f}"
            ),
        }

    result = {
        "lines": lines,
        "quality": _quality(rgb, not roi_fallback),
        "hand_shape": "indeterminada",
        "model_used": "palm-line-reader-onnx",
        "source": "segmentation",
    }
    if roi_fallback:
        for line in result["lines"].values():
            line["note"] = (line["note"] + "; " if line["note"] else "") + "roi=imagen_completa (MediaPipe no detecto mano)"
    meta = {
        "hand_detected": not roi_fallback,
        "roi_fallback": roi_fallback,
        "roi_polygon": crop_info["roi_polygon"],
        "mask": mask,
        "crop": crop_info["crop"],
        "inference_ms": round((time.perf_counter() - t0) * 1000, 1),
        "orig_w": orig_w,
        "orig_h": orig_h,
        "heart_mask": debug_masks.get("heart"),
        "head_mask": debug_masks.get("head"),
        "life_mask": debug_masks.get("life"),
        "flipped": crop_info["flipped"],
        "line_stats": line_stats,
    }
    return result, meta


def segment_palm_lines(image_path: str | Path) -> dict:
    result, _ = segment_palm_lines_debug(image_path)
    return result


if __name__ == "__main__":
    import json
    import sys

    target = sys.argv[1] if len(sys.argv) > 1 else str(VENDOR / "examples" / "example_input.png")
    res, meta = segment_palm_lines_debug(target)
    print(json.dumps(res, indent=2, ensure_ascii=False))
    print(f"\n[debug] hand_detected={meta['hand_detected']} inference_ms={meta['inference_ms']}")
