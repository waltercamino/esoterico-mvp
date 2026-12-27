from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from ..models.base import Base
from .config import settings

engine = create_engine(
    settings.DATABASE_URL,
    pool_size=settings.DATABASE_POOL_SIZE,
    pool_pre_ping=True
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Base se importa desde app.models.base para que models y Alembic compartan el mismo metadata

def get_db():
    """Dependency para obtener sesión de base de datos"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
