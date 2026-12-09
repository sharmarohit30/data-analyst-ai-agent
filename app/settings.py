import os
from pathlib import Path

from dotenv import load_dotenv


ROOT_DIR = Path(__file__).resolve().parent.parent
load_dotenv(ROOT_DIR / ".env")

DATA_DIR = Path(os.getenv("APP_DATA_DIR", str(ROOT_DIR / "data"))).expanduser().resolve()
DATASETS_DIR = DATA_DIR / "datasets"
MAX_UPLOAD_MB = int(os.getenv("MAX_UPLOAD_MB", "25"))
MAX_UPLOAD_BYTES = MAX_UPLOAD_MB * 1024 * 1024
MAX_QUERY_SECONDS = int(os.getenv("MAX_QUERY_SECONDS", "20"))
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "").strip()
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-6-luna").strip()
APP_ENV = os.getenv("APP_ENV", "development").strip().lower()
APP_PASSWORD = os.getenv("APP_PASSWORD", "")

DATASETS_DIR.mkdir(parents=True, exist_ok=True)
