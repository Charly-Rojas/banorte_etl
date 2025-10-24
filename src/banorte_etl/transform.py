from __future__ import annotations
import logging, csv, io
from pathlib import Path
import pandas as pd

from .utils import parse_quincena, to_float_or_none
logger = logging.getLogger(__name__)

def detect_header_row(csv_path: Path, encoding: str = "latin-1") -> int:
    # Find the line number (0-based) that contains the header ("Fecha", codes...)
    with csv_path.open("r", encoding=encoding, newline="") as f:
        for i, line in enumerate(f):
            if line.startswith('"Fecha"'):
                logger.info(f"Header detectado en línea {i+1} (1-based)")
                return i
    raise RuntimeError("No se encontró encabezado 'Fecha' en el CSV.")

def load_column_map(map_path: Path, codes: list[str]) -> dict[str, str]:
    mapping = {}
    if map_path.exists():
        dfm = pd.read_csv(map_path)
        for _, r in dfm.iterrows():
            mapping[str(r['code']).strip()] = str(r['name']).strip()
    else:
        logger.warning(f"No existe {map_path}. Se generará automáticamente.")
        rows = []
        for code in codes:
            if not code:
                continue
            rows.append({"code": code, "name": f"to_fill_{code}"})
        pd.DataFrame(rows).to_csv(map_path, index=False)
        logger.warning(f"Se creó plantilla de mapeo en {map_path}. Edita 'name' para cada 'code'.")
        for r in rows:
            mapping[r['code']] = r['name']
    return mapping

def clean_csv(csv_path: Path, out_path: Path, map_path: Path) -> Path:
    logger.info(f"Leyendo CSV crudo: {csv_path}")
    header_row = 11
    df = pd.read_csv(csv_path, skiprows=header_row, encoding="latin-1")
    # --- Eliminar columnas vacías o sin nombre (INEGI suele incluir una al final) ---
    df = df.loc[:, ~df.columns.str.contains("^Unnamed")]
    df = df.dropna(axis=1, how="all")
    logger.info("Columnas vacías o sin nombre eliminadas.")

    # Eliminar las últimas 4 filas (INEGI incluye notas y fuente al final)
    df = df.iloc[:-3, :].reset_index(drop=True)
    logger.info("Eliminadas las últimas 3 filas (notas de fuente del INEGI).")

    # Drop trailing empty column if present (header is NaN or empty string)
    if df.columns[-1] == df.columns[-1] and (str(df.columns[-1]).strip() == '' or pd.isna(df.columns[-1])):
        df = df.iloc[:, :-1]

    # Ensure expected 'Fecha' first col
    #if str(df.columns[0]).strip() != "Fecha":
    first_col = str(df.columns[0]).strip().replace("\ufeff", "")
    if not first_col.lower().startswith("fecha"):
        raise RuntimeError(f"La primera columna no parece ser 'Fecha' sino '{first_col}'. Revisa el archivo.")

    # Build codes list and drop General Services (2nd column, position index 1)
    codes = [str(c).strip() for c in df.columns.tolist()[1:]]
    if codes and codes[0]:
        logger.info(f"Eliminando columna de 'Servicios en General' con código {codes[0]}")
        df.drop(columns=df.columns[1], inplace=True)

    # Load / create mapping
    codes = [str(c).strip() for c in df.columns.tolist()[1:]]  # recompute after drop
    col_map = load_column_map(map_path, codes)

    # --- Normalizar encabezados para evitar espacios o comillas ---
    df.columns = (
        df.columns.astype(str)
        .str.strip()
        .str.replace('"', "")
        .str.replace("'", "")
    )
    logger.info(f"Encabezados normalizados")



    # Rename headers: code -> service name (snake_case)
    renames = {}
    for c in codes:
        name = col_map.get(c, c)
        # sanitize
        safe = name
        # to snake_case ascii
        import re, unicodedata
        safe = unicodedata.normalize("NFKD", safe).encode("ascii", "ignore").decode("ascii")
        safe = re.sub(r"[^A-Za-z0-9_]+", "_", safe).strip("_").lower()
        if not safe:
            safe = f"col_{c}"
        renames[c] = safe
    df = df.rename(columns=renames)

    # Parse Fecha to IDs and date parts
    meta_cols = [parse_quincena(f) for f in df["Fecha"].astype(str).tolist()]
    date_id, period_start, year, month, quincena = zip(*meta_cols)
    df.insert(1, "date_id", list(date_id))
    df.insert(2, "period_start_date", list(period_start))
    df.insert(3, "year", list(year))
    df.insert(4, "month", list(month))
    df.insert(5, "quincena", list(quincena))

    # Drop raw Fecha column
    df.drop(columns=["Fecha"], inplace=True)

    # Normalize missing and cast to float for all measures
    measure_cols = [c for c in df.columns if c not in ("date_id","period_start_date","year","month","quincena")]
    for c in measure_cols:
        df[c] = df[c].map(to_float_or_none)

    # Write cleaned CSV
    out_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(out_path, index=False)
    logger.info(f"Archivo limpio escrito en: {out_path}")
    return out_path
