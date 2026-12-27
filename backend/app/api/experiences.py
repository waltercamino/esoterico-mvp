from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session
from ..core.database import get_db
from ..models.experience import Experience
from ..schemas.experience import ExperienceRead

router = APIRouter(prefix="/experiences", tags=["Experiences"])

@router.get("/", response_model=list[ExperienceRead])
def list_experiences(db: Session = Depends(get_db)):
    """Lista todas las experiencias activas."""
    experiences = db.scalars(select(Experience).where(Experience.active == True)).all()
    return experiences

@router.get("/{slug}", response_model=ExperienceRead)
def get_experience_by_slug(slug: str, db: Session = Depends(get_db)):
    """Obtiene los detalles de una experiencia por su slug."""
    experience = db.scalars(
        select(Experience).where(Experience.slug == slug, Experience.active == True)
    ).first()
    if not experience:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Experience not found")
    return experience
