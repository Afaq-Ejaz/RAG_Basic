import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
UPLOAD_DIR = Path(os.getenv("UPLOAD_DIR", PROJECT_ROOT / "uploads")).resolve()
QDRANT_PATH = os.getenv("QDRANT_PATH", str(PROJECT_ROOT / "qdrant_storage"))

MAX_UPLOAD_BYTES = 20 * 1024 * 1024
MAX_QUESTION_CHARS = 2000
MAX_TOP_K = 20
IS_PRODUCTION = os.getenv("APP_ENV", "dev").lower() == "production"


def resolve_upload(name: str) -> Path:
    """Resolve a stored upload filename; reject anything outside UPLOAD_DIR."""
    p = (UPLOAD_DIR / Path(name).name).resolve()
    if not p.is_relative_to(UPLOAD_DIR) or p.suffix.lower() != ".pdf" or not p.is_file():
        raise ValueError("Invalid or unknown upload")
    return p
