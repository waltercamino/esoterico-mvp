import base64
import json
import logging
import os
import re
import time
from abc import ABC, abstractmethod

import google.generativeai as genai
import httpx
from anthropic import AnthropicError, AsyncAnthropic
from google.api_core.exceptions import GoogleAPIError

from ..core.config import settings
from .storage_service import resolve_upload_path

logger = logging.getLogger("uvicorn.error")

SYSTEM_PROMPT = (
    "Eres un intérprete simbólico experto. Analiza esta mano. "
    "Responde SOLO en formato JSON con las claves: 'frase_impacto', 'desarrollo_breve', 'consejo_simbolico'. "
    "Tono: misterioso, empático, cinematográfico. No hagas diagnósticos médicos. "
    "Responde en español, sin texto adicional ni bloques de código."
)

TEXT_SYSTEM_PROMPT = (
    "Eres un intérprete simbólico experto. "
    "Responde SOLO en formato JSON con las claves: 'frase_impacto', 'desarrollo_breve', 'consejo_simbolico'. "
    "Si la experiencia es 'lectura-de-manos', agrega la clave 'lineas' con un objeto de claves "
    "'heart', 'head' y 'life'. Cada valor de 'lineas' debe ser una frase breve de 1-2 oraciones "
    "en segunda persona, simbólica y personalizada sobre lo que revela esa línea, sin describir "
    "su ubicación anatómica. En 'desarrollo_breve' escribe un párrafo sustancial de 4 a 6 oraciones "
    "que entreteja las tres líneas (corazón, cabeza y vida) en una sola narrativa coherente, profunda "
    "y poética; no repitas literalmente las frases de 'lineas', intégralas y conéctalas. Cuando el "
    "contexto lo aporte, usa con naturalidad el nombre de la persona y el contador de travesías o "
    "lecturas previas, sin inventar datos. "
    "Si la evidencia indica que una línea no se identificó con claridad, asigna null a esa clave; "
    "no inventes líneas que la evidencia no respalde. "
    "Tono: misterioso, empático, cinematográfico. No hagas diagnósticos médicos. "
    "Responde en español, sin texto adicional ni bloques de código."
)

REQUIRED_KEYS = ("frase_impacto", "desarrollo_breve", "consejo_simbolico")
LINE_KEYS = ("heart", "head", "life")
MIN_DEVELOPMENT_CHARS = 280
MIN_DEVELOPMENT_WORDS = 45
_DEVELOPMENT_CONNECTORS = {
    "heart": "Por un lado, ",
    "head": "En cuanto a tu línea de la cabeza, ",
    "life": "Y en el plano vital, ",
}
_DEVELOPMENT_FALLBACK_CLOSING = (
    "Estas fuerzas se entrelazan en tu camino para recordarte que tu historia no está escrita "
    "de una sola vez, sino que se renueva cada vez que te escuchás con honestidad y das el "
    "siguiente paso con confianza. Lo que hoy parece un cruce de caminos también es una "
    "invitación a mirar tu recorrido con compasión y a elegir con más conciencia lo que querés "
    "sostener de ahora en adelante."
)


def _normalize_line_descriptions(value: object) -> dict[str, str | None] | None:
    if not isinstance(value, dict):
        return None
    normalized: dict[str, str | None] = {}
    for key in LINE_KEYS:
        item = value.get(key)
        text = item.strip() if isinstance(item, str) else ""
        normalized[key] = text or None
    return normalized


def _lower_first(text: str) -> str:
    if len(text) >= 2 and text[0].isupper() and text[1].islower():
        return text[0].lower() + text[1:]
    return text


def _finish_sentence(text: str) -> str:
    stripped = text.strip()
    if stripped and stripped[-1] not in ".!?…":
        return f"{stripped}."
    return stripped


def _is_short_development(text: object) -> bool:
    if not isinstance(text, str):
        return True
    stripped = text.strip()
    return (
        len(stripped) < MIN_DEVELOPMENT_CHARS
        or len(stripped.split()) < MIN_DEVELOPMENT_WORDS
    )


