import json
import math
import re
import unicodedata

from ..core.config import settings
from . import ai_engine

LINE_KEYS = ("heart", "head", "life")
LINE_LABELS = {
    "heart": "Línea del corazón",
    "head": "Línea de la cabeza",
    "life": "Línea de la vida",
}
ALLOWED_HAND_SHAPES = {"tierra", "aire", "fuego", "agua", "indeterminada"}
MIN_LINE_CONFIDENCE = 0.4
MAX_POINTS = 80

FALLBACK_FIELDS = {
    "frase_impacto": "Tu mano revela una historia que merece ser leída con calma.",
    "desarrollo_breve": (
        "La lectura se apoya en las señales visibles de tu mano y en lo que este momento "
        "te invita a mirar."
    ),
    "consejo_simbolico": (
        "Confía en tu propio ritmo y observa con calma lo que va creciendo en tu interior."
    ),
}

DETECTION_PROMPT = """Eres un analizador visual de palmas. Observa la fotografía completa y detecta
las tres líneas principales de la palma: corazón, cabeza y vida.
Devuelve SOLO un objeto JSON, sin markdown ni texto adicional, con esta forma exacta:
{
  "lines": {
    "heart": {"detected": true|false, "confidence": 0.0-1.0, "points": [{"x": 0.0-1.0, "y": 0.0-1.0}], "note": "nota breve"},
    "head": {"detected": true|false, "confidence": 0.0-1.0, "points": [{"x": 0.0-1.0, "y": 0.0-1.0}], "note": "nota breve"},
    "life": {"detected": true|false, "confidence": 0.0-1.0, "points": [{"x": 0.0-1.0, "y": 0.0-1.0}], "note": "nota breve"}
  },
  "quality": {"sharpness": 0.0-1.0, "lighting": 0.0-1.0, "palm_visible": true|false},
  "hand_shape": "tierra|aire|fuego|agua|indeterminada"
}
Reglas:
- Las coordenadas son relativas a la imagen completa: x=0 es el borde izquierdo, x=1 el derecho; y=0 el borde superior, y=1 el inferior.
- Ordena los puntos a lo largo de cada pliegue, de un extremo al otro, con al menos 3 puntos si la línea es visible.
- La línea del corazón es el pliegue superior transversal bajo los dedos; la de la cabeza es el pliegue medio; la de la vida rodea la base del pulgar y desciende hacia la muñeca.
- Las líneas de la palma son pliegues tenues de piel, NO trazos oscuros. Estima siempre su recorrido con 4-6 puntos aproximados aunque sean tenues.
- Usa detected:false SOLO si la palma no aparece en la foto o está completamente tapada. Si el pliegue es apenas visible, marca detected:true con la confianza que corresponda.
- No inventes trazos en zonas donde no hay piel visible. No describas personalidad, destino ni salud.
- Responde en español y usa exactamente las claves indicadas.
- IMPORTANTE: Los puntos deben formar un trazo real a lo largo del pliegue. No uses puntos todos en la misma posición (ej: todos en y=1.0). Distribuye 4-6 puntos a lo largo del recorrido estimado del pliegue.
- Si no puedes estimar el recorrido, marca detected:false en lugar de dar puntos degenerados."""

_NEGATION_PATTERN = re.compile(
    r"\b(?:no\s+(?:se\s+)?(?:distingue|aprecia|observa|ve|visualiza|aparece|esta|es\s+visible)"
    r"|no\s+hay|sin\s+(?:una\s+)?linea|ausencia\s+de|no\s+se\s+puede\s+ver)\b"
)

_LINE_MENTION_PATTERNS = {
    "heart": re.compile(
        r"\b(?:linea|surco|pliegue|trazo)\s+(?:(?:del|de\s+la|de)\s+)?(?:corazon|cardiaca|cardiaco)\b"
    ),
    "head": re.compile(
        r"\b(?:linea|surco|pliegue|trazo)\s+(?:(?:del|de\s+la|de)\s+)?(?:cabeza|craneal|mental)\b"
    ),
    "life": re.compile(
        r"\b(?:linea|surco|pliegue|trazo)\s+(?:(?:del|de\s+la|de)\s+)?(?:vida|vital)\b"
    ),
}


