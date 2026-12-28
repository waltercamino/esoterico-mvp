import asyncio
import time
from datetime import datetime, timezone

import httpx

from ..core.config import settings
from .ai_engine import configured_ai_priority, provider_is_configured

_state: dict = {"checked_at": 0.0, "snapshot": None}
_lock = asyncio.Lock()

PROBE_TIMEOUT_SECONDS = 5.0


async def _probe_gemini() -> None:
    async with httpx.AsyncClient(timeout=PROBE_TIMEOUT_SECONDS) as client:
        response = await client.get(
            "https://generativelanguage.googleapis.com/v1beta/models",
            params={"key": settings.GEMINI_API_KEY, "pageSize": 1},
        )
    if response.status_code >= 400:
        raise RuntimeError(f"HTTP {response.status_code}")


async def _probe_anthropic() -> None:
    base_url = (settings.ANTHROPIC_BASE_URL or "https://api.anthropic.com").rstrip("/")
    headers = {
        "x-api-key": settings.ANTHROPIC_API_KEY or "",
        "anthropic-version": "2023-06-01",
    }
    async with httpx.AsyncClient(timeout=PROBE_TIMEOUT_SECONDS) as client:
        response = await client.get(f"{base_url}/v1/models", headers=headers)
    if response.status_code >= 400:
        raise RuntimeError(f"HTTP {response.status_code}")


async def _probe_openrouter() -> None:
    base_url = settings.OPENROUTER_BASE_URL.rstrip("/")
    headers = {"Authorization": f"Bearer {settings.OPENROUTER_API_KEY or ''}"}
    async with httpx.AsyncClient(timeout=PROBE_TIMEOUT_SECONDS) as client:
        response = await client.get(f"{base_url}/key", headers=headers)
    if response.status_code >= 400:
        raise RuntimeError(f"HTTP {response.status_code}")


PROBES = {
    "gemini": _probe_gemini,
    "anthropic": _probe_anthropic,
    "openrouter": _probe_openrouter,
}


async def _check_provider(provider_name: str) -> dict:
    probe = PROBES.get(provider_name)
    if probe is None:
        return {
            "status": "not_configured",
            "configured": False,
            "latency_ms": None,
            "error": f"Unsupported AI provider: {provider_name}",
        }
    if not provider_is_configured(provider_name):
        return {
            "status": "not_configured",
            "configured": False,
            "latency_ms": None,
            "error": "API key not configured",
        }

    started = time.perf_counter()
    error: str | None = None
    try:
        await probe()
    except Exception as exc:
        error = str(exc) or exc.__class__.__name__
    latency_ms = round((time.perf_counter() - started) * 1000, 1)

    return {
        "status": "healthy" if error is None else "unhealthy",
        "configured": True,
        "latency_ms": latency_ms,
        "error": error,
    }


async def refresh_ai_health(force: bool = False) -> dict:
    now = time.time()
    async with _lock:
        if (
            not force
            and _state["snapshot"] is not None
            and now - _state["checked_at"] < settings.AI_HEALTH_TTL_SECONDS
        ):
            return _state["snapshot"]

        priority = configured_ai_priority()
        providers: dict[str, dict] = {}
        for provider_name in priority:
            providers[provider_name] = await _check_provider(provider_name)

        statuses = [item["status"] for item in providers.values()]
        healthy = sum(1 for status in statuses if status == "healthy")
        unhealthy = sum(1 for status in statuses if status == "unhealthy")

        if healthy > 0 and unhealthy == 0:
            overall = "healthy"
        elif healthy > 0:
            overall = "degraded"
        else:
            overall = "unhealthy"

        snapshot = {
            "status": overall,
            "checked_at": datetime.now(timezone.utc).isoformat(),
            "priority": priority,
            "providers": providers,
        }
        _state["checked_at"] = now
        _state["snapshot"] = snapshot
        return snapshot


async def get_ai_health() -> dict:
    return await refresh_ai_health(force=False)


async def ai_health_monitor() -> None:
    while True:
        try:
            await refresh_ai_health(force=True)
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            print(f"[ai_health] monitor error: {exc}")
        await asyncio.sleep(max(10, settings.AI_HEALTH_MONITOR_INTERVAL_SECONDS))
