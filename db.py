"""
SQLite database for Mesh Bridge.

Stores messages, nodes, and alerts persistently.
No external dependencies — uses Python's built-in sqlite3.
"""

from __future__ import annotations

import json
import sqlite3
import time
from pathlib import Path
from typing import Any

DB_PATH = Path(__file__).resolve().parent / "mesh.db"

_conn: sqlite3.Connection | None = None


def get_conn() -> sqlite3.Connection:
    global _conn
    if _conn is None:
        _conn = sqlite3.connect(str(DB_PATH), check_same_thread=False)
        _conn.row_factory = sqlite3.Row
        _conn.execute("PRAGMA journal_mode=WAL")
        _conn.execute("PRAGMA foreign_keys=ON")
        _init_schema(_conn)
    return _conn


def _init_schema(conn: sqlite3.Connection) -> None:
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ts REAL NOT NULL,
            from_id TEXT NOT NULL,
            from_name TEXT,
            to_id TEXT,
            channel INTEGER DEFAULT 0,
            channel_name TEXT,
            portnum TEXT,
            text TEXT,
            is_alert INTEGER DEFAULT 0,
            snr REAL,
            rssi REAL,
            hop_limit INTEGER,
            raw JSON,
            created_at REAL NOT NULL
        );

        CREATE INDEX IF NOT EXISTS idx_messages_ts ON messages(ts);
        CREATE INDEX IF NOT EXISTS idx_messages_from ON messages(from_id);
        CREATE INDEX IF NOT EXISTS idx_messages_alert ON messages(is_alert) WHERE is_alert = 1;

        CREATE TABLE IF NOT EXISTS nodes (
            id TEXT PRIMARY KEY,
            long_name TEXT,
            short_name TEXT,
            hw_model TEXT,
            battery INTEGER,
            voltage REAL,
            last_heard REAL,
            snr REAL,
            raw JSON,
            updated_at REAL NOT NULL
        );

        CREATE TABLE IF NOT EXISTS config (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL,
            updated_at REAL NOT NULL
        );
    """)
    conn.commit()


# ---------------------------------------------------------------------------
# Messages
# ---------------------------------------------------------------------------


def save_message(msg: dict) -> int:
    conn = get_conn()
    cur = conn.execute(
        """INSERT INTO messages (ts, from_id, from_name, to_id, channel, channel_name,
           portnum, text, is_alert, snr, rssi, hop_limit, raw, created_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            msg.get("ts", time.time()),
            msg.get("from", ""),
            msg.get("fromName"),
            msg.get("to"),
            msg.get("channel", 0),
            msg.get("channelName"),
            msg.get("portnum"),
            msg.get("text"),
            1 if msg.get("isAlert") else 0,
            msg.get("snr"),
            msg.get("rssi"),
            msg.get("hopLimit"),
            json.dumps(msg.get("raw")) if msg.get("raw") else None,
            time.time(),
        ),
    )
    conn.commit()
    return cur.lastrowid  # type: ignore


def get_messages(
    limit: int = 100,
    offset: int = 0,
    text_only: bool = False,
    alerts_only: bool = False,
    from_id: str | None = None,
) -> list[dict]:
    conn = get_conn()
    conditions = []
    params: list[Any] = []

    if text_only:
        conditions.append("text IS NOT NULL")
    if alerts_only:
        conditions.append("is_alert = 1")
    if from_id:
        conditions.append("from_id = ?")
        params.append(from_id)

    where = f"WHERE {' AND '.join(conditions)}" if conditions else ""
    params.extend([limit, offset])

    rows = conn.execute(
        f"SELECT * FROM messages {where} ORDER BY ts DESC LIMIT ? OFFSET ?", params
    ).fetchall()

    return [_row_to_msg(r) for r in reversed(rows)]


def get_message_count() -> int:
    conn = get_conn()
    return conn.execute("SELECT COUNT(*) FROM messages").fetchone()[0]


def _row_to_msg(row: sqlite3.Row) -> dict:
    return {
        "id": row["id"],
        "type": "alert" if row["is_alert"] else "message",
        "ts": row["ts"],
        "from": row["from_id"],
        "fromName": row["from_name"],
        "to": row["to_id"],
        "channel": row["channel"],
        "channelName": row["channel_name"],
        "portnum": row["portnum"],
        "text": row["text"],
        "isAlert": bool(row["is_alert"]),
        "snr": row["snr"],
        "rssi": row["rssi"],
        "hopLimit": row["hop_limit"],
        "raw": json.loads(row["raw"]) if row["raw"] else {},
    }


# ---------------------------------------------------------------------------
# Nodes
# ---------------------------------------------------------------------------


def upsert_node(node: dict) -> None:
    conn = get_conn()
    conn.execute(
        """INSERT INTO nodes (id, long_name, short_name, hw_model, battery, voltage,
           last_heard, raw, updated_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
           ON CONFLICT(id) DO UPDATE SET
             long_name=excluded.long_name,
             short_name=excluded.short_name,
             hw_model=excluded.hw_model,
             battery=COALESCE(excluded.battery, nodes.battery),
             voltage=COALESCE(excluded.voltage, nodes.voltage),
             last_heard=COALESCE(excluded.last_heard, nodes.last_heard),
             raw=excluded.raw,
             updated_at=excluded.updated_at""",
        (
            node["id"],
            node.get("longName"),
            node.get("shortName"),
            node.get("hwModel"),
            node.get("battery"),
            node.get("voltage"),
            node.get("lastHeard"),
            json.dumps(node) if node else None,
            time.time(),
        ),
    )
    conn.commit()


def get_nodes() -> list[dict]:
    conn = get_conn()
    rows = conn.execute("SELECT * FROM nodes ORDER BY updated_at DESC").fetchall()
    return [
        {
            "id": r["id"],
            "longName": r["long_name"],
            "shortName": r["short_name"],
            "hwModel": r["hw_model"],
            "battery": r["battery"],
            "voltage": r["voltage"],
            "lastHeard": r["last_heard"],
        }
        for r in rows
    ]


# ---------------------------------------------------------------------------
# Config (key-value store)
# ---------------------------------------------------------------------------


def set_config(key: str, value: str) -> None:
    conn = get_conn()
    conn.execute(
        "INSERT INTO config (key, value, updated_at) VALUES (?, ?, ?) "
        "ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated_at=excluded.updated_at",
        (key, value, time.time()),
    )
    conn.commit()


def get_config(key: str, default: str | None = None) -> str | None:
    conn = get_conn()
    row = conn.execute("SELECT value FROM config WHERE key = ?", (key,)).fetchone()
    return row["value"] if row else default