def _enforce_development_length(content: dict) -> dict:
    line_descriptions = content.get("line_descriptions")
    if not isinstance(line_descriptions, dict):
        return content
    if not _is_short_development(content.get("desarrollo_breve")):
        return content

    fragments: list[str] = []
    for key in LINE_KEYS:
        text = line_descriptions.get(key)
        if not isinstance(text, str) or not text.strip():
            continue
        connector = _DEVELOPMENT_CONNECTORS[key]
        fragments.append(f"{connector}{_lower_first(_finish_sentence(text))}")

    fragments.append(_DEVELOPMENT_FALLBACK_CLOSING)
    content["desarrollo_breve"] = " ".join(fragments)
    return content

# Precios de Claude 3.5 Haiku (USD por millón de tokens)
INPUT_COST_PER_MILLION = 0.80
OUTPUT_COST_PER_MILLION = 4.00

# Tarifas de referencia (USD por millón de tokens); ajustar al modelo vigente
GEMINI_INPUT_COST_PER_MILLION = 0.075
GEMINI_OUTPUT_COST_PER_MILLION = 0.30
OPENROUTER_INPUT_COST_PER_MILLION = 0.10
OPENROUTER_OUTPUT_COST_PER_MILLION = 0.40

# Groq y Hugging Face son gratis en sus tiers actuales
GROQ_INPUT_COST_PER_MILLION = 0.0
GROQ_OUTPUT_COST_PER_MILLION = 0.0
HUGGINGFACE_INPUT_COST_PER_MILLION = 0.0
HUGGINGFACE_OUTPUT_COST_PER_MILLION = 0.0

KNOWN_PROVIDERS = ("gemini", "anthropic", "openrouter", "groq", "huggingface")

MEDIA_TYPES = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
}


class AIServiceError(Exception):
    """Error al comunicarse con el proveedor de IA o al interpretar su respuesta."""


class AIConfigurationError(AIServiceError):
    """Error de configuración del proveedor de IA."""


class AIService(ABC):
    @abstractmethod
    async def interpret_image(self, image_path: str, prompt: str, experience_slug: str) -> dict:
        """Interpreta una imagen y devuelve el JSON parseado y el costo estimado."""
        raise NotImplementedError

    @abstractmethod
    async def interpret_text(
        self,
        prompt: str,
        experience_slug: str,
        system_prompt: str = TEXT_SYSTEM_PROMPT,
    ) -> dict:
        """Interpreta datos de texto y devuelve el JSON parseado y el costo estimado."""
        raise NotImplementedError


def estimate_cost(
    input_tokens: int,
    output_tokens: int,
    input_cost_per_million: float = INPUT_COST_PER_MILLION,
    output_cost_per_million: float = OUTPUT_COST_PER_MILLION,
) -> float:
    cost = (
        (input_tokens / 1_000_000) * input_cost_per_million
        + (output_tokens / 1_000_000) * output_cost_per_million
    )
    return round(cost, 6)


def parse_ai_json(raw_text: str) -> dict:
    text = raw_text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.IGNORECASE)
        text = re.sub(r"\s*```$", "", text)

    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1 or end < start:
        raise AIServiceError("AI response did not contain a JSON object")

    try:
        parsed = json.loads(text[start:end + 1])
    except json.JSONDecodeError as exc:
        raise AIServiceError(f"AI response is not valid JSON: {exc}") from exc

    if not isinstance(parsed, dict):
        raise AIServiceError("AI response JSON must be an object")

    missing = [key for key in REQUIRED_KEYS if key not in parsed]
    if missing:
        raise AIServiceError(f"AI response is missing required keys: {', '.join(missing)}")

    content = {key: str(parsed[key]) for key in REQUIRED_KEYS}
    line_descriptions = _normalize_line_descriptions(
        parsed.get("lineas") if "lineas" in parsed else parsed.get("line_descriptions")
    )
    if line_descriptions is not None:
        content["line_descriptions"] = line_descriptions
    return _enforce_development_length(content)