def _fold_text(text: str) -> str:
    normalized = unicodedata.normalize("NFKD", text or "")
    without_marks = "".join(ch for ch in normalized if not unicodedata.combining(ch))
    return without_marks.lower()


def _parse_json_object(raw_text: str) -> dict:
    text = (raw_text or "").strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.IGNORECASE)
        text = re.sub(r"\s*```$", "", text)

    start = text.find("{")
    if start == -1:
        raise ValueError("La respuesta no contiene un objeto JSON")

    try:
        parsed, _ = json.JSONDecoder().raw_decode(text[start:])
    except json.JSONDecodeError as exc:
        end = text.rfind("}")
        if end <= start:
            raise ValueError("La respuesta no contiene un JSON válido") from exc
        try:
            parsed = json.loads(text[start:end + 1])
        except json.JSONDecodeError as inner_exc:
            raise ValueError("La respuesta no es un JSON válido") from inner_exc

    if not isinstance(parsed, dict):
        raise ValueError("La respuesta JSON debe ser un objeto")
    return parsed


def _to_bool(value, field: str) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        normalized = _fold_text(value.strip())
        if normalized in {"true", "1", "si", "yes"}:
            return True
        if normalized in {"false", "0", "no"}:
            return False
    raise ValueError(f"Valor booleano inválido en {field}")


def _to_unit_number(value, field: str) -> float:
    if isinstance(value, bool):
        raise ValueError(f"Número inválido en {field}")
    if isinstance(value, (int, float)):
        number = float(value)
    elif isinstance(value, str):
        try:
            number = float(value.strip().replace(",", "."))
        except ValueError as exc:
            raise ValueError(f"Número inválido en {field}") from exc
    else:
        raise ValueError(f"Número inválido en {field}")
    if not math.isfinite(number):
        raise ValueError(f"Número inválido en {field}")
    return round(max(0.0, min(1.0, number)), 4)


def _normalize_points(raw_points, field: str) -> list[dict]:
    if raw_points is None:
        return []
    if not isinstance(raw_points, list):
        raise ValueError(f"points inválido en {field}")

    points: list[dict] = []
    for item in raw_points[:MAX_POINTS]:
        if isinstance(item, dict):
            raw_x = item.get("x")
            raw_y = item.get("y")
        elif isinstance(item, (list, tuple)) and len(item) >= 2:
            raw_x, raw_y = item[0], item[1]
        else:
            continue
        try:
            x = _to_unit_number(raw_x, f"{field}.x")
            y = _to_unit_number(raw_y, f"{field}.y")
        except ValueError:
            continue
        if points and points[-1] == {"x": x, "y": y}:
            continue
        points.append({"x": x, "y": y})
    return points


def _normalize_visual_analysis(parsed: dict) -> dict:
    lines_raw = parsed.get("lines")
    if not isinstance(lines_raw, dict):
        raise ValueError("Falta el objeto lines")

    lines: dict[str, dict] = {}
    for key in LINE_KEYS:
        line_raw = lines_raw.get(key)
        if not isinstance(line_raw, dict):
            raise ValueError(f"Falta la línea {key}")
        detected = _to_bool(line_raw.get("detected"), f"{key}.detected")
        confidence = _to_unit_number(line_raw.get("confidence"), f"{key}.confidence")
        points = _normalize_points(line_raw.get("points"), key)
        note_raw = line_raw.get("note", "")
        note = note_raw.strip()[:200] if isinstance(note_raw, str) else ""

        # Permitimos dibujar con confianza >= 0.4 si hay puntos
        if not detected or len(points) < 2:
            detected = False
            points = []

        lines[key] = {
            "detected": detected,
            "confidence": confidence,
            "points": points,
            "note": note,
        }

    quality_raw = parsed.get("quality")
    if not isinstance(quality_raw, dict):
        raise ValueError("Falta el objeto quality")
    if "sharpness" not in quality_raw or "lighting" not in quality_raw or "palm_visible" not in quality_raw:
        raise ValueError("El objeto quality está incompleto")
    quality = {
        "sharpness": _to_unit_number(quality_raw.get("sharpness"), "quality.sharpness"),
        "lighting": _to_unit_number(quality_raw.get("lighting"), "quality.lighting"),
        "palm_visible": _to_bool(quality_raw.get("palm_visible"), "quality.palm_visible"),
    }

    shape_raw = parsed.get("hand_shape")
    shape = _fold_text(shape_raw.strip()) if isinstance(shape_raw, str) else "indeterminada"
    hand_shape = shape if shape in ALLOWED_HAND_SHAPES else "indeterminada"

    return {
        "lines": lines,
        "quality": quality,
        "hand_shape": hand_shape,
    }


