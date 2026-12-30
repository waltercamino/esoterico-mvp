from .numerology_service import NUMBER_MEANINGS

FALLBACK_MEANING = "una vibración singular que matiza tu camino"

ADVICE_BY_LIFE_PATH = {
    1: "da el primer paso con confianza; tu liderazgo nace de la autenticidad.",
    2: "cuida los vínculos y deja que la cooperación te sostenga.",
    3: "expresa lo que sientes; tu creatividad abre puertas inesperadas.",
    4: "construye con paciencia; cada cimiento firme honra tu camino.",
    5: "abre espacio al cambio y confía en tu curiosidad.",
    6: "ama con responsabilidad y permite que el cuidado te equilibre.",
    7: "regálate silencio; en tu interior habita la respuesta.",
    8: "ordena tu voluntad y materializa lo que tu visión ya intuye.",
    9: "cierra ciclos con gratitud y sirve desde el corazón.",
    11: "escucha tu intuición; tu sensibilidad es una guía luminosa.",
    22: "confía en tu capacidad de construir algo duradero.",
    33: "enseña con el ejemplo y deja fluir tu amor incondicional.",
}


def _meaning(value: int) -> str:
    return NUMBER_MEANINGS.get(value, FALLBACK_MEANING)


def generate_deterministic_reading(numerology_results: dict, full_name: str) -> dict:
    """Genera una lectura base determinista que siempre respeta los números calculados."""
    cleaned_name = " ".join((full_name or "").split())
    first_name = cleaned_name.split(" ")[0] if cleaned_name else "Alma curiosa"

    life_path = int(numerology_results["life_path"])
    expression = int(numerology_results["expression"])
    soul_urge = int(numerology_results["soul_urge"])
    personality = int(numerology_results["personality"])

    advice = ADVICE_BY_LIFE_PATH.get(life_path, "avanza con calma y escucha la sabiduría de tus números.")

    return {
        "frase_impacto": (
            f"{first_name}, tu Camino de Vida {life_path} y tu Número de Expresión {expression} "
            f"trazan un sendero que ya reconoce tu nombre."
        ),
        "desarrollo_breve": (
            f"Tu Camino de Vida {life_path} habla de {_meaning(life_path)}. "
            f"Tu Número de Expresión {expression} revela {_meaning(expression)}.\n\n"
            f"Tu Impulso del Alma {soul_urge} muestra {_meaning(soul_urge)}, "
            f"mientras tu Número de Personalidad {personality} se expresa como {_meaning(personality)}."
        ),
        "consejo_simbolico": f"{first_name}, {advice}",
    }
