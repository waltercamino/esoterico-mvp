import asyncio
import json
import uuid

from app.models.experience import Experience
from app.models.order import Order, OrderStatus
from app.services import palm_vision_service as vision
from app.services import storage_service
from app.services.palm_vision_service import _has_valid_traces


def _line(detected: bool, confidence: float, points=None) -> dict:
    return {
        "detected": detected,
        "confidence": confidence,
        "points": points or [],
        "note": "",
    }


def _analysis(heart_detected: bool = True, head_detected: bool = False, life_detected: bool = True) -> dict:
    return {
        "lines": {
            "heart": _line(heart_detected, 0.9),
            "head": _line(head_detected, 0.2),
            "life": _line(life_detected, 0.8),
        },
        "quality": {"sharpness": 0.8, "lighting": 0.7, "palm_visible": True},
        "hand_shape": "agua",
    }


def _fake_detection_payload() -> dict:
    return {
        "lines": {
            "heart": {
                "detected": True,
                "confidence": 0.92,
                "points": [{"x": 0.1, "y": 0.2}, {"x": 0.5, "y": 0.3}, {"x": 0.9, "y": 0.25}],
                "note": "arco superior visible",
            },
            "head": {
                "detected": False,
                "confidence": 0.15,
                "points": [],
                "note": "tapada por sombra",
            },
            "life": {
                "detected": True,
                "confidence": 0.81,
                "points": [{"x": 0.4, "y": 0.5}, {"x": 1.3, "y": 0.9}],
                "note": "curva hacia la muñeca",
            },
        },
        "quality": {"sharpness": 0.8, "lighting": 0.7, "palm_visible": True},
        "hand_shape": "agua",
    }


def _create_experience(db) -> Experience:
    experience = Experience(
        slug="lectura-de-manos",
        name="Lectura de Manos",
        description="Lectura simbólica de la palma",
        price=1200,
        currency="ARS",
        input_type="image",
        active=True,
    )
    db.add(experience)
    db.commit()
    db.refresh(experience)
    return experience


def _create_order(db, experience, guest_id: str, status: OrderStatus = OrderStatus.DRAFT, image_path=None) -> Order:
    input_data = {"image_path": image_path} if image_path else {}
    order = Order(
        experience_id=experience.id,
        guest_id=guest_id,
        status=status,
        input_data=input_data,
    )
    db.add(order)
    db.commit()
    db.refresh(order)
    return order


class FakeAIService:
    def __init__(self, contents: list[dict]):
        self.contents = contents
        self.prompts: list[str] = []
        self.text_calls = 0
        self.image_calls = 0

    async def interpret_image(self, image_path: str, prompt: str, experience_slug: str) -> dict:
        self.image_calls += 1
        return self._reply(prompt)

    async def interpret_text(self, prompt: str, experience_slug: str, system_prompt: str = "") -> dict:
        self.text_calls += 1
        return self._reply(prompt)

    def _reply(self, prompt: str) -> dict:
        index = min(len(self.prompts), len(self.contents) - 1)
        self.prompts.append(prompt)
        return {
            "content": self.contents[index],
            "ai_cost": 0.001,
            "provider": "fake",
            "ai_attempts": [],
        }


def test_detect_palm_lines_parses_fenced_json(monkeypatch):
    payload = _fake_detection_payload()
    raw = f"```json\n{json.dumps(payload)}\n```"

    async def fake_generate(image_bytes: bytes, mime: str) -> str:
        assert image_bytes == b"fake-bytes"
        assert mime == "image/png"
        return raw

    monkeypatch.setattr(vision, "_generate_gemini_json", fake_generate)
    result = asyncio.run(vision.detect_palm_lines(b"fake-bytes", "image/png"))

    assert result["hand_shape"] == "agua"
    assert result["lines"]["heart"]["detected"] is True
    assert result["lines"]["heart"]["confidence"] == 0.92
    assert result["lines"]["head"]["detected"] is False
    assert result["lines"]["head"]["points"] == []
    assert result["lines"]["life"]["points"][-1] == {"x": 1.0, "y": 0.9}
    assert result["quality"] == {"sharpness": 0.8, "lighting": 0.7, "palm_visible": True}


