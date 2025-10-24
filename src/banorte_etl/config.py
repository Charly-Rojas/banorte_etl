from __future__ import annotations
import os
from dataclasses import dataclass
from dotenv import load_dotenv

load_dotenv()

@dataclass
class Settings:
    db_dsn: str = os.getenv("BANORTE_DB_DSN", "postgresql:///banorte")
    log_level: str = os.getenv("LOG_LEVEL", "INFO")
    input_csv: str | None = os.getenv("INPUT_CSV")

SETTINGS = Settings()
