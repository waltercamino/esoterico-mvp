import base64
import json
import re
from abc import ABC, abstractmethod

import google.generativeai as genai
from anthropic import AnthropicError, AsyncAnthropic
from google.api_core.exceptions import GoogleAPIError

from ..core.config import settings
from .storage_service import resolve_upload_path

SYSTEM_PROMPT = (
    "Eres un intérprete simbólico experto. Analiza esta mano. "
    "Responde SOLO en formato JSON con las claves: 'frase_impacto', 'desarrollo_breve', 'consejo_simbolico'. "
    "Tono: misterioso, empático, cinematográfico. No hagas diagnósticos médicos. "
    "Responde en español, sin texto adicional ni bloques de código."
)

TEXT_SYSTEM_PROMPT = (
    "Eres un intérprete simbólico experto. "
    "Responde SOLO en formato JSON con las claves: 'frase_impacto', 'desarrollo_breve', 'consejo_simbolico'. "
    "Tono: misterioso, empático, cinematográfico. No hagas diagnósticos médicos. "
    "Responde en español, sin texto adicional ni bloques de código."
)

REQUIRED_KEYS = ("frase_impacto", "desarrollo_breve", "consejo_simbolico")

# Precios de Claude 3.5 Haiku (USD por millón de tokens)
INPUT_COST_PER_MILLION = 0.80
OUTPUT_COST_PER_MILLION = 4.00

# Tarifas de referencia (USD por millón de tokens); ajustar al modelo vigente
GEMINI_INPUT_COST_PER_MILLION = 0.075
GEMINI_OUTPUT_COST_PER_MILLION = 0.30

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

    return {key: str(parsed[key]) for key in REQUIRED_KEYS}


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
    ):
        self.api_key = api_key if api_key is not None else settings.ANTHROPIC_API_KEY
        if not self.api_key:
            raise AIConfigurationError("ANTHROPIC_API_KEY is not configured")
        self.model = model or settings.ANTHROPIC_MODEL
        self.max_tokens = max_tokens

    async def interpret_image(self, image_path: str, prompt: str, experience_slug: str) -> dict:
        path, media_type = _resolve_image(image_path)
        encoded_image = base64.standard_b64encode(path.read_bytes()).decode("ascii")
        user_text = f"Experiencia: {experience_slug}. {prompt or 'Interpreta simbólicamente la imagen.'}"

        try:
            async with AsyncAnthropic(api_key=self.api_key) as client:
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
            async with AsyncAnthropic(api_key=self.api_key) as client:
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


def build_ai_service() -> AIService:
    provider = (settings.AI_PROVIDER or "anthropic").lower()
    if provider == "anthropic":
        return AnthropicService()
    if provider == "gemini":
        return GeminiService()
    raise AIConfigurationError(f"Unsupported AI_PROVIDER: {provider}")
