from datetime import date, datetime, timezone
import unicodedata
import uuid

from sqlalchemy.orm import Session

from ..models.order import Order

MASTER_NUMBERS = {11, 22, 33}

LETTER_VALUES = {
    letter: (index % 9) + 1
    for index, letter in enumerate("ABCDEFGHIJKLMNOPQRSTUVWXYZ")
}

VOWELS = set("AEIOU")

NUMBER_MEANINGS = {
    1: "liderazgo, iniciativa y una voluntad que abre caminos propios",
    2: "sensibilidad, cooperación y la fuerza silenciosa de los vínculos",
    3: "creatividad, expresión y una alegría que contagia a quienes te rodean",
    4: "constancia, estructura y la capacidad de convertir ideas en cimientos",
    5: "libertad, cambio y una curiosidad que pide movimiento y experiencias",
    6: "amor, responsabilidad y el cuidado como eje de tus decisiones",
    7: "introspección, sabiduría y una búsqueda interior que no se conforma",
    8: "ambición, poder personal y la capacidad de materializar lo que deseas",
    9: "compasión, cierre de ciclos y una vocación de servicio amplia",
    11: "intuición intensa y una sensibilidad espiritual que inspira a otros",
    22: "visión amplia para construir algo duradero y trascendente",
    33: "amor incondicional y una enseñanza que se vuelve ejemplo",
}


def reduce_number(value: int) -> int:
    """Reduce un número a una cifra, conservando los números maestros 11, 22 y 33."""
    current = abs(value)
    while current > 9 and current not in MASTER_NUMBERS:
        current = sum(int(digit) for digit in str(current))
    return current


def normalize_name(full_name: str) -> str:
    decomposed = unicodedata.normalize("NFKD", full_name)
    without_accents = "".join(char for char in decomposed if not unicodedata.combining(char))
    return "".join(char for char in without_accents.upper() if char in LETTER_VALUES)


def _letter_sum(letters: str) -> int:
    return sum(LETTER_VALUES[letter] for letter in letters)


def life_path_number(birth_date: str) -> int:
    parsed = date.fromisoformat(birth_date)
    digits = f"{parsed.year:04d}{parsed.month:02d}{parsed.day:02d}"
    return reduce_number(sum(int(digit) for digit in digits))


def expression_number(full_name: str) -> int:
    return reduce_number(_letter_sum(normalize_name(full_name)))


def soul_urge_number(full_name: str) -> int:
    letters = normalize_name(full_name)
    return reduce_number(_letter_sum("".join(letter for letter in letters if letter in VOWELS)))


def personality_number(full_name: str) -> int:
    letters = normalize_name(full_name)
    return reduce_number(_letter_sum("".join(letter for letter in letters if letter not in VOWELS)))


def compute_numerology(full_name: str, birth_date: str) -> dict[str, int]:
    return {
        "life_path": life_path_number(birth_date),
        "expression": expression_number(full_name),
        "soul_urge": soul_urge_number(full_name),
        "personality": personality_number(full_name),
    }


def compute_and_persist(
    order_id: uuid.UUID | str,
    full_name: str,
    birth_date: str,
    db: Session,
) -> dict:
    """Calcula los números, los persiste en la orden y devuelve el payload estructurado."""
    numbers = compute_numerology(full_name, birth_date)
    master_numbers = sorted({value for value in numbers.values() if value in MASTER_NUMBERS})
    payload = {
        **numbers,
        "master_numbers": master_numbers,
        "computed_at": datetime.now(timezone.utc).isoformat(),
    }

    parsed_id = order_id if isinstance(order_id, uuid.UUID) else uuid.UUID(str(order_id))
    order = db.get(Order, parsed_id)
    if order is not None:
        order.numerology_results = payload
        db.commit()
        db.refresh(order)

    return payload


def numbers_from_results(results: dict) -> dict[str, int]:
    """Extrae solo los cuatro números desde un payload persistido."""
    return {
        key: int(results[key])
        for key in ("life_path", "expression", "soul_urge", "personality")
        if key in results
    }


def describe_numbers(numbers: dict[str, int]) -> str:
    labels = {
        "life_path": "Camino de vida",
        "expression": "Número de expresión",
        "soul_urge": "Impulso del alma",
        "personality": "Número de personalidad",
    }
    lines = []
    for key, label in labels.items():
        value = numbers[key]
        meaning = NUMBER_MEANINGS.get(value, "una vibración singular que matiza tu camino")
        lines.append(f"{label} {value}: {meaning}.")
    return "\n".join(lines)


def build_numerology_prompt(
    *,
    full_name: str,
    birth_date: str,
    experience_name: str,
    teaser: bool = False,
    numbers: dict[str, int] | None = None,
) -> str:
    numbers = numbers or compute_numerology(full_name, birth_date)
    numbers_block = describe_numbers(numbers)

    if teaser:
        return (
            "Eres un numerólogo simbólico experto. No menciones manos, palmas ni líneas de la mano.\n"
            f"Experiencia: '{experience_name}'.\n"
            f"Nombre completo: {full_name}.\n"
            f"Fecha de nacimiento: {birth_date}.\n"
            f"Números calculados:\n{numbers_block}\n\n"
            "Genera UNA SOLA FRASE de impacto (máximo 20 palabras) que despierte curiosidad sin revelar el "
            "mensaje completo, que aluda de forma misteriosa a sus números y que no use la palabra 'manos'.\n"
            "Responde SOLO en formato JSON con las claves: 'frase_impacto', 'desarrollo_breve', 'consejo_simbolico'. "
            "En 'frase_impacto' va la frase; las otras claves pueden ir breves."
        )

    return (
        "Eres un numerólogo simbólico experto. No menciones manos, palmas ni líneas de la mano.\n"
        f"Realiza la interpretación simbólica para la experiencia '{experience_name}'.\n"
        f"Nombre completo: {full_name}.\n"
        f"Fecha de nacimiento: {birth_date}.\n"
        f"Números calculados:\n{numbers_block}\n\n"
        "Redacta en español, con tono místico, empático y cinematográfico, una lectura coherente basada en estos "
        "números. Menciona explícitamente en cifras los cuatro números calculados, cada uno junto a su concepto: "
        "Camino de Vida, Número de Expresión, Impulso del Alma y Número de Personalidad. "
        "No inventes ni cambies cifras. No hagas diagnósticos médicos. No hables de manos ni de líneas de la mano.\n"
        "Responde SOLO en formato JSON con las claves: 'frase_impacto' (máximo 20 palabras), "
        "'desarrollo_breve' (2 o 3 párrafos separados por doble salto de línea) y 'consejo_simbolico' "
        "(una recomendación breve y cálida)."
    )