def _has_valid_traces(analysis: dict) -> bool:
    """Verifica que al menos una línea tenga puntos que formen un trazo real."""
    if not isinstance(analysis, dict):
        return False
    lines = analysis.get("lines", {})
    if not isinstance(lines, dict):
        return False
    for key in LINE_KEYS:
        line = lines.get(key, {})
        if not isinstance(line, dict) or not line.get("detected"):
            continue
        points = line.get("points", [])
        if not isinstance(points, list) or len(points) < 3:
            continue
        try:
            total_length = sum(
                math.hypot(points[i]["x"] - points[i - 1]["x"], points[i]["y"] - points[i - 1]["y"])
                for i in range(1, len(points))
            )
        except (KeyError, TypeError):
            continue
        if total_length < 0.05:  # al menos 5% de la imagen
            continue
        xs = [point["x"] for point in points]
        ys = [point["y"] for point in points]
        if min(ys) >= 0.98 or max(ys) <= 0.02 or min(xs) >= 0.98 or max(xs) <= 0.02:
            continue
        return True
    return False


def _analysis_lines(visual_analysis) -> dict | None:
    if not isinstance(visual_analysis, dict) or "error" in visual_analysis:
        return None
    lines = visual_analysis.get("lines")
    if not isinstance(lines, dict):
        return None
    return lines


def is_line_visible(line) -> bool:
    if not isinstance(line, dict) or line.get("detected") is not True:
        return False
    confidence = line.get("confidence")
    if isinstance(confidence, bool) or not isinstance(confidence, (int, float)):
        return False
    return float(confidence) >= MIN_LINE_CONFIDENCE


def build_visual_evidence(visual_analysis) -> str:
    lines = _analysis_lines(visual_analysis)
    if lines is None:
        return ""

    visible_parts: list[str] = []
    unclear_labels: list[str] = []
    for key in LINE_KEYS:
        line = lines.get(key) if isinstance(lines.get(key), dict) else {}
        label = LINE_LABELS[key]
        if is_line_visible(line):
            confidence = round(float(line.get("confidence", 0)) * 100)
            note = line.get("note")
            note_text = f" — {note}" if isinstance(note, str) and note.strip() else ""
            visible_parts.append(f"{label}: visible (confianza {confidence}%){note_text}")
        else:
            unclear_labels.append(label)

    blocks = [
        "Evidencia del análisis visual de la fotografía (usala como apoyo; no menciones coordenadas ni datos técnicos):"
    ]
    if visible_parts:
        blocks.append("Líneas identificadas con seguridad:\n- " + "\n- ".join(visible_parts))
    else:
        blocks.append("No se identificaron líneas con seguridad.")

    if unclear_labels:
        blocks.append(
            "Líneas NO identificadas con seguridad (no las describas como presentes ni las atribuyas a la persona): "
            + ", ".join(unclear_labels)
            + "."
        )

    quality = visual_analysis.get("quality") if isinstance(visual_analysis.get("quality"), dict) else {}
    sharpness = round(float(quality.get("sharpness", 0) or 0) * 100)
    lighting = round(float(quality.get("lighting", 0) or 0) * 100)
    palm_visible = "sí" if quality.get("palm_visible") else "no"
    shape = visual_analysis.get("hand_shape") or "indeterminada"
    blocks.append(
        f"Calidad de la fotografía: nitidez {sharpness}%, iluminación {lighting}%, palma visible: {palm_visible}. "
        f"Forma de mano estimada: {shape}."
    )
    return "\n\n".join(blocks)