def _resolve_image(image_path: str) -> tuple:
    try:
        path = resolve_upload_path(image_path)
    except (ValueError, OSError) as exc:
        raise AIServiceError(f"Invalid image path: {exc}") from exc

    if not path.is_file():
        raise AIServiceError(f"Image file not found: {image_path}")

    media_type = MEDIA_TYPES.get(path.suffix.lower())
    if not media_type:
        raise AIServiceError(f"Unsupported image extension: {path.suffix}")

    return path, media_type


class AnthropicService(AIService):
    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        max_tokens: int = 1024,
        base_url: str | None = None,
    ):
        self.api_key = api_key if api_key is not None else settings.ANTHROPIC_API_KEY
        if not self.api_key:
            raise AIConfigurationError("ANTHROPIC_API_KEY is not configured")
        self.model = model or settings.ANTHROPIC_MODEL
        self.max_tokens = max_tokens
        self.base_url = base_url or settings.ANTHROPIC_BASE_URL or None

    def _client_kwargs(self) -> dict:
        kwargs = {"api_key": self.api_key}
        if self.base_url:
            kwargs["base_url"] = self.base_url
        return kwargs

    async def interpret_image(self, image_path: str, prompt: str, experience_slug: str) -> dict:
        path, media_type = _resolve_image(image_path)
        encoded_image = base64.standard_b64encode(path.read_bytes()).decode("ascii")
        user_text = f"Experiencia: {experience_slug}. {prompt or 'Interpreta simbólicamente la imagen.'}"

        try:
            async with AsyncAnthropic(**self._client_kwargs()) as client:
                message = await client.messages.create(
                    model=self.model,
                    max_tokens=self.max_tokens,
                    system=SYSTEM_PROMPT,
                    messages=[
                        {
                            "role": "user",
                            "content": [
                                {
                                    "type": "image",
                                    "source": {
                                        "type": "base64",
                                        "media_type": media_type,
                                        "data": encoded_image,
                                    },
                                },
                                {"type": "text", "text": user_text},
                            ],
                        }
                    ],
                )
        except AnthropicError as exc:
            raise AIServiceError(f"AI provider request failed: {exc}") from exc

        raw_text = "".join(
            block.text
            for block in message.content
            if getattr(block, "type", None) == "text"
        )
        if not raw_text.strip():
            raise AIServiceError("AI provider returned an empty response")

        content = parse_ai_json(raw_text)
        input_tokens = int(getattr(message.usage, "input_tokens", 0) or 0)
        output_tokens = int(getattr(message.usage, "output_tokens", 0) or 0)

        return {
            "content": content,
            "ai_cost": estimate_cost(input_tokens, output_tokens),
            "usage": {
                "input_tokens": input_tokens,
                "output_tokens": output_tokens,
            },
            "provider": "anthropic",
            "model": self.model,
        }

    async def interpret_text(
        self,
        prompt: str,
        experience_slug: str,
        system_prompt: str = TEXT_SYSTEM_PROMPT,
    ) -> dict:
        user_text = f"Experiencia: {experience_slug}. {prompt}"
        try:
            async with AsyncAnthropic(**self._client_kwargs()) as client:
                message = await client.messages.create(
                    model=self.model,
                    max_tokens=self.max_tokens,
                    system=system_prompt,
                    messages=[
                        {
                            "role": "user",
                            "content": [{"type": "text", "text": user_text}],
                        }
                    ],
                )
        except AnthropicError as exc:
            raise AIServiceError(f"AI provider request failed: {exc}") from exc

        raw_text = "".join(
            block.text
            for block in message.content
            if getattr(block, "type", None) == "text"
        )
        if not raw_text.strip():
            raise AIServiceError("AI provider returned an empty response")

        content = parse_ai_json(raw_text)
        input_tokens = int(getattr(message.usage, "input_tokens", 0) or 0)
        output_tokens = int(getattr(message.usage, "output_tokens", 0) or 0)

        return {
            "content": content,
            "ai_cost": estimate_cost(input_tokens, output_tokens),
            "usage": {
                "input_tokens": input_tokens,
                "output_tokens": output_tokens,
            },
            "provider": "anthropic",
            "model": self.model,
        }


