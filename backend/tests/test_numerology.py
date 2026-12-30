from app.services.numerology_fallback import generate_deterministic_reading
from app.services.numerology_service import compute_numerology
from app.services.teaser_service import validate_numerology_ai_response

REAL_CASES = [
    (
        "Walter Daniel Camino",
        "1969-01-30",
        {"life_path": 11, "expression": 8, "soul_urge": 1, "personality": 7},
    ),
    (
        "Failover Test",
        "1992-03-14",
        {"life_path": 11, "expression": 8, "soul_urge": 8, "personality": 9},
    ),
    (
        "Ana María López",
        "1985-07-22",
        {"life_path": 7, "expression": 6, "soul_urge": 6, "personality": 9},
    ),
]


def test_compute_numerology_real_cases():
    for name, birth_date, expected in REAL_CASES:
        assert compute_numerology(name, birth_date) == expected


def test_validation_accepts_digits_per_concept():
    numbers = REAL_CASES[0][2]
    text = (
        "Tu Camino de Vida 11 y tu Número de Expresión 8. "
        "Tu alma vibra en el 1 y tu Personalidad se expresa en el 7."
    )
    result = validate_numerology_ai_response(text, numbers)

    assert result["valid"] is True
    assert result["matches"] == {
        "life_path": 11,
        "expression": 8,
        "soul_urge": 1,
        "personality": 7,
    }
    assert result["mismatches"] == []
    assert result["missing"] == []


def test_validation_accepts_spanish_number_words():
    numbers = REAL_CASES[1][2]
    text = (
        "Tu camino de vida es ONCE. Tu expresión es ocho; "
        "tu alma vibra en OCHO y tu personalidad es nueve."
    )
    result = validate_numerology_ai_response(text, numbers)

    assert result["valid"] is True
    assert result["matches"] == {
        "life_path": 11,
        "expression": 8,
        "soul_urge": 8,
        "personality": 9,
    }


def test_validation_detects_wrong_numbers():
    numbers = REAL_CASES[1][2]
    text = (
        "Tu Camino de Vida 7 y tu Número de Expresión 5. "
        "Tu alma es 8 y tu personalidad es 9."
    )
    result = validate_numerology_ai_response(text, numbers)

    assert result["valid"] is False
    mismatch_concepts = {item["concept"] for item in result["mismatches"]}
    assert "life_path" in mismatch_concepts
    assert "expression" in mismatch_concepts
    assert "life_path" not in result["matches"]


def test_validation_reports_missing_concepts():
    numbers = REAL_CASES[0][2]
    result = validate_numerology_ai_response("Tu Camino de Vida es 11.", numbers)

    assert result["valid"] is False
    assert set(result["missing"]) == {"expression", "soul_urge", "personality"}


def test_numbers_without_context_are_not_assigned():
    numbers = REAL_CASES[2][2]
    text = (
        "Hoy caminé 5 kilómetros y vi 3 estrellas. "
        "Tu Camino de Vida es 7, tu Expresión es 6, tu Alma es 6 y tu Personalidad es 9."
    )
    result = validate_numerology_ai_response(text, numbers)

    assert result["valid"] is True
    assert result["matches"] == {
        "life_path": 7,
        "expression": 6,
        "soul_urge": 6,
        "personality": 9,
    }


def test_fallback_reading_is_valid_and_personalized():
    numbers = REAL_CASES[0][2]
    reading = generate_deterministic_reading(numbers, "Walter Daniel Camino")

    assert "Walter" in reading["frase_impacto"]
    combined = "\n".join(reading.values())
    result = validate_numerology_ai_response(combined, numbers)
    assert result["valid"] is True
