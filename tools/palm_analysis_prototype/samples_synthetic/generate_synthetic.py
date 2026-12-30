"""Genera 3 imagenes sinteticas de 'mano' para el smoke test del prototipo."""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np

OUTPUT_DIR = Path(__file__).resolve().parent


def _draw_hand(
    width: int,
    height: int,
    skin_bgr: tuple[int, int, int],
    background_bgr: tuple[int, int, int],
    line_colors_bgr: tuple[tuple[int, int, int], tuple[int, int, int], tuple[int, int, int]],
    line_thickness: int,
    seed: int,
) -> np.ndarray:
    image = np.full((height, width, 3), background_bgr, dtype=np.uint8)

    horizontal = np.linspace(-14, 14, width, dtype=np.float32)[None, :, None]
    vertical = np.linspace(-10, 10, height, dtype=np.float32)[:, None, None]
    noise = np.random.default_rng(seed).normal(0, 2.5, image.shape)
    image = np.clip(
        image.astype(np.float32) + horizontal * 0.35 + vertical * 0.35 + noise,
        0,
        255,
    ).astype(np.uint8)

    center_x = width // 2
    palm_center_y = int(height * 0.52)
    palm_axes = (int(width * 0.30), int(height * 0.26))

    cv2.rectangle(
        image,
        (center_x - int(width * 0.16), int(height * 0.68)),
        (center_x + int(width * 0.16), height),
        skin_bgr,
        cv2.FILLED,
    )
    cv2.ellipse(
        image,
        (center_x, palm_center_y),
        palm_axes,
        0,
        0,
        360,
        skin_bgr,
        cv2.FILLED,
    )

    finger_specs = [
        (-0.21, 0.34, 0.055, 0.16),
        (-0.07, 0.30, 0.060, 0.18),
        (0.07, 0.31, 0.060, 0.17),
        (0.21, 0.36, 0.055, 0.15),
    ]
    for offset_x, center_y_ratio, axis_x_ratio, axis_y_ratio in finger_specs:
        cv2.ellipse(
            image,
            (center_x + int(width * offset_x), int(height * center_y_ratio)),
            (int(width * axis_x_ratio), int(height * axis_y_ratio)),
            0,
            0,
            360,
            skin_bgr,
            cv2.FILLED,
        )

    cv2.ellipse(
        image,
        (int(center_x - width * 0.29), int(height * 0.56)),
        (int(width * 0.075), int(height * 0.15)),
        25,
        0,
        360,
        skin_bgr,
        cv2.FILLED,
    )

    heart_points = np.array(
        [
            [int(width * 0.30), int(height * 0.395)],
            [int(width * 0.40), int(height * 0.365)],
            [int(width * 0.50), int(height * 0.355)],
            [int(width * 0.60), int(height * 0.368)],
            [int(width * 0.70), int(height * 0.400)],
        ],
        dtype=np.int32,
    )
    head_points = np.array(
        [
            [int(width * 0.27), int(height * 0.610)],
            [int(width * 0.38), int(height * 0.580)],
            [int(width * 0.50), int(height * 0.572)],
            [int(width * 0.62), int(height * 0.585)],
            [int(width * 0.73), int(height * 0.615)],
        ],
        dtype=np.int32,
    )
    life_points = np.array(
        [
            [int(width * 0.335), int(height * 0.420)],
            [int(width * 0.290), int(height * 0.510)],
            [int(width * 0.280), int(height * 0.600)],
            [int(width * 0.305), int(height * 0.685)],
            [int(width * 0.360), int(height * 0.755)],
        ],
        dtype=np.int32,
    )

    for points, color in zip(
        (heart_points, head_points, life_points), line_colors_bgr
    ):
        cv2.polylines(
            image,
            [points.reshape(-1, 1, 2)],
            False,
            color,
            line_thickness,
            lineType=cv2.LINE_AA,
        )

    return image


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    variants = [
        {
            "filename": "synthetic_01.png",
            "width": 720,
            "height": 960,
            "skin_bgr": (126, 155, 198),
            "background_bgr": (52, 42, 38),
            "line_colors_bgr": ((110, 70, 60), (55, 85, 45), (85, 50, 80)),
            "line_thickness": 5,
            "seed": 1,
        },
        {
            "filename": "synthetic_02.png",
            "width": 800,
            "height": 1000,
            "skin_bgr": (145, 172, 212),
            "background_bgr": (224, 230, 232),
            "line_colors_bgr": ((105, 65, 55), (50, 80, 45), (80, 45, 75)),
            "line_thickness": 6,
            "seed": 2,
        },
        {
            "filename": "synthetic_03.png",
            "width": 680,
            "height": 920,
            "skin_bgr": (100, 128, 172),
            "background_bgr": (130, 125, 120),
            "line_colors_bgr": ((100, 60, 50), (45, 75, 40), (75, 45, 70)),
            "line_thickness": 4,
            "seed": 3,
        },
    ]

    for variant in variants:
        filename = variant["filename"]
        image = _draw_hand(
            variant["width"],
            variant["height"],
            variant["skin_bgr"],
            variant["background_bgr"],
            variant["line_colors_bgr"],
            variant["line_thickness"],
            variant["seed"],
        )
        destination = OUTPUT_DIR / filename
        if not cv2.imwrite(str(destination), image):
            raise RuntimeError(f"No se pudo guardar {destination}")
        print(f"Generada: {destination}")


if __name__ == "__main__":
    main()