class GeminiService(AIService):
    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
    ):
        self.api_key = api_key if api_key is not None else settings.GEMINI_API_KEY
        if not self.api_key:
            raise AIConfigurationError("GEMINI_API_KEY is not configured")
        self.model_name = model or settings.GEMINI_MODEL

        genai.configure(api_key=self.api_key)

    async def interpret_image(self, image_path: str, prompt: str, experience_slug: str) -> dict:
        path, media_type = _resolve_image(image_path)
        image_part = genai.protos.Part(
            inline_data=genai.protos.Blob(
                mime_type=media_type,
                data=path.read_bytes(),
            )
        )
        full_prompt = (
            f"{SYSTEM_PROMPT}\n\n"
            f"Experiencia: {experience_slug}. "
            f"{prompt or 'Interpreta simbólicamente la imagen.'}"
        )

        try:
            model = genai.GenerativeModel(self.model_name)
            response = await model.generate_content_async(
                [full_prompt, image_part],
                generation_config={"response_mime_type": "application/json"},
            )
        except GoogleAPIError as exc:
            raise AIServiceError(f"Gemini API request failed: {exc}") from exc

        try:
            raw_text = response.text
        except Exception as exc:
            raise AIServiceError(f"Gemini returned no text: {exc}") from exc

        if not raw_text or not raw_text.strip():
            raise AIServiceError("Gemini returned an empty response")

        content = parse_ai_json(raw_text)
        usage_metadata = getattr(response, "usage_metadata", None)
        input_tokens = int(getattr(usage_metadata, "prompt_token_count", 0) or 0)
        output_tokens = int(getattr(usage_metadata, "candidates_token_count", 0) or 0)

        return {
            "content": content,
            "ai_cost": estimate_cost(
                input_tokens,
                output_tokens,
                GEMINI_INPUT_COST_PER_MILLION,
                GEMINI_OUTPUT_COST_PER_MILLION,
            ),
            "usage": {
                "input_tokens": input_tokens,
                "output_tokens": output_tokens,
            },
            "provider": "gemini",
            "model": self.model_name,
        }

    async def interpret_text(
        self,
        prompt: str,
        experience_slug: str,
        system_prompt: str = TEXT_SYSTEM_PROMPT,
    ) -> dict:
        full_prompt = f"{system_prompt}\n\nExperiencia: {experience_slug}. {prompt}"
        try:
            model = genai.GenerativeModel(self.model_name)
            response = await model.generate_content_async(
                [full_prompt],
                generation_config={"response_mime_type": "application/json"},
            )
        except GoogleAPIError as exc:
            raise AIServiceError(f"Gemini API request failed: {exc}") from exc

        try:
            raw_text = response.text
        except Exception as exc:
            raise AIServiceError(f"Gemini returned no text: {exc}") from exc

        if not raw_text or not raw_text.strip():
            raise AIServiceError("Gemini returned an empty response")

        content = parse_ai_json(raw_text)
        usage_metadata = getattr(response, "usage_metadata", None)
        input_tokens = int(getattr(usage_metadata, "prompt_token_count", 0) or 0)
        output_tokens = int(getattr(usage_metadata, "candidates_token_count", 0) or 0)

        return {
            "content": content,
            "ai_cost": estimate_cost(
                input_tokens,
                output_tokens,
                GEMINI_INPUT_COST_PER_MILLION,
                GEMINI_OUTPUT_COST_PER_MILLION,
            ),
            "usage": {
                "input_tokens": input_tokens,
                "output_tokens": output_tokens,
            },
            "provider": "gemini",
            "model": self.model_name,
        }


