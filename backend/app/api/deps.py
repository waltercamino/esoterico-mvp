import uuid
from fastapi import Request, Response

def get_guest_id(request: Request, response: Response) -> str:
    """
    Obtiene el guest_id de las cookies. Si no existe, genera uno nuevo
    y lo establece en la respuesta como cookie HttpOnly.
    """
    guest_id = request.cookies.get("guest_id")
    if not guest_id:
        guest_id = str(uuid.uuid4())
        # Cookie válida por 1 año, HttpOnly por seguridad
        response.set_cookie(
            key="guest_id",
            value=guest_id,
            httponly=True,
            max_age=31536000,
            samesite="lax"
        )
    return guest_id
