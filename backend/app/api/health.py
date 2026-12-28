from fastapi import APIRouter

from ..services.ai_health import get_ai_health

router = APIRouter(prefix="/health", tags=["Health"])


@router.get("/ai")
async def ai_health():
    """Estado de salud de los proveedores de IA según la prioridad configurada."""
    return await get_ai_health()