class OpenRouterService(AIService):
    """Adaptador compatible con la API OpenAI de OpenRouter (texto e imagen)."""

    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        base_url: str | None = None,
        max_tokens: int = 1024,
    ):
        self.api_key = api_key if api_key is not None else settings.OPENROUTER_API_KEY
        if not self.api_key:
            raise AIConfigurationError("OPENROUTER_API_KEY is not configured")
        self.model = model or settings.OPENROUTER_MODEL
        self.base_url = (base_url or settings.OPENROUTER_BASE_URL).rstrip("/")
        self.max_tokens = max_tokens

    def _headers(self) -> dict:
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": settings.OPENROUTER_SITE_URL,
            "X-Title": settings.OPENROUTER_APP_NAME,
        }

    async def _chat(self, messages: list[dict]) -> dict:
        payload = {
            "model": self.model,
            "messages": messages,
            "max_tokens": self.max_tokens,
            "temperature": 0.7,
        }
        try:
            async with httpx.AsyncClient(timeout=settings.AI_PROVIDER_TIMEOUT_SECONDS) as client:
                response = await client.post(
                    f"{self.base_url}/chat/completions",
                    headers=self._headers(),
                    json=payload,
                )
        except httpx.HTTPError as exc:
            raise AIServiceError(f"OpenRouter request failed: {exc}") from exc

        if response.status_code >= 400:
            raise AIServiceError(
                f"OpenRouter request failed ({response.status_code}): {response.text[:300]}"
            )

        try:
            data = response.json()
        except ValueError as exc:
            raise AIServiceError("OpenRouter returned invalid JSON") from exc

        choices = data.get("choices") if isinstance(data, dict) else None
        if not choices:
            raise AIServiceError("OpenRouter returned no choices")

        message = choices[0].get("message") or {}
        raw_text = message.get("content")
        if isinstance(raw_text, list):
            raw_text = "".join(
                str(part.get("text", "")) for part in raw_text if isinstance(part, dict)
            )
        if not isinstance(raw_text, str) or not raw_text.strip():
            raise AIServiceError("OpenRouter returned an empty response")

        content = parse_ai_json(raw_text)
        usage = data.get("usage") if isinstance(data.get("usage"), dict) else {}
        input_tokens = int(usage.get("prompt_tokens", 0) or 0)
        output_tokens = int(usage.get("completion_tokens", 0) or 0)
        reported_cost = usage.get("cost")
        if isinstance(reported_cost, (int, float)):
            ai_cost = round(float(reported_cost), 6)
        else:
            ai_cost = estimate_cost(
                input_tokens,
                output_tokens,
                OPENROUTER_INPUT_COST_PER_MILLION,
                OPENROUTER_OUTPUT_COST_PER_MILLION,
            )

        return {
            "content": content,
            "ai_cost": ai_cost,
            "usage": {
                "input_tokens": input_tokens,
                "output_tokens": output_tokens,
            },
            "provider": "openrouter",
            "model": self.model,
        }

    async def interpret_image(self, image_path: str, prompt: str, experience_slug: str) -> dict:
        path, media_type = _resolve_image(image_path)
        encoded_image = base64.standard_b64encode(path.read_bytes()).decode("ascii")
        user_text = f"Experiencia: {experience_slug}. {prompt or 'Interpreta simbólicamente la imagen.'}"
        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": user_text},
                    {
                        "type": "image_url",
                        "image_url": {"url": f"data:{media_type};base64,{encoded_image}"},
                    },
                ],
            },
        ]
        return await self._chat(messages)

    async def interpret_text(
        self,
        prompt: str,
        experience_slug: str,
        system_prompt: str = TEXT_SYSTEM_PROMPT,
    ) -> dict:
        user_text = f"Experiencia: {experience_slug}. {prompt}"
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_text},
        ]
        return await self._chat(messages)