def _split_sentences(text: str) -> list[str]:
    return [part for part in re.split(r"(?<=[.!?…])\s+|\n+", text or "") if part.strip()]


def _pattern_mentions(text: str, key: str, *, ignore_negation: bool = False) -> bool:
    pattern = _LINE_MENTION_PATTERNS[key]
    folded = _fold_text(text)
    for sentence in _split_sentences(folded):
        for match in pattern.finditer(sentence):
            if ignore_negation:
                return True
            prefix = sentence[max(0, match.start() - 55):match.start()]
            suffix = sentence[match.end():match.end() + 40]
            if _NEGATION_PATTERN.search(prefix) or _NEGATION_PATTERN.search(suffix):
                continue
            return True
    return False


def validate_reading_line_evidence(reading_content, visual_analysis) -> dict:
    lines = _analysis_lines(visual_analysis)
    if lines is None:
        return {"valid": True, "mismatches": []}

    if isinstance(reading_content, dict):
        text = "\n".join(str(value) for value in reading_content.values())
    else:
        text = str(reading_content or "")

    mismatches = [
        key
        for key in LINE_KEYS
        if not is_line_visible(lines.get(key)) and _pattern_mentions(text, key)
    ]
    return {"valid": not mismatches, "mismatches": mismatches}


def _strip_sentences_mentioning(text: str, keys: list[str]) -> str:
    kept = [
        sentence.strip()
        for sentence in _split_sentences(text)
        if sentence.strip()
        and not any(_pattern_mentions(sentence, key, ignore_negation=True) for key in keys)
    ]
    return " ".join(kept).strip()


def remove_unverified_line_mentions(reading_content: dict, visual_analysis) -> dict:
    if not isinstance(reading_content, dict):
        return reading_content
    lines = _analysis_lines(visual_analysis)
    if lines is None:
        return reading_content

    unavailable = [key for key in LINE_KEYS if not is_line_visible(lines.get(key))]
    if not unavailable:
        return reading_content

    cleaned: dict = {}
    for field, value in reading_content.items():
        if not isinstance(value, str):
            cleaned[field] = value
            continue
        stripped = _strip_sentences_mentioning(value, unavailable)
        if not stripped and value.strip():
            stripped = FALLBACK_FIELDS.get(field, FALLBACK_FIELDS["desarrollo_breve"])
        cleaned[field] = stripped
    return cleaned


def compute_quality_score(visual_analysis) -> dict:
    """Calcula un score 0-100 y un nivel (ok|warn|reject) para la foto de palma."""
    if not isinstance(visual_analysis, dict) or "error" in visual_analysis:
        return {"score": 0, "level": "reject", "reasons": ["analisis_no_disponible"]}

    quality = visual_analysis.get("quality")
    if not isinstance(quality, dict):
        return {"score": 0, "level": "reject", "reasons": ["analisis_no_disponible"]}

    def _unit(value) -> float | None:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return None
        number = float(value)
        if not math.isfinite(number):
            return None
        return max(0.0, min(1.0, number))

    sharpness = _unit(quality.get("sharpness"))
    lighting = _unit(quality.get("lighting"))
    if sharpness is None or lighting is None:
        return {"score": 0, "level": "reject", "reasons": ["analisis_no_disponible"]}

    reasons: list[str] = []
    score = 0

    # 1) Mano visible (15 pts)
    if quality.get("palm_visible") is True:
        score += 15
    else:
        reasons.append("mano_no_detectada")

    # 2) Nitidez (10 pts, umbral bajo para fotos de celular)
    sharpness_points = round(10 * min(sharpness / 0.05, 1))
    score += sharpness_points
    if sharpness_points < 5:
        reasons.append("foto_borrosa_o_lejana")

    # 3) Iluminación (10 pts, rango amplio)
    lighting_points = round(10 * max(0.0, 1 - abs(lighting - 0.5) / 0.6))
    score += lighting_points
    if lighting_points < 4:
        reasons.append("iluminacion_extrema")

    # 4) Líneas detectadas (65 pts, factor dominante)
    lines = visual_analysis.get("lines")
    lines = lines if isinstance(lines, dict) else {}
    confidences: list[float] = []
    for key in LINE_KEYS:
        line = lines.get(key)
        if not isinstance(line, dict) or line.get("detected") is not True:
            continue
        confidence = line.get("confidence")
        if isinstance(confidence, bool) or not isinstance(confidence, (int, float)):
            confidence = 0.0
        confidences.append(max(0.0, min(1.0, float(confidence))))

    line_count = len(confidences)
    mean_confidence = sum(confidences) / line_count if line_count else 0.0
    score += round(65 * mean_confidence * (line_count / len(LINE_KEYS)))
    if line_count < len(LINE_KEYS):
        reasons.append(f"lineas_incompletas_{line_count}de{len(LINE_KEYS)}")

    score = max(0, min(100, int(score)))
    if score >= settings.PALM_QUALITY_OK_THRESHOLD:
        level = "ok"
    elif score >= settings.PALM_QUALITY_WARN_THRESHOLD:
        level = "warn"
    else:
        level = "reject"

    return {"score": score, "level": level, "reasons": reasons}


