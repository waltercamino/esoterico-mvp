"""Script para ejecutar migraciones y seed en deploy."""
import subprocess
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

def run_alembic_upgrade():
    """Ejecuta alembic upgrade head."""
    print("Ejecutando migraciones de base de datos...")
    result = subprocess.run(
        ["alembic", "upgrade", "head"],
        cwd=BACKEND_DIR,
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        print(f"Error en migraciones:\n{result.stderr}")
        sys.exit(1)
    print("Migraciones completadas.")

def run_seed():
    """Ejecuta seed de experiencias."""
    print("Ejecutando seed de experiencias...")
    seed_file = BACKEND_DIR / "database" / "seeds" / "001_experiences.sql"
    if not seed_file.exists():
        print(f"Archivo seed no encontrado: {seed_file}")
        return
    
    # Leer el archivo SQL
    sql_content = seed_file.read_text(encoding="utf-8")
    
    # Ejecutar con psql o sqlalchemy
    # Por ahora, solo mostrar el contenido
    print(f"Seed SQL:\n{sql_content}")
    print("Seed completado (manual).")

if __name__ == "__main__":
    run_alembic_upgrade()
    run_seed()