class GroqService(AIService):
    """Adaptador compatible con la API OpenAI de Groq (texto e imagen)."""

    GROQ_BASE_URL = "https://api.groq.com/openai/v1"

    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        base_url: str | None = None,
        max_tokens: int = 1024,
    ):
        self.api_key = api_key if api_key is not None else settings.GROQ_API_KEY
        if not self.api_key:
            raise AIConfigurationError("GROQ_API_KEY is not configured")
        self.model = model or settings.GROQ_MODEL
        self.base_url = (base_url or self.GROQ_BASE_URL).rstrip("/")
        self.max_tokens = max_tokens

    def _headers(self) -> dict:
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

    async def _chat(self, messages: list[dict]) -> dict:
        payload = {
            "model": self.model,
            "messages": messages,
            "max_tokens": self.max_tokens,
            "temperature": 0.7,
        }
        try:
            async with httpx.AsyncClient(timeout=settings.AI_PROVIDER_TIMEOUT_SECONDS) as client:
                response = await client.post(
                    f"{self.base_url}/chat/completions",
                    headers=self._headers(),
                    json=payload,
                )
        except httpx.HTTPError as exc:
            raise AIServiceError(f"Groq request failed: {exc}") from exc

        if response.status_code >= 400:
            raise AIServiceError(
                f"Groq request failed ({response.status_code}): {response.text[:300]}"
            )

        try:
            data = response.json()
        except ValueError as exc:
            raise AIServiceError("Groq returned invalid JSON") from exc

        choices = data.get("choices") if isinstance(data, dict) else None
        if not choices:
            raise AIServiceError("Groq returned no choices")

        message = choices[0].get("message") or {}
        raw_text = message.get("content")
        if isinstance(raw_text, list):
            raw_text = "".join(
                str(part.get("text", "")) for part in raw_text if isinstance(part, dict)
            )
        if not isinstance(raw_text, str) or not raw_text.strip():
            raise AIServiceError("Groq returned an empty response")

        content = parse_ai_json(raw_text)
        usage = data.get("usage") if isinstance(data.get("usage"), dict) else {}
        input_tokens = int(usage.get("prompt_tokens", 0) or 0)
        output_tokens = int(usage.get("completion_tokens", 0) or 0)

        return {
            "content": content,
            "ai_cost": estimate_cost(
                input_tokens,
                output_tokens,
                GROQ_INPUT_COST_PER_MILLION,
                GROQ_OUTPUT_COST_PER_MILLION,
            ),
            "usage": {
                "input_tokens": input_tokens,
                "output_tokens": output_tokens,
            },
            "provider": "groq",
            "model": self.model,
        }

    async def interpret_image(self, image_path: str, prompt: str, experience_slug: str) -> dict:
        path, media_type = _resolve_image(image_path)
        encoded_image = base64.standard_b64encode(path.read_bytes()).decode("ascii")
        user_text = f"Experiencia: {experience_slug}. {prompt or 'Interpreta simbólicamente la imagen.'}"
        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": user_text},
                    {
                        "type": "image_url",
                        "image_url": {"url": f"data:{media_type};base64,{encoded_image}"},
                    },
                ],
            },
        ]
        return await self._chat(messages)

    async def interpret_text(
        self,
        prompt: str,
        experience_slug: str,
        system_prompt: str = TEXT_SYSTEM_PROMPT,
    ) -> dict:
        user_text = f"Experiencia: {experience_slug}. {prompt}"
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_text},
        ]
        return await self._chat(messages)


