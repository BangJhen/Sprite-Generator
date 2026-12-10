"""SQLite repository for Sprite Studio generation history."""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

from ..core.config import HISTORY_DB_PATH


CREATE_CHARACTERS_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS characters (
    character_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    body_type TEXT NOT NULL DEFAULT 'auto',
    image_filename TEXT NOT NULL,
    image_url TEXT NOT NULL,
    created_at TEXT NOT NULL
);
"""

CREATE_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS generation_history (
    job_id TEXT PRIMARY KEY,
    created_at TEXT NOT NULL,
    character_id TEXT,
    character_name TEXT,
    label TEXT NOT NULL,
    prompt TEXT NOT NULL,
    model TEXT NOT NULL,
    provider TEXT NOT NULL,
    facing TEXT NOT NULL,
    body_type TEXT NOT NULL DEFAULT 'auto',
    fps INTEGER NOT NULL,
    frame_count INTEGER NOT NULL,
    elapsed_seconds REAL NOT NULL,
    cost_usd REAL NOT NULL DEFAULT 0.0,
    source TEXT NOT NULL DEFAULT 'api',
    cache_key TEXT NOT NULL DEFAULT '',
    reference_filename TEXT NOT NULL,
    reference_url TEXT NOT NULL,
    preview_gif_url TEXT NOT NULL,
    contact_sheet_url TEXT NOT NULL,
    spritesheet_url TEXT NOT NULL,
    spritesheet_json_url TEXT NOT NULL,
    raw_sheet_url TEXT NOT NULL,
    frame_urls_json TEXT NOT NULL
);
"""


@contextmanager
def _connect(db_path: Path | None = None) -> Iterator[sqlite3.Connection]:
    target = db_path if db_path is not None else HISTORY_DB_PATH
    target.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(target))
    conn.row_factory = sqlite3.Row
    try:
        yield conn
    finally:
        conn.close()


def _ensure_schema(conn: sqlite3.Connection) -> None:
    conn.execute(CREATE_CHARACTERS_TABLE_SQL)
    conn.execute(CREATE_TABLE_SQL)
    cols = {row["name"] for row in conn.execute("PRAGMA table_info(generation_history)").fetchall()}
    if "body_type" not in cols:
        conn.execute("ALTER TABLE generation_history ADD COLUMN body_type TEXT NOT NULL DEFAULT 'auto'")
    if "cost_usd" not in cols:
        conn.execute("ALTER TABLE generation_history ADD COLUMN cost_usd REAL NOT NULL DEFAULT 0.0")
    if "source" not in cols:
        conn.execute("ALTER TABLE generation_history ADD COLUMN source TEXT NOT NULL DEFAULT 'api'")
    if "cache_key" not in cols:
        conn.execute("ALTER TABLE generation_history ADD COLUMN cache_key TEXT NOT NULL DEFAULT ''")
    if "character_id" not in cols:
        conn.execute("ALTER TABLE generation_history ADD COLUMN character_id TEXT")
    if "character_name" not in cols:
        conn.execute("ALTER TABLE generation_history ADD COLUMN character_name TEXT")


def init_db(db_path: Path | None = None) -> Path:
    target = db_path if db_path is not None else HISTORY_DB_PATH
    with _connect(target) as conn:
        _ensure_schema(conn)
        conn.commit()
    return target


def _row_to_dict(row: sqlite3.Row) -> dict[str, Any]:
    data = dict(row)
    frame_urls_raw = data.pop("frame_urls_json", "[]")
    data.pop("cache_key", None)
    data["frame_urls"] = json.loads(frame_urls_raw)
    data.setdefault("body_type", "auto")
    data.setdefault("cost_usd", 0.0)
    data.setdefault("source", "api")
    data["cached"] = data.get("source") == "cache"
    return data


def insert_history(record: dict[str, Any], cache_key: str = "", db_path: Path | None = None) -> None:
    with _connect(db_path) as conn:
        _ensure_schema(conn)
        conn.execute(
            """
            INSERT OR REPLACE INTO generation_history (
                job_id, created_at, character_id, character_name, label, prompt, model, provider,
                facing, body_type, fps, frame_count, elapsed_seconds, cost_usd, source, cache_key,
                reference_filename, reference_url, preview_gif_url, contact_sheet_url,
                spritesheet_url, spritesheet_json_url, raw_sheet_url, frame_urls_json
            ) VALUES (
                :job_id, :created_at, :character_id, :character_name, :label, :prompt, :model, :provider,
                :facing, :body_type, :fps, :frame_count, :elapsed_seconds, :cost_usd, :source, :cache_key,
                :reference_filename, :reference_url, :preview_gif_url, :contact_sheet_url,
                :spritesheet_url, :spritesheet_json_url, :raw_sheet_url, :frame_urls_json
            )
            """,
            {
                **record,
                "character_id": record.get("character_id"),
                "character_name": record.get("character_name"),
                "body_type": record.get("body_type", "auto"),
                "cost_usd": float(record.get("cost_usd", 0.0)),
                "source": record.get("source", "api"),
                "cache_key": cache_key,
                "frame_urls_json": json.dumps(record["frame_urls"]),
            },
        )
        conn.commit()


def find_history_by_cache_key(cache_key: str, db_path: Path | None = None) -> dict[str, Any] | None:
    if not cache_key:
        return None
    with _connect(db_path) as conn:
        _ensure_schema(conn)
        row = conn.execute(
            """
            SELECT * FROM generation_history
            WHERE cache_key = ?
            ORDER BY created_at DESC
            LIMIT 1
            """,
            (cache_key,),
        ).fetchone()
    return _row_to_dict(row) if row is not None else None


def get_total_cost_usd(db_path: Path | None = None) -> float:
    with _connect(db_path) as conn:
        _ensure_schema(conn)
        row = conn.execute("SELECT COALESCE(SUM(cost_usd), 0.0) AS total FROM generation_history").fetchone()
    return round(float(row["total"]) if row is not None else 0.0, 4)


def list_history(
    limit: int = 30,
    character_id: str | None = None,
    db_path: Path | None = None,
) -> list[dict[str, Any]]:
    with _connect(db_path) as conn:
        _ensure_schema(conn)
        if character_id:
            rows = conn.execute(
                """
                SELECT * FROM generation_history
                WHERE character_id = ?
                ORDER BY created_at DESC
                LIMIT ?
                """,
                (character_id, limit),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT * FROM generation_history
                ORDER BY created_at DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
    return [_row_to_dict(r) for r in rows]


def insert_character(record: dict[str, Any], db_path: Path | None = None) -> None:
    with _connect(db_path) as conn:
        _ensure_schema(conn)
        conn.execute(
            """
            INSERT OR REPLACE INTO characters (
                character_id, name, body_type, image_filename, image_url, created_at
            ) VALUES (
                :character_id, :name, :body_type, :image_filename, :image_url, :created_at
            )
            """,
            record,
        )
        conn.commit()


def list_characters(db_path: Path | None = None) -> list[dict[str, Any]]:
    with _connect(db_path) as conn:
        _ensure_schema(conn)
        rows = conn.execute(
            """
            SELECT c.*, COUNT(h.job_id) AS animation_count
            FROM characters c
            LEFT JOIN generation_history h ON h.character_id = c.character_id
            GROUP BY c.character_id
            ORDER BY c.created_at DESC
            """
        ).fetchall()
    return [dict(r) for r in rows]


def get_character(character_id: str, db_path: Path | None = None) -> dict[str, Any] | None:
    with _connect(db_path) as conn:
        _ensure_schema(conn)
        row = conn.execute(
            """
            SELECT c.*, COUNT(h.job_id) AS animation_count
            FROM characters c
            LEFT JOIN generation_history h ON h.character_id = c.character_id
            WHERE c.character_id = ?
            GROUP BY c.character_id
            """,
            (character_id,),
        ).fetchone()
    return dict(row) if row is not None else None


def delete_character(character_id: str, db_path: Path | None = None) -> bool:
    with _connect(db_path) as conn:
        _ensure_schema(conn)
        cur = conn.execute("DELETE FROM characters WHERE character_id = ?", (character_id,))
        conn.commit()
        return cur.rowcount > 0


def get_history(job_id: str, db_path: Path | None = None) -> dict[str, Any] | None:
    with _connect(db_path) as conn:
        _ensure_schema(conn)
        row = conn.execute(
            "SELECT * FROM generation_history WHERE job_id = ?",
            (job_id,),
        ).fetchone()
    return _row_to_dict(row) if row is not None else None


def delete_history(job_id: str, db_path: Path | None = None) -> bool:
    with _connect(db_path) as conn:
        _ensure_schema(conn)
        cur = conn.execute(
            "DELETE FROM generation_history WHERE job_id = ?",
            (job_id,),
        )
        conn.commit()
        return cur.rowcount > 0


def update_history_fps(job_id: str, fps: int, db_path: Path | None = None) -> bool:
    with _connect(db_path) as conn:
        _ensure_schema(conn)
        cur = conn.execute(
            "UPDATE generation_history SET fps = ? WHERE job_id = ?",
            (fps, job_id),
        )
        conn.commit()
        return cur.rowcount > 0
