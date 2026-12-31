import asyncio
from pathlib import Path

from app.services.palm_vision_service import detect_palm_lines


async def main():
    image_path = Path("uploads/87ca1b4a-3c40-44e4-b850-ccb6a14c3613/20261228_214859_921150_hand_palm.jpg")
    if not image_path.exists():
        print("Imagen no encontrada")
        return

    image_bytes = image_path.read_bytes()
    mime = "image/jpeg"

    print("=== Probando detección con validación de trazos ===")
    result = await detect_palm_lines(image_bytes, mime)

    if "error" in result:
        print(f"ERROR: {result['error']}")
        if "reason" in result:
            print(f"  Razón: {result['reason']}")
        if "attempts" in result:
            for attempt in result["attempts"]:
                print(f"  - {attempt}")
        return

    print(f"Modelo usado: {result.get('model_used', 'gemini-3.5-flash')}")
    for key in ["heart", "head", "life"]:
        line = result["lines"][key]
        points = line.get("points", [])
        if line["detected"]:
            total_length = sum(
                ((points[i]["x"] - points[i - 1]["x"]) ** 2 + (points[i]["y"] - points[i - 1]["y"]) ** 2) ** 0.5
                for i in range(1, len(points))
            ) if len(points) >= 2 else 0
            print(
                f"{key}: detected={line['detected']}, confidence={line['confidence']}, "
                f"points={len(points)}, length={total_length:.3f}"
            )
            if len(points) >= 2:
                print(f"  Primer punto: {points[0]}, Último punto: {points[-1]}")
        else:
            print(f"{key}: detected=false")


if __name__ == "__main__":
    asyncio.run(main())
