# Banorte INEGI ETL (Servicios quincenal)

Pipeline **100% Python (venv, sin sudo, sin make)** para:
1) Extraer el CSV desde INEGI (usando Playwright y Firefox headless).  
2) Limpiar el archivo (descarta filas 1–11, usa la fila con `Fecha` como encabezado real, transforma `1Q Ene 1988` → `date_id` y columnas de metadatos, reemplaza faltantes por `NULL`, elimina la columna B “Servicios en General”).  
3) Cargar a PostgreSQL (DB `banorte`) en la tabla `servicios` (se crea si no existe). Hace **upsert** por `date_id` y sólo sobreescribe medidas cuando el valor nuevo **no** es nulo.

> Probado con Python ≥ 3.9. **No requiere sudo.**

---

## Estructura

```
banorte_inegi_etl/
├─ .env.example
├─ requirements.txt
├─ pyproject.toml
├─ README.md
├─ config/
│  └─ column_map.csv      # Mapeo de códigos → nombre de servicio (se autogenera si no existe)
├─ data/
│  ├─ raw/                # CSVs crudos
│  └─ processed/          # CSVs limpios
├─ logs/
│  └─ app.log
├─ scripts/
│  └─ extract_inegi_csv.py
└─ src/banorte_etl/
   ├─ __init__.py
   ├─ config.py
   ├─ utils.py
   ├─ transform.py
   └─ run_pipeline.py
```

---

## Instalación (venv)

```bash
python -m venv .venv
source .venv/bin/activate   # En Windows: .venv\Scripts\activate
pip install -r requirements.txt
# (Opcional, solo si usarás el extractor) 
python -m playwright install firefox
```

> Si ya tienes tu script de extracción funcional, puedes **ignorar** `playwright` y pasar directo al paso de limpieza/carga.

---

## 1) Extraer el CSV de INEGI (opcional)

El proyecto incluye `scripts/extract_inegi_csv.py`, que abre:
```
https://www.inegi.org.mx/app/tabulados/inp/default.aspx?nc=ca66_2018a
```
Hace clic en **CSV → Exportar** y guarda el archivo en `data/` con timestamp.

Ejecuta:

```bash
python scripts/extract_inegi_csv.py
# Mover el CSV a data/raw/ si deseas mantener el histórico
```

> Si tu entorno **ya tiene** un CSV (como *ca66_2018a.csv*), colócalo en `data/raw/`.

---

## 2) Limpiar y transformar

La limpieza detecta automáticamente la fila con encabezados (la que inicia con `Fecha`).  
Se elimina la **columna B (Servicios en General)** y se crea:

- `date_id` (p.ej. `1988-01-1Q`)
- `period_start_date` (primer día de la quincena: 1 o 16)
- `year`, `month`, `quincena`

También **mapea los códigos** de columnas a **nombres de servicio** usando `config/column_map.csv`.  
Si el archivo no existe, **se genera una plantilla** (con los códigos detectados) para que la edites.

Ejecuta solo la limpieza:
```bash
python -m banorte_etl.run_pipeline --input data/raw/TU_ARCHIVO.csv --skip-load
```

El resultado quedará en `data/processed/TU_ARCHIVO_clean.csv`.

---

## 3) Cargar a PostgreSQL (tabla `servicios`)

Conexión por DSN (peer auth con usuario de SO, p. ej. `a00449841`):

```bash
export BANORTE_DB_DSN=postgresql:///banorte
# o usa --dsn
python -m banorte_etl.run_pipeline --input data/raw/TU_ARCHIVO.csv --dsn postgresql:///banorte
```

### Comportamiento de la carga
- Crea la tabla `servicios` si no existe.
- Agrega **columnas faltantes** (DOUBLE PRECISION) si en el CSV limpio aparecen nuevas métricas.
- Upsert por `date_id`: `SET col = COALESCE(EXCLUDED.col, servicios.col)` → solo se sobreescriben valores cuando el nuevo **no** es nulo.

---

## Variables nulas
Se normalizan a `NULL` los siguientes valores comunes: `N/E`, `N.A.`, `N.D.`, `NA`, `""`, `" "` y variantes.

---

## Logs
Todos los pasos reportan a consola y a `logs/app.log`.

---

## Dependencias
- `pandas`, `numpy`
- `psycopg2-binary` (driver de PostgreSQL sin compilar)
- `python-dotenv` (carga `.env`)
- `playwright` (solo para extracción, opcional)

---

## Notas de mapeo de códigos → servicio
El archivo `config/column_map.csv` define el nombre final de cada métrica.  
Se genera automáticamente si no existe, con `name=to_fill_<código>`. **Edita esos nombres** para que reflejen el servicio (p. ej., `transporte_aereo`, `telefonia_movil`, etc.).

> **Importante:** La **columna B (Servicios en General)** se descarta automáticamente y **no** aparece en el mapeo.

---

## Ejemplos rápidos

```bash
# 0) Activar venv
source .venv/bin/activate

# 1) (Opcional) Descargar CSV con Playwright
python scripts/extract_inegi_csv.py

# 2) Limpiar + Cargar a DB banorte (peer auth con tu usuario de SO)
python -m banorte_etl.run_pipeline --input data/raw/ca66_2018a.csv --dsn postgresql:///banorte

# 3) Solo limpiar
python -m banorte_etl.run_pipeline --input data/raw/ca66_2018a.csv --skip-load
```
