import re
import unicodedata

from .ai_engine import build_ai_service
from .numerology_service import build_numerology_prompt, numbers_from_results
from .user_context_service import append_user_context

DEFAULT_TEASER = "Tu lectura está lista para ser revelada..."

SPANISH_NUMBER_WORDS = {
    "cero": 0,
    "uno": 1,
    "dos": 2,
    "tres": 3,
    "cuatro": 4,
    "cinco": 5,
    "seis": 6,
    "siete": 7,
    "ocho": 8,
    "nueve": 9,
    "diez": 10,
    "once": 11,
    "doce": 12,
    "trece": 13,
    "catorce": 14,
    "quince": 15,
    "dieciseis": 16,
    "diecisiete": 17,
    "dieciocho": 18,
    "diecinueve": 19,
    "veinte": 20,
    "veintiuno": 21,
    "veintiun": 21,
    "veintidos": 22,
    "veintitres": 23,
    "veinticuatro": 24,
    "veinticinco": 25,
    "veintiseis": 26,
    "veintisiete": 27,
    "veintiocho": 28,
    "veintinueve": 29,
    "treinta": 30,
    "treinta y uno": 31,
    "treinta y dos": 32,
    "treinta y tres": 33,
}

_WORD_PATTERN = "|".join(
    re.escape(word) for word in sorted(SPANISH_NUMBER_WORDS, key=len, reverse=True)
)
_NUMBER_RE = re.compile(rf"(?<![\w])(?:{_WORD_PATTERN}|\d+)(?![\w])")

CONCEPT_PATTERNS = {
    "life_path": re.compile(r"camino de vida|life\s*path|numero de vida"),
    "expression": re.compile(r"expresion|\bexpression\b|\bdestino\b"),
    "soul_urge": re.compile(r"\balmas?\b|soul\s*urge|deseo del alma"),
    "personality": re.compile(r"personalidad|\bpersonality\b"),
}

MAX_CONTEXT_DISTANCE = 80
_SENTENCE_SPLIT_RE = re.compile(r"[.!?\n;]+")


def _normalize_text(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text or "")
    without_accents = "".join(char for char in decomposed if not unicodedata.combining(char))
    return without_accents.lower()


def _extract_number(token: str) -> int | None:
    if token.isdigit():
        return int(token)
    return SPANISH_NUMBER_WORDS.get(token)


def validate_numerology_ai_response(ai_text: str, numerology_results: dict) -> dict:
    """Valida que cada concepto numerológico aparezca con el número correcto."""
    normalized = _normalize_text(ai_text)
    assigned: dict[str, list[int]] = {concept: [] for concept in CONCEPT_PATTERNS}

    for sentence in _SENTENCE_SPLIT_RE.split(normalized):
        if not sentence.strip():
            continue

        number_matches = [
            (match, _extract_number(match.group(0)))
            for match in _NUMBER_RE.finditer(sentence)
        ]
        number_matches = [(match, value) for match, value in number_matches if value is not None]
        if not number_matches:
            continue

        concept_matches: list[tuple[str, re.Match[str]]] = []
        for concept, pattern in CONCEPT_PATTERNS.items():
            for match in pattern.finditer(sentence):
                concept_matches.append((concept, match))
        if not concept_matches:
            continue

        for number_match, value in number_matches:
            preceding: tuple[int, str] | None = None
            following: tuple[int, str] | None = None
            for concept, concept_match in concept_matches:
                if concept_match.end() <= number_match.start():
                    distance = number_match.start() - concept_match.end()
                    if distance <= MAX_CONTEXT_DISTANCE and (
                        preceding is None or distance < preceding[0]
                    ):
                        preceding = (distance, concept)
                elif concept_match.start() >= number_match.end():
                    distance = concept_match.start() - number_match.end()
                    if distance <= MAX_CONTEXT_DISTANCE and (
                        following is None or distance < following[0]
                    ):
                        following = (distance, concept)
            chosen = preceding or following
            if chosen is None:
                continue
            concept = chosen[1]
            if value not in assigned[concept]:
                assigned[concept].append(value)

    matches: dict[str, int] = {}
    mismatches: list[dict] = []
    missing: list[str] = []

    for concept in CONCEPT_PATTERNS:
        expected = numerology_results.get(concept)
        if expected is None:
            continue
        expected = int(expected)
        values = assigned.get(concept, [])
        if not values:
            missing.append(concept)
        elif set(values) == {expected}:
            matches[concept] = expected
        else:
            mismatches.append({"concept": concept, "expected": expected, "found": values})

    return {
        "valid": not mismatches and not missing,
        "matches": matches,
        "mismatches": mismatches,
        "missing": missing,
    }

TEASER_PROMPT = """Eres un intérprete simbólico experto. Analiza esta imagen brevemente.
Genera UNA SOLA FRASE de impacto (máximo 20 palabras) que despierte curiosidad sin revelar el mensaje completo.
Tono: misterioso, intrigante, cinematográfico.
Ejemplo: "Las líneas de tu mano revelan un camino inesperado que está por comenzar..."

Responde SOLO con la frase, sin formato JSON, sin explicaciones adicionales."""


async def generate_teaser(
    image_path: str | None,
    experience_slug: str,
    *,
    input_data: dict | None = None,
    experience_name: str | None = None,
    user_context: str | None = None,
    numerology_results: dict | None = None,
) -> dict:
    """Genera un teaser breve y gratuito usando IA (imagen o datos de texto)."""
    ai_service = build_ai_service()

    if input_data is not None:
        numbers = numbers_from_results(numerology_results) if numerology_results else None
        prompt = build_numerology_prompt(
            full_name=str(input_data.get("full_name", "")),
            birth_date=str(input_data.get("birth_date", "")),
            experience_name=experience_name or "Numerología",
            teaser=True,
            numbers=numbers,
        )
        prompt = append_user_context(prompt, user_context)
        result = await ai_service.interpret_text(prompt, experience_slug)
    else:
        prompt = append_user_context(TEASER_PROMPT, user_context)
        result = await ai_service.interpret_image(image_path, prompt, experience_slug)

    teaser = DEFAULT_TEASER
    content = result.get("content")
    if isinstance(content, dict):
        phrase = str(content.get("frase_impacto", "")).strip()
        if phrase:
            teaser = phrase

    return {
        "teaser": teaser,
        "ai_provider": result.get("provider"),
        "ai_attempts": result.get("ai_attempts", []),
        "ai_cost": result.get("ai_cost"),
    }
