"""
utils/schema_inspector.py
--------------------------
Schema inspection for BOTH the SQLite database and the CSV file.
Results are displayed in the Streamlit sidebar so users always know
what columns and tables are available before asking a question.

SQL functions:
    get_schema_info(db_path)   → {table: [{column, type, pk, nullable}, ...]}
    get_row_counts(db_path)    → {table: row_count}
    get_sample_rows(db_path)   → {table: [dict, ...]}  (3 rows per table)

CSV functions:
    get_csv_schema(csv_path)   → {column: {dtype, nulls, sample_values}}
    get_csv_summary(csv_path)  → {rows, columns, numeric_stats, date_range}
"""

import sqlite3
import pandas as pd
from typing import Dict, List, Any


# ═══════════════════════════════════════════════════════════════
#  SQL / SQLite functions
# ═══════════════════════════════════════════════════════════════

def get_schema_info(db_path: str) -> Dict[str, List[dict]]:
    """
    Returns the full column-level schema for every table in the SQLite DB.

    Returns
    -------
    {
      "orders": [
          {"column": "order_id",   "type": "INTEGER", "pk": True,  "nullable": False},
          {"column": "order_date", "type": "TEXT",    "pk": False, "nullable": True},
          ...
      ],
      ...
    }
    """
    conn = sqlite3.connect(db_path)
    cur  = conn.cursor()

    cur.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")
    tables = [row[0] for row in cur.fetchall()]

    schema: Dict[str, List[dict]] = {}
    for table in tables:
        cur.execute(f"PRAGMA table_info({table})")
        rows = cur.fetchall()
        # PRAGMA columns: cid, name, type, notnull, dflt_value, pk
        cols = [
            {
                "column":   row[1],
                "type":     row[2] if row[2] else "UNKNOWN",
                "pk":       bool(row[5]),
                "nullable": not bool(row[3]),
            }
            for row in rows
        ]
        schema[table] = cols

    conn.close()
    return schema


def get_row_counts(db_path: str) -> Dict[str, int]:
    """
    Returns {table_name: total_row_count} for every table.
    """
    conn = sqlite3.connect(db_path)
    cur  = conn.cursor()

    cur.execute("SELECT name FROM sqlite_master WHERE type='table'")
    tables = [row[0] for row in cur.fetchall()]

    counts: Dict[str, int] = {}
    for table in tables:
        cur.execute(f"SELECT COUNT(*) FROM {table}")
        counts[table] = cur.fetchone()[0]

    conn.close()
    return counts


def get_sample_rows(db_path: str, n: int = 3) -> Dict[str, List[dict]]:
    """
    Returns up to `n` sample rows per table as a list of dicts.
    Useful for the sidebar preview so users see real data values.

    Returns
    -------
    {"orders": [{"order_id": 1, "order_date": "2024-01-15", ...}, ...], ...}
    """
    conn = sqlite3.connect(db_path)
    cur  = conn.cursor()

    cur.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")
    tables = [row[0] for row in cur.fetchall()]

    samples: Dict[str, List[dict]] = {}
    for table in tables:
        cur.execute(f"SELECT * FROM {table} LIMIT {n}")
        col_names = [desc[0] for desc in cur.description]
        samples[table] = [dict(zip(col_names, row)) for row in cur.fetchall()]

    conn.close()
    return samples


def get_table_relationships(db_path: str) -> List[dict]:
    """
    Reads FOREIGN KEY relationships from PRAGMA statements.
    Returns a list of {table, column, references_table, references_column}.
    Useful for showing how tables join in the sidebar.
    """
    conn = sqlite3.connect(db_path)
    cur  = conn.cursor()

    cur.execute("SELECT name FROM sqlite_master WHERE type='table'")
    tables = [row[0] for row in cur.fetchall()]

    relationships = []
    for table in tables:
        cur.execute(f"PRAGMA foreign_key_list({table})")
        for row in cur.fetchall():
            # row: id, seq, table, from, to, on_update, on_delete, match
            relationships.append({
                "table":             table,
                "column":            row[3],
                "references_table":  row[2],
                "references_column": row[4],
            })

    conn.close()
    return relationships


# ═══════════════════════════════════════════════════════════════
#  CSV functions
# ═══════════════════════════════════════════════════════════════

def get_csv_schema(csv_path: str) -> Dict[str, dict]:
    """
    Inspects every column in the CSV and returns type, null count,
    and up to 5 sample (unique) values.

    Returns
    -------
    {
      "order_date": {
          "dtype":         "object",
          "null_count":    0,
          "null_pct":      "0.0%",
          "sample_values": ["2024-01-15", "2024-02-03", ...]
      },
      "line_total": {
          "dtype":         "float64",
          "null_count":    0,
          "null_pct":      "0.0%",
          "sample_values": [29.99, 89.99, ...]
      },
      ...
    }
    """
    df = pd.read_csv(csv_path, nrows=5000)   # read a sample for speed

    schema: Dict[str, dict] = {}
    for col in df.columns:
        null_count = int(df[col].isna().sum())
        total      = len(df)
        schema[col] = {
            "dtype":         str(df[col].dtype),
            "null_count":    null_count,
            "null_pct":      f"{null_count / total * 100:.1f}%",
            "sample_values": df[col].dropna().unique()[:5].tolist(),
        }

    return schema


def get_csv_summary(csv_path: str) -> dict:
    """
    Returns a high-level summary of the CSV file including shape,
    numeric column stats, and date range (if an order_date column exists).

    Returns
    -------
    {
      "rows":          1484,
      "columns":       13,
      "column_names":  [...],
      "numeric_stats": {"line_total": {"min": ..., "max": ..., "mean": ...}, ...},
      "date_range":    {"min": "2023-01-01", "max": "2024-12-31"},   # if available
      "categories":    {"category": ["Electronics", ...], ...},      # object columns
    }
    """
    df = pd.read_csv(csv_path)

    summary: Dict[str, Any] = {
        "rows":         len(df),
        "columns":      len(df.columns),
        "column_names": list(df.columns),
    }

    # numeric stats
    numeric_cols = df.select_dtypes(include="number").columns.tolist()
    summary["numeric_stats"] = {}
    for col in numeric_cols:
        col_min = df[col].min()
        col_max = df[col].max()
        col_mean = df[col].mean()
        summary["numeric_stats"][col] = {
            "min":  round(float(col_min), 2) if not pd.isna(col_min) else None,
            "max":  round(float(col_max), 2) if not pd.isna(col_max) else None,
            "mean": round(float(col_mean), 2) if not pd.isna(col_mean) else None,
        }

    # date range — works if the column is named order_date or contains 'date'
    date_cols = [c for c in df.columns if "date" in c.lower()]
    if date_cols:
        try:
            dates = pd.to_datetime(df[date_cols[0]], errors="coerce")
            min_date = dates.min()
            max_date = dates.max()
            if pd.isna(min_date) or pd.isna(max_date):
                summary["date_range"] = None
            else:
                summary["date_range"] = {
                    "min": str(min_date.date()),
                    "max": str(max_date.date()),
                }
        except Exception:
            summary["date_range"] = None
    else:
        summary["date_range"] = None

    # unique values for low-cardinality object columns (good for filters)
    object_cols = df.select_dtypes(include="object").columns.tolist()
    summary["categories"] = {
        col: sorted(df[col].dropna().unique().tolist())
        for col in object_cols
        if df[col].nunique() <= 20          # only show if ≤ 20 unique values
    }

    return summary