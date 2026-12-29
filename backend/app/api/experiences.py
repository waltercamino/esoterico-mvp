from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session
from ..core.database import get_db
from ..models.experience import Experience
from ..schemas.experience import ExperienceCatalogRead, ExperienceDetailRead

router = APIRouter(prefix="/experiences", tags=["Experiences"])


@router.get("/", response_model=list[ExperienceCatalogRead])
def list_experiences(db: Session = Depends(get_db)):
    """Lista las experiencias activas del catálogo público, sin precios."""
    experiences = db.scalars(select(Experience).where(Experience.active == True)).all()
    return experiences


@router.get("/{slug}", response_model=ExperienceDetailRead)
def get_experience_by_slug(slug: str, db: Session = Depends(get_db)):
    """Obtiene el detalle de una experiencia activa por su slug, incluido el precio."""
    experience = db.scalars(
        select(Experience).where(Experience.slug == slug, Experience.active == True)
    ).first()
    if not experience:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Experience not found")
    return experience
