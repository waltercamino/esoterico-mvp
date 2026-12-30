import asyncio
from app.services.ai_engine import GeminiService, GroqService, OpenRouterService, HuggingFaceService

async def check_provider(name, service_class):
    try:
        service = service_class()
        result = await service.interpret_text(
            prompt="Escribe una frase corta de prueba",
            experience_slug="test"
        )
        print(f"OK {name}: {result['content']['frase_impacto'][:50]}")
    except Exception as e:
        print(f"FAIL {name}: {type(e).__name__}: {e}")

async def main():
    await check_provider("Gemini", GeminiService)
    await check_provider("Groq", GroqService)
    await check_provider("OpenRouter", OpenRouterService)
    await check_provider("HuggingFace", HuggingFaceService)

if __name__ == "__main__":
    asyncio.run(main())