def test_detect_palm_lines_returns_error_for_malformed_json(monkeypatch):
    async def fake_generate(image_bytes: bytes, mime: str) -> str:
        return '{"lines": {"heart": {"detected": true}}, "quality": {}}'

    monkeypatch.setattr(vision, "_generate_gemini_json", fake_generate)
    result = asyncio.run(vision.detect_palm_lines(b"fake-bytes", "image/jpeg"))

    assert result == {"error": "detection_unavailable"}


def test_low_confidence_line_is_not_visible():
    assert vision.is_line_visible(_line(True, 0.39)) is False
    assert vision.is_line_visible(_line(True, 0.4)) is True
    assert vision.is_line_visible(_line(False, 0.99)) is False


def test_has_valid_traces_rejects_degenerate_points():
    analysis = {
        "lines": {
            "heart": {"detected": True, "confidence": 0.7, "points": [{"x": 0.5, "y": 1.0}, {"x": 0.48, "y": 1.0}]},
            "head": {"detected": False, "confidence": 0.0, "points": []},
            "life": {"detected": False, "confidence": 0.0, "points": []},
        }
    }
    assert _has_valid_traces(analysis) is False


def test_has_valid_traces_accepts_real_traces():
    analysis = {
        "lines": {
            "heart": {"detected": True, "confidence": 0.7, "points": [{"x": 0.3, "y": 0.4}, {"x": 0.5, "y": 0.42}, {"x": 0.7, "y": 0.41}]},
            "head": {"detected": False, "confidence": 0.0, "points": []},
            "life": {"detected": False, "confidence": 0.0, "points": []},
        }
    }
    assert _has_valid_traces(analysis) is True


def test_validation_detects_undetected_line_and_fallback_strips_it():
    analysis = _analysis(heart_detected=True, head_detected=False, life_detected=True)
    content = {
        "frase_impacto": "Tu línea del corazón habla de un afecto profundo.",
        "desarrollo_breve": "La línea de la cabeza muestra un pensamiento firme. Tu línea del corazón se abre hacia el otro.",
        "consejo_simbolico": "Escucha tu corazón sin miedo.",
    }

    validation = vision.validate_reading_line_evidence(content, analysis)
    assert validation["valid"] is False
    assert validation["mismatches"] == ["head"]

    fallback = vision.remove_unverified_line_mentions(content, analysis)
    combined = "\n".join(fallback.values()).lower()
    assert "linea de la cabeza" not in combined
    assert "línea de la cabeza" not in combined
    assert "corazón" in combined
    assert vision.validate_reading_line_evidence(fallback, analysis)["valid"] is True


def test_visual_evidence_marks_lines_not_identified():
    analysis = _analysis(heart_detected=True, head_detected=False, life_detected=True)
    evidence = vision.build_visual_evidence(analysis)

    assert "Línea del corazón: visible" in evidence
    assert "Línea de la cabeza" in evidence
    assert "NO identificadas con seguridad" in evidence


def test_get_order_image_returns_file_and_404_for_other_guest(client, db_session, tmp_path, monkeypatch):
    monkeypatch.setattr(storage_service, "BASE_DIR", tmp_path)
    monkeypatch.setattr(storage_service, "UPLOAD_DIR", tmp_path / "uploads")
    guest = uuid.uuid4()
    other_guest = uuid.uuid4()
    relative_path = f"uploads/{guest}/mano.png"
    file_path = tmp_path / relative_path
    file_path.parent.mkdir(parents=True, exist_ok=True)
    file_path.write_bytes(b"\x89PNG\r\n\x1a\nfake-image")

    experience = _create_experience(db_session)
    order = _create_order(db_session, experience, str(guest), image_path=relative_path)

    response = client.get(f"/api/v1/orders/{order.id}/image", cookies={"guest_id": str(guest)})
    assert response.status_code == 200
    assert response.content == b"\x89PNG\r\n\x1a\nfake-image"
    assert response.headers["content-type"] == "image/png"
    assert response.headers["cache-control"] == "private, no-store"

    forbidden = client.get(f"/api/v1/orders/{order.id}/image", cookies={"guest_id": str(other_guest)})
    assert forbidden.status_code == 404


