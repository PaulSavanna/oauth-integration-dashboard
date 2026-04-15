from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from backend.config import Settings


@contextmanager
def db_session(settings: Settings) -> Iterator[sqlite3.Connection]:
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(settings.db_path, timeout=10)
    connection.row_factory = sqlite3.Row
    try:
        connection.execute("PRAGMA foreign_keys = ON;")
        connection.execute("PRAGMA journal_mode = WAL;")
        connection.execute("PRAGMA busy_timeout = 5000;")
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def initialize_database(settings: Settings) -> None:
    schema_path = Path(__file__).resolve().with_name("schema.sql")
    with db_session(settings) as connection:
        connection.executescript(schema_path.read_text(encoding="utf-8"))


def reset_database(settings: Settings) -> None:
    initialize_database(settings)
    with db_session(settings) as connection:
        connection.executescript(
            """
            DELETE FROM webhook_events;
            DELETE FROM sync_snapshots;
            DELETE FROM sync_logs;
            DELETE FROM integrations;
            DELETE FROM mock_tokens;
            DELETE FROM auth_codes;
            DELETE FROM oauth_states;
            DELETE FROM sqlite_sequence;
            """
        )
