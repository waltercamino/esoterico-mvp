"""Limpieza programada de fotos subidas según UPLOAD_RETENTION_DAYS.

Uso (desde backend/):
    python scripts/cleanup_uploads.py
    python scripts/cleanup_uploads.py --days 30
"""

import argparse
import json
import sys
from pathlib import Path

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))
load_dotenv(BACKEND_DIR / ".env")

from app.core.config import settings  # noqa: E402
from app.services.storage_service import cleanup_expired_uploads  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Elimina archivos de uploads/ más antiguos que la retención configurada."
    )
    parser.add_argument(
        "--days",
        type=int,
        default=None,
        help=f"Días de retención (por defecto UPLOAD_RETENTION_DAYS={settings.UPLOAD_RETENTION_DAYS}).",
    )
    args = parser.parse_args(argv)
    days = settings.UPLOAD_RETENTION_DAYS if args.days is None else args.days
    if days < 0:
        parser.error("--days debe ser mayor o igual a 0")

    summary = cleanup_expired_uploads(days)
    print(json.dumps(summary, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