def test_process_image_persists_visual_analysis_and_passes_evidence(client, db_session, tmp_path, monkeypatch):
    from app.api import orders as orders_api
    from app.api.deps import get_ai_service
    from app.main import app

    monkeypatch.setattr(storage_service, "BASE_DIR", tmp_path)
    monkeypatch.setattr(storage_service, "UPLOAD_DIR", tmp_path / "uploads")
    guest = uuid.uuid4()
    relative_path = f"uploads/{guest}/mano.png"
    file_path = tmp_path / relative_path
    file_path.parent.mkdir(parents=True, exist_ok=True)
    file_path.write_bytes(b"\x89PNG\r\n\x1a\nfake-image")

    experience = _create_experience(db_session)
    order = _create_order(
        db_session,
        experience,
        str(guest),
        status=OrderStatus.PAID,
        image_path=relative_path,
    )
    analysis = _analysis(heart_detected=True, head_detected=False, life_detected=True)
    fake_ai = FakeAIService(
        [
            {
                "frase_impacto": "Tu palma guarda un pulso sereno.",
                "desarrollo_breve": "La línea del corazón y la línea de la vida se encuentran en tu palma.",
                "consejo_simbolico": "Respirá hondo antes de decidir.",
            }
        ]
    )

    async def fake_detect(image_bytes: bytes, mime: str) -> dict:
        assert mime == "image/png"
        assert image_bytes.startswith(b"\x89PNG")
        return analysis

    monkeypatch.setattr(orders_api, "detect_palm_lines", fake_detect)
    app.dependency_overrides[get_ai_service] = lambda: fake_ai
    try:
        response = client.post(
            f"/api/v1/orders/{order.id}/process",
            cookies={"guest_id": str(guest)},
        )
    finally:
        app.dependency_overrides.pop(get_ai_service, None)

    assert response.status_code == 200
    body = response.json()
    assert body["visual_analysis"] == analysis
    assert body["result"]["frase_impacto"] == "Tu palma guarda un pulso sereno."
    assert fake_ai.text_calls == 1
    assert fake_ai.image_calls == 0
    assert "Evidencia del análisis visual" in fake_ai.prompts[0]
    assert "Línea de la cabeza" in fake_ai.prompts[0]

    db_session.refresh(order)
    assert order.visual_analysis == analysis
    assert order.status == OrderStatus.COMPLETED


def test_process_image_retries_and_strips_undetected_line(client, db_session, tmp_path, monkeypatch):
    from app.api import orders as orders_api
    from app.api.deps import get_ai_service
    from app.main import app

    monkeypatch.setattr(storage_service, "BASE_DIR", tmp_path)
    monkeypatch.setattr(storage_service, "UPLOAD_DIR", tmp_path / "uploads")
    guest = uuid.uuid4()
    relative_path = f"uploads/{guest}/mano.png"
    file_path = tmp_path / relative_path
    file_path.parent.mkdir(parents=True, exist_ok=True)
    file_path.write_bytes(b"\x89PNG\r\n\x1a\nfake-image")

    experience = _create_experience(db_session)
    order = _create_order(
        db_session,
        experience,
        str(guest),
        status=OrderStatus.PAID,
        image_path=relative_path,
    )
    analysis = _analysis(heart_detected=True, head_detected=False, life_detected=True)
    fake_ai = FakeAIService(
        [
            {
                "frase_impacto": "La línea de la cabeza marca tu rumbo.",
                "desarrollo_breve": "Tu línea del corazón late con calma.",
                "consejo_simbolico": "Seguí tu intuición.",
            },
            {
                "frase_impacto": "La línea de la cabeza insiste en tu destino.",
                "desarrollo_breve": "Tu línea de la vida y tu línea del corazón están presentes.",
                "consejo_simbolico": "Seguí tu intuición.",
            },
        ]
    )

    async def fake_detect(image_bytes: bytes, mime: str) -> dict:
        return analysis

    monkeypatch.setattr(orders_api, "detect_palm_lines", fake_detect)
    app.dependency_overrides[get_ai_service] = lambda: fake_ai
    try:
        response = client.post(
            f"/api/v1/orders/{order.id}/process",
            cookies={"guest_id": str(guest)},
        )
    finally:
        app.dependency_overrides.pop(get_ai_service, None)

    assert response.status_code == 200
    body = response.json()
    assert fake_ai.text_calls == 2
    assert fake_ai.image_calls == 0
    assert len(fake_ai.prompts) == 2
    assert "NO se identificaron con seguridad" in fake_ai.prompts[1]
    combined = "\n".join(body["result"].values()).lower()
    assert "linea de la cabeza" not in combined
    assert "corazón" in combined
    assert body["result"]["frase_impacto"] == vision.FALLBACK_FIELDS["frase_impacto"]
