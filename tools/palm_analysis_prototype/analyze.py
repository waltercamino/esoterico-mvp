"""CLI de medición del prototipo OpenCV para quiromancia (aislado)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from overlay import render_overlay
from pipeline import analyze_palm
from report import write_metrics_csv, write_report_json

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}


def _default_paths() -> tuple[Path, Path]:
    base = Path(__file__).resolve().parent
    return base / "samples", base / "output"


def _collect_images(input_dir: Path) -> list[Path]:
    if not input_dir.is_dir():
        return []
    return sorted(
        path
        for path in input_dir.rglob("*")
        if path.is_file() and path.suffix.lower() in IMAGE_EXTENSIONS
    )


def run_analysis(input_dir: Path, output_dir: Path) -> int:
    images = _collect_images(input_dir)
    if not images:
        print(
            f"No se encontraron imagenes en {input_dir}. "
            "Coloca 10-15 fotos reales de palmas (jpg, png o webp) y vuelve a ejecutar."
        )
        return 0

    output_dir.mkdir(parents=True, exist_ok=True)
    results: list[dict[str, Any]] = []
    errors = 0

    for index, image_path in enumerate(images, start=1):
        print(f"[{index}/{len(images)}] {image_path.name} ...", flush=True)
        try:
            analysis = analyze_palm(image_path)
            overlay_path = render_overlay(
                image_path,
                analysis,
                output_dir / f"{image_path.stem}_overlay.png",
            )
        except Exception as exc:
            errors += 1
            print(f"  ERROR: {exc}", file=sys.stderr)
            continue

        results.append(
            {
                "filename": image_path.name,
                "analysis": analysis,
                "overlay": str(overlay_path),
            }
        )
        confidences = {
            key: analysis["lines"][key]["confidence"]
            for key in ("heart", "head", "life")
        }
        print(
            f"  {analysis['processing_time_ms']:.1f} ms | "
            f"heart={confidences['heart']:.2f} "
            f"head={confidences['head']:.2f} "
            f"life={confidences['life']:.2f}",
            flush=True,
        )

    csv_path = write_metrics_csv(results, output_dir / "metrics.csv")
    report_path = output_dir / "report.json"
    summary = write_report_json(results, report_path)

    print("\nResumen:")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    print(f"\nCSV: {csv_path}")
    print(f"Reporte JSON: {report_path}")
    print(f"Overlays: {output_dir}")
    if errors:
        print(f"Imagenes con error: {errors}", file=sys.stderr)
    return 0 if results else 1


def main() -> int:
    default_input, default_output = _default_paths()
    parser = argparse.ArgumentParser(
        description=(
            "Prototipo de medicion OpenCV para lineas de la palma. "
            "No forma parte de la aplicacion."
        )
    )
    parser.add_argument(
        "--input",
        type=Path,
        default=default_input,
        help="Directorio con fotos de palmas (jpg, jpeg, png, webp).",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=default_output,
        help="Directorio de salida para overlays, metrics.csv y report.json.",
    )
    args = parser.parse_args()
    return run_analysis(args.input, args.output)


if __name__ == "__main__":
    raise SystemExit(main())
