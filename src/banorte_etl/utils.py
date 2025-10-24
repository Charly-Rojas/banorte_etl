from __future__ import annotations
import logging, re, unicodedata
from datetime import date

SPANISH_MONTHS = {
    "Ene": 1, "Feb": 2, "Mar": 3, "Abr": 4, "May": 5, "Jun": 6,
    "Jul": 7, "Ago": 8, "Sep": 9, "Oct": 10, "Nov": 11, "Dic": 12
}

MISSING_SENTINELS = {"", " ", "N/E", "N.A.", "N.D.", "NA", "N/E*", "n/e", "N/E ", "-", "…", "—"}

def setup_logging(level: str = "INFO", log_path: str | None = None) -> None:
    fmt = "%(asctime)s %(levelname)-8s %(name)s :: %(message)s"
    handlers = []
    import logging
    console = logging.StreamHandler()
    console.setFormatter(logging.Formatter(fmt))
    handlers.append(console)
    if log_path:
        file_handler = logging.FileHandler(log_path, encoding="utf-8")
        file_handler.setFormatter(logging.Formatter(fmt))
        handlers.append(file_handler)
    logging.basicConfig(level=getattr(logging, level.upper(), logging.INFO), handlers=handlers)

def slugify(text: str) -> str:
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    text = re.sub(r"[^a-zA-Z0-9_]+", "_", text).strip("_")
    text = re.sub(r"__+", "_", text)
    return text.lower()

def parse_quincena(fecha: str) -> tuple[str, date, int, int, int]:
    # Expected patterns like "1Q Ene 1988" or "2Q Oct 2025"
    fecha = fecha.strip()
    m = re.match(r"(?P<q>[12])Q\s+(?P<mon>[A-Za-z]{3})\s+(?P<year>\d{4})", fecha)
    if not m:
        raise ValueError(f"Fecha no reconocida: {fecha}")
    q = int(m.group("q"))
    mon_abbr = m.group("mon").title()
    year = int(m.group("year"))
    month = SPANISH_MONTHS.get(mon_abbr)
    if not month:
        raise ValueError(f"Mes no reconocido en fecha: {fecha}")
    day = 1 if q == 1 else 16
    period_start = date(year, month, day)
    date_id = f"{year:04d}-{month:02d}-{q}Q"
    return date_id, period_start, year, month, q

def to_float_or_none(v):
    if v is None:
        return None
    s = str(v).strip()
    if s in MISSING_SENTINELS:
        return None
    try:
        return float(s)
    except Exception:
        return None
