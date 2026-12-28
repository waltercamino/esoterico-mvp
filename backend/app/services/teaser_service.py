from .ai_engine import build_ai_service
from .numerology_service import build_numerology_prompt
from .user_context_service import append_user_context

DEFAULT_TEASER = "Tu lectura está lista para ser revelada..."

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
) -> dict:
    """Genera un teaser breve y gratuito usando IA (imagen o datos de texto)."""
    ai_service = build_ai_service()

    if input_data is not None:
        prompt = build_numerology_prompt(
            full_name=str(input_data.get("full_name", "")),
            birth_date=str(input_data.get("birth_date", "")),
            experience_name=experience_name or "Numerología",
            teaser=True,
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