class HuggingFaceService(AIService):
    """Adaptador compatible con la API OpenAI de Hugging Face Inference (texto e imagen)."""

    HUGGINGFACE_BASE_URL = "https://router.huggingface.co/v1"

    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        base_url: str | None = None,
        max_tokens: int = 1024,
    ):
        self.api_key = api_key if api_key is not None else settings.HUGGINGFACE_API_KEY
        if not self.api_key:
            raise AIConfigurationError("HUGGINGFACE_API_KEY is not configured")
        self.model = model or settings.HUGGINGFACE_MODEL
        self.base_url = (base_url or self.HUGGINGFACE_BASE_URL).rstrip("/")
        self.max_tokens = max_tokens

    def _headers(self) -> dict:
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

    async def _chat(self, messages: list[dict]) -> dict:
        payload = {
            "model": self.model,
            "messages": messages,
            "max_tokens": self.max_tokens,
            "temperature": 0.7,
        }
        try:
            async with httpx.AsyncClient(timeout=settings.AI_PROVIDER_TIMEOUT_SECONDS) as client:
                response = await client.post(
                    f"{self.base_url}/chat/completions",
                    headers=self._headers(),
                    json=payload,
                )
        except httpx.HTTPError as exc:
            raise AIServiceError(f"Hugging Face request failed: {exc}") from exc

        if response.status_code >= 400:
            raise AIServiceError(
                f"Hugging Face request failed ({response.status_code}): {response.text[:300]}"
            )

        try:
            data = response.json()
        except ValueError as exc:
            raise AIServiceError("Hugging Face returned invalid JSON") from exc

        choices = data.get("choices") if isinstance(data, dict) else None
        if not choices:
            raise AIServiceError("Hugging Face returned no choices")

        message = choices[0].get("message") or {}
        raw_text = message.get("content")
        if isinstance(raw_text, list):
            raw_text = "".join(
                str(part.get("text", "")) for part in raw_text if isinstance(part, dict)
            )
        if not isinstance(raw_text, str) or not raw_text.strip():
            raise AIServiceError("Hugging Face returned an empty response")

        content = parse_ai_json(raw_text)
        usage = data.get("usage") if isinstance(data.get("usage"), dict) else {}
        input_tokens = int(usage.get("prompt_tokens", 0) or 0)
        output_tokens = int(usage.get("completion_tokens", 0) or 0)

        return {
            "content": content,
            "ai_cost": estimate_cost(
                input_tokens,
                output_tokens,
                HUGGINGFACE_INPUT_COST_PER_MILLION,
                HUGGINGFACE_OUTPUT_COST_PER_MILLION,
            ),
            "usage": {
                "input_tokens": input_tokens,
                "output_tokens": output_tokens,
            },
            "provider": "huggingface",
            "model": self.model,
        }

    async def interpret_image(self, image_path: str, prompt: str, experience_slug: str) -> dict:
        path, media_type = _resolve_image(image_path)
        encoded_image = base64.standard_b64encode(path.read_bytes()).decode("ascii")
        user_text = f"Experiencia: {experience_slug}. {prompt or 'Interpreta simbólicamente la imagen.'}"
        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": user_text},
                    {
                        "type": "image_url",
                        "image_url": {"url": f"data:{media_type};base64,{encoded_image}"},
                    },
                ],
            },
        ]
        return await self._chat(messages)

    async def interpret_text(
        self,
        prompt: str,
        experience_slug: str,
        system_prompt: str = TEXT_SYSTEM_PROMPT,
    ) -> dict:
        user_text = f"Experiencia: {experience_slug}. {prompt}"
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_text},
        ]
        return await self._chat(messages)


def provider_is_configured(provider_name: str) -> bool:
    name = (provider_name or "").strip().lower()
    if name == "gemini":
        return bool(settings.GEMINI_API_KEY)
    if name == "anthropic":
        return bool(settings.ANTHROPIC_API_KEY)
    if name == "openrouter":
        return bool(settings.OPENROUTER_API_KEY)
    if name == "groq":
        return bool(settings.GROQ_API_KEY)
    if name == "huggingface":
        return bool(settings.HUGGINGFACE_API_KEY)
    return False


def configured_ai_priority(task_type: str = "text") -> list[str]:
    if task_type == "vision":
        raw = os.environ.get("AI_VISION_PRIORITY") or settings.AI_VISION_PRIORITY or ""
    else:
        raw = os.environ.get("AI_TEXT_PRIORITY") or settings.AI_TEXT_PRIORITY or ""
    ordered: list[str] = []
    for item in raw.split(","):
        name = item.strip().lower()
        if name and name not in ordered:
            ordered.append(name)
    if not ordered:
        fallback = os.environ.get("AI_PROVIDER_PRIORITY") or settings.AI_PROVIDER_PRIORITY or ""
        for item in fallback.split(","):
            name = item.strip().lower()
            if name and name not in ordered:
                ordered.append(name)
    if not ordered:
        fallback = (settings.AI_PROVIDER or "gemini").strip().lower()
        if fallback:
            ordered.append(fallback)
    return ordered