async def _generate_gemini_json(
    image_bytes: bytes,
    mime: str,
    model_name: str | None = None,
) -> str:
    target_model = model_name or settings.GEMINI_VISION_MODEL
    gemini = ai_engine.GeminiService(model=target_model)
    image_part = ai_engine.genai.protos.Part(
        inline_data=ai_engine.genai.protos.Blob(
            mime_type=mime,
            data=image_bytes,
        )
    )
    model = ai_engine.genai.GenerativeModel(gemini.model_name)
    response = await model.generate_content_async(
        [DETECTION_PROMPT, image_part],
        generation_config={"response_mime_type": "application/json", "temperature": 0},
    )
    raw_text = getattr(response, "text", None)
    if not isinstance(raw_text, str) or not raw_text.strip():
        raise ValueError("Gemini no devolvió texto para la detección")
    return raw_text


async def detect_palm_lines(image_bytes: bytes, mime: str) -> dict:
    normalized_mime = (mime or "").strip().lower()
    if not image_bytes or not normalized_mime.startswith("image/"):
        return {"error": "detection_unavailable"}

    if settings.PALM_USE_LOCAL_SEGMENTATION:
        try:
            from .palm_segmentation import segment_palm_lines

            result = segment_palm_lines(image_bytes)
            if result.get("quality", {}).get("palm_visible"):
                return result
            lines = result.setdefault("lines", {})
            for key in LINE_KEYS:
                lines[key] = {
                    "detected": False,
                    "confidence": 0.0,
                    "points": [],
                    "note": "palma no visible",
                }
            result["quality"]["palm_visible"] = False
            return result
        except Exception:
            pass

    # fallback de emergencia: Gemini (codigo actual)
    models_to_try: list[str | None] = [None]
    for fallback in (settings.GEMINI_VISION_FALLBACK or "").split(","):
        name = fallback.strip()
        if name and name != settings.GEMINI_VISION_MODEL and name not in models_to_try:
            models_to_try.append(name)

    attempts: list[str] = []
    degenerate = False
    for model_name in models_to_try:
        try:
            if model_name is None:
                raw_text = await _generate_gemini_json(image_bytes, normalized_mime)
            else:
                raw_text = await _generate_gemini_json(image_bytes, normalized_mime, model_name)
            parsed = _parse_json_object(raw_text)
            result = _normalize_visual_analysis(parsed)
            if _has_valid_traces(result):
                result["model_used"] = model_name or settings.GEMINI_VISION_MODEL
                return result
            degenerate = True
            attempts.append(f"{model_name or settings.GEMINI_VISION_MODEL}: puntos degenerados")
        except Exception as exc:
            attempts.append(f"{model_name or settings.GEMINI_VISION_MODEL}: {type(exc).__name__}: {str(exc)[:200]}")
            continue

    if degenerate:
        return {"error": "detection_unavailable", "reason": "puntos degenerados", "attempts": attempts}
    return {"error": "detection_unavailable"}