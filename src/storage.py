from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd


def save_wage_data(
    df: pd.DataFrame,
    database_path: Path,
    source: str,
    stats_data_id: str,
    replace: bool = True,
) -> None:
    database_path.parent.mkdir(parents=True, exist_ok=True)
    if_exists = "replace" if replace else "append"

    with sqlite3.connect(database_path) as connection:
        df.to_sql("wages", connection, if_exists=if_exists, index=False)
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS dataset_info (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            )
            """
        )
        info = {
            "source": source,
            "stats_data_id": stats_data_id,
            "row_count": str(len(df)),
            "updated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        }
        connection.executemany(
            """
            INSERT INTO dataset_info(key, value)
            VALUES(?, ?)
            ON CONFLICT(key) DO UPDATE SET value = excluded.value
            """,
            info.items(),
        )


def append_fetch_log(
    database_path: Path,
    stats_data_id: str,
    row_count: int,
    success: bool,
    message: str,
) -> None:
    database_path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(database_path) as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS fetch_logs (
                fetched_at TEXT NOT NULL,
                stats_data_id TEXT NOT NULL,
                row_count INTEGER NOT NULL,
                success INTEGER NOT NULL,
                message TEXT NOT NULL
            )
            """
        )
        connection.execute(
            """
            INSERT INTO fetch_logs(fetched_at, stats_data_id, row_count, success, message)
            VALUES(?, ?, ?, ?, ?)
            """,
            (
                datetime.now(timezone.utc).isoformat(timespec="seconds"),
                stats_data_id,
                row_count,
                1 if success else 0,
                message,
            ),
        )


def load_wage_data(database_path: Path) -> pd.DataFrame:
    if not database_path.exists():
        raise FileNotFoundError(f"保存済みデータセットが見つかりません: {database_path}")
    with sqlite3.connect(database_path) as connection:
        return pd.read_sql_query("SELECT * FROM wages", connection)


def load_dataset_info(database_path: Path) -> dict[str, str]:
    if not database_path.exists():
        return {}
    with sqlite3.connect(database_path) as connection:
        try:
            rows = connection.execute("SELECT key, value FROM dataset_info").fetchall()
        except sqlite3.DatabaseError:
            return {}
    return {key: value for key, value in rows}


def export_csv(df: pd.DataFrame, csv_path: Path) -> None:
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(csv_path, index=False, encoding="utf-8-sig")
