from __future__ import annotations

import os
import warnings
from pathlib import Path

os.environ.setdefault("ANONYMIZED_TELEMETRY", "False")
os.environ.setdefault("CHROMA_TELEMETRY_ENABLED", "False")
os.environ.setdefault("POSTHOG_DISABLED", "True")
warnings.filterwarnings("ignore", message=r".*urllib3.*", category=Warning)
warnings.filterwarnings("ignore", module="chromadb")
warnings.filterwarnings("ignore", message=r".*chardet.*")

import logging

logging.getLogger("chromadb.telemetry").setLevel(logging.CRITICAL)
logging.getLogger("chromadb").setLevel(logging.WARNING)
logging.getLogger("posthog").setLevel(logging.CRITICAL)

from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
SAMPLES_DIR = DATA_DIR / "samples"
CHROMA_DIR = DATA_DIR / "chroma"
DB_PATH = DATA_DIR / "compliance.db"
UPLOAD_DIR = DATA_DIR / "uploads"

load_dotenv(ROOT_DIR / ".env")

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
EMBED_MODEL = os.getenv("EMBED_MODEL", "text-embedding-3-small")
LLM_MODEL = os.getenv("LLM_MODEL", "gpt-4o-mini")
CHROMA_COLLECTION = "compliance_docs"

EXPIRY_WINDOW_DAYS = 30
HIGH_RISK_KEYWORDS = [
    "collision",
    "pollution",
    "detention",
    "non-compliance",
    "noncompliance",
    "grounding",
    "fire",
    "casualty",
    "spill",
    "fatality",
]


def ensure_dirs() -> None:
    for d in (DATA_DIR, SAMPLES_DIR, CHROMA_DIR, UPLOAD_DIR):
        d.mkdir(parents=True, exist_ok=True)
