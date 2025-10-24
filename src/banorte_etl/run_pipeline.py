from __future__ import annotations
import argparse, logging
from pathlib import Path
import os
import pandas as pd
import psycopg2

from .config import SETTINGS
from .utils import setup_logging
from .transform import clean_csv
from .load import upsert_dataframe

def main():
    parser = argparse.ArgumentParser(description="ETL INEGI Servicios -> PostgreSQL (Banorte)")
    parser.add_argument("--input", help="Ruta al CSV crudo (si omites, usa $INPUT_CSV o el más reciente en data/raw)", default=None)
    parser.add_argument("--dsn", help="PostgreSQL DSN (default: $BANORTE_DB_DSN)", default=None)
    parser.add_argument("--table", help="Nombre de tabla destino", default="servicios")
    parser.add_argument("--skip-load", action="store_true", help="Solo limpiar y no cargar a DB")
    parser.add_argument("--log-level", default=None)
    args = parser.parse_args()

    log_level = args.log_level or SETTINGS.log_level
    setup_logging(log_level, log_path=str(Path("logs/app.log")))

    # Resolve input CSV
    csv_path = None
    if args.input:
        csv_path = Path(args.input)
    elif SETTINGS.input_csv:
        csv_path = Path(SETTINGS.input_csv)
    else:
        # pick latest CSV in data/raw or project root data/ (fallback)
        candidates = list(Path("data").glob("*.csv")) + list(Path("data/raw").glob("*.csv"))
        if not candidates:
            raise SystemExit("No se encontró CSV. Pásalo por --input o coloca el archivo en data/raw/.")
        csv_path = max(candidates, key=lambda p: p.stat().st_mtime)

    if not csv_path.exists():
        raise SystemExit(f"No existe el archivo: {csv_path}")

    # Clean -> produce processed CSV
    map_path = Path("config/column_map.csv")
    print("map_path")
    print(map_path)
    out_name = f"{csv_path.stem}_clean.csv"
    out_path = Path("data/processed") / out_name
    cleaned_csv = clean_csv(csv_path, out_path, map_path)

    if args.skip_load:
        logging.info("Paso de carga a DB omitido (--skip-load).")
        return

    # Load to PostgreSQL
    dsn = args.dsn or SETTINGS.db_dsn
    logging.info(f"Conectando a PostgreSQL con DSN: {dsn}")
    conn = psycopg2.connect(dsn)  # Para peer auth, asegúrate que tu OS user tiene acceso.
    try:
        df = pd.read_csv(cleaned_csv, parse_dates=["period_start_date"])
        inserted, updated = upsert_dataframe(conn, args.table, df)
        logging.info(f"Upsert completado. Filas procesadas: {inserted}.")
        print(f"[OK] Carga completa a tabla '{args.table}'. Filas: {inserted}.")
    finally:
        conn.close()

if __name__ == "__main__":
    main()
