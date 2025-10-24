from __future__ import annotations
import logging
from pathlib import Path
from typing import Sequence, Dict, Any
import pandas as pd
import psycopg2
from psycopg2.extras import execute_values

logger = logging.getLogger(__name__)

def ensure_table(conn, table: str, measure_cols: Sequence[str]) -> None:
    with conn.cursor() as cur:
        cur.execute(f"""
        CREATE TABLE IF NOT EXISTS {table} (
            date_id TEXT PRIMARY KEY,
            period_start_date DATE NOT NULL,
            year INT NOT NULL,
            month INT NOT NULL,
            quincena SMALLINT NOT NULL
        );
        """)
        conn.commit()
        # Add missing measure columns as DOUBLE PRECISION
        for col in measure_cols:
            cur.execute("""
                SELECT 1 FROM information_schema.columns
                WHERE table_name=%s AND column_name=%s
            """, (table, col))
            if cur.fetchone() is None:
                logger.info(f"Añadiendo columna faltante: {col} DOUBLE PRECISION")
                cur.execute(f"ALTER TABLE {table} ADD COLUMN {col} DOUBLE PRECISION;")
        conn.commit()

def upsert_dataframe(conn, table: str, df: pd.DataFrame) -> tuple[int,int]:
    cols = list(df.columns)
    measure_cols = [c for c in cols if c not in ("date_id","period_start_date","year","month","quincena")]
    ensure_table(conn, table, measure_cols)

    # Build ON CONFLICT update clause with COALESCE: only overwrite if incoming is NOT NULL
    set_clauses = []
    for c in measure_cols:
        set_clauses.append(f"{c} = COALESCE(EXCLUDED.{c}, {table}.{c})")
    set_sql = ", ".join(set_clauses)

    rows = [tuple(None if pd.isna(v) else v for v in r) for r in df.itertuples(index=False, name=None)]
    insert_sql = f"""
        INSERT INTO {table} ({", ".join(cols)})
        VALUES %s
        ON CONFLICT (date_id) DO UPDATE
        SET {set_sql};
    """

    with conn.cursor() as cur:
        execute_values(cur, insert_sql, rows, page_size=1000)
    conn.commit()
    # We can't easily get insert vs update counts from psycopg2 with execute_values; return (len, 0)
    return len(rows), 0