def build_provider(provider_name: str, model: str | None = None) -> AIService:
    name = (provider_name or "").strip().lower()
    if name == "gemini-2.0-flash":
        return GeminiService(model="gemini-2.0-flash")
    if name == "gemini-1.5-pro":
        return GeminiService(model="gemini-1.5-pro")
    if name == "gemini":
        return GeminiService(model=model)
    if name.startswith("gemini-"):
        return GeminiService(model=name)
    if name == "anthropic":
        return AnthropicService(model=model)
    if name == "openrouter":
        return OpenRouterService(model=model)
    if name == "groq":
        return GroqService(model=model)
    if name == "huggingface":
        return HuggingFaceService(model=model)
    raise AIConfigurationError(f"Unsupported AI provider: {provider_name}")


class AIOrchestrator(AIService):
    """Ejecuta la IA en orden de prioridad y hace failover ante errores."""

    def __init__(self, priority: list[str] | None = None, task_type: str = "text"):
        self._explicit_priority = priority
        self.task_type = task_type

    def priority(self) -> list[str]:
        if self._explicit_priority is not None:
            return list(self._explicit_priority)
        return configured_ai_priority(self.task_type)

    def _provider_model(self, provider_name: str, task_type: str) -> str | None:
        name = (provider_name or "").strip().lower()
        if task_type == "vision":
            if name == "gemini":
                return settings.GEMINI_VISION_MODEL
            if name == "openrouter":
                return settings.OPENROUTER_VISION_MODEL
        return None

    async def _execute(self, method_name: str, **kwargs) -> dict:
        attempts: list[dict] = []
        errors: list[str] = []
        task_type = "vision" if method_name == "interpret_image" else "text"
        priority = self._explicit_priority if self._explicit_priority is not None else configured_ai_priority(task_type)

        for provider_name in priority:
            started = time.perf_counter()
            try:
                provider = build_provider(
                    provider_name,
                    model=self._provider_model(provider_name, task_type),
                )
            except AIConfigurationError as exc:
                attempts.append(
                    {
                        "provider": provider_name,
                        "status": "skipped",
                        "seconds": round(time.perf_counter() - started, 4),
                        "error": str(exc),
                    }
                )
                errors.append(f"{provider_name}: {exc}")
                continue

            try:
                result = await getattr(provider, method_name)(**kwargs)
            except AIServiceError as exc:
                attempts.append(
                    {
                        "provider": provider_name,
                        "status": "failed",
                        "seconds": round(time.perf_counter() - started, 4),
                        "error": str(exc),
                    }
                )
                errors.append(f"{provider_name}: {exc}")
                continue
            except Exception as exc:
                attempts.append(
                    {
                        "provider": provider_name,
                        "status": "failed",
                        "seconds": round(time.perf_counter() - started, 4),
                        "error": str(exc),
                    }
                )
                errors.append(f"{provider_name}: {exc}")
                continue

            attempts.append(
                {
                    "provider": provider_name,
                    "status": "success",
                    "seconds": round(time.perf_counter() - started, 4),
                    "error": None,
                }
            )
            successful_result = dict(result)
            successful_result["provider"] = provider_name
            successful_result["ai_attempts"] = attempts
            logger.info(
                "AI task=%s provider=%s model=%s",
                method_name,
                provider_name,
                successful_result.get("model"),
            )
            return successful_result

        detail = "; ".join(errors) if errors else "No AI provider is configured"
        error = AIServiceError(f"All AI providers failed: {detail}")
        error.attempts = attempts
        raise error

    async def interpret_image(self, image_path: str, prompt: str, experience_slug: str) -> dict:
        return await self._execute(
            "interpret_image",
            image_path=image_path,
            prompt=prompt,
            experience_slug=experience_slug,
        )

    async def interpret_text(
        self,
        prompt: str,
        experience_slug: str,
        system_prompt: str = TEXT_SYSTEM_PROMPT,
    ) -> dict:
        return await self._execute(
            "interpret_text",
            prompt=prompt,
            experience_slug=experience_slug,
            system_prompt=system_prompt,
        )


def build_ai_service(task_type: str = "text") -> AIService:
    return AIOrchestrator(task_type=task_type)