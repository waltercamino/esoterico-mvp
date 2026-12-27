from .ai_engine import build_ai_service

DEFAULT_TEASER = "Tu lectura está lista para ser revelada..."

TEASER_PROMPT = """Eres un intérprete simbólico experto. Analiza esta imagen brevemente.
Genera UNA SOLA FRASE de impacto (máximo 20 palabras) que despierte curiosidad sin revelar el mensaje completo.
Tono: misterioso, intrigante, cinematográfico.
Ejemplo: "Las líneas de tu mano revelan un camino inesperado que está por comenzar..."

Responde SOLO con la frase, sin formato JSON, sin explicaciones adicionales."""


async def generate_teaser(image_path: str, experience_slug: str) -> str:
    """Genera un teaser breve y gratuito usando IA."""
    ai_service = build_ai_service()
    result = await ai_service.interpret_image(image_path, TEASER_PROMPT, experience_slug)

    content = result.get("content")
    if isinstance(content, dict):
        phrase = str(content.get("frase_impacto", "")).strip()
        if phrase:
            return phrase

    return DEFAULT_TEASER
