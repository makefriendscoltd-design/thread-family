"""SQLite storage for accounts, translated posts, and state."""

import sqlite3
import json
from datetime import datetime
from pathlib import Path
from typing import Optional
import config


def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(str(config.DB_PATH))
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """Initialize the database schema."""
    with get_conn() as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS monitored_accounts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                display_name TEXT,
                profile_url TEXT NOT NULL,
                last_tweet_id TEXT,
                last_checked_at TEXT,
                added_at TEXT NOT NULL,
                is_active INTEGER DEFAULT 1
            );

            CREATE TABLE IF NOT EXISTS translations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                tweet_id TEXT NOT NULL,
                author_username TEXT,
                author_display_name TEXT,
                original_text TEXT NOT NULL,
                translated_text TEXT NOT NULL,
                thread_position INTEGER DEFAULT 1,
                thread_total INTEGER DEFAULT 1,
                is_thread INTEGER DEFAULT 0,
                tweet_url TEXT,
                media_paths TEXT,
                created_at TEXT,
                translated_at TEXT NOT NULL,
                source TEXT DEFAULT 'manual'
            );

            CREATE TABLE IF NOT EXISTS media_downloads (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                tweet_id TEXT NOT NULL,
                media_url TEXT NOT NULL,
                local_path TEXT,
                media_type TEXT,
                downloaded_at TEXT NOT NULL,
                status TEXT DEFAULT 'pending'
            );
        """)


def add_monitored_account(username: str, profile_url: str, display_name: str = "") -> bool:
    try:
        with get_conn() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO monitored_accounts (username, display_name, profile_url, added_at) VALUES (?, ?, ?, ?)",
                (username.lower().lstrip("@"), display_name, profile_url, datetime.now().isoformat())
            )
        return True
    except Exception:
        return False


def remove_monitored_account(username: str) -> bool:
    with get_conn() as conn:
        cur = conn.execute(
            "UPDATE monitored_accounts SET is_active = 0 WHERE username = ?",
            (username.lower().lstrip("@"),)
        )
        return cur.rowcount > 0


def get_monitored_accounts() -> list[dict]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM monitored_accounts WHERE is_active = 1 ORDER BY added_at DESC"
        ).fetchall()
        return [dict(r) for r in rows]


def update_account_last_tweet(username: str, last_tweet_id: str):
    with get_conn() as conn:
        conn.execute(
            "UPDATE monitored_accounts SET last_tweet_id = ?, last_checked_at = ? WHERE username = ?",
            (last_tweet_id, datetime.now().isoformat(), username.lower())
        )


def save_translation(
    tweet_id: str,
    author_username: str,
    author_display_name: str,
    original_text: str,
    translated_text: str,
    tweet_url: str = "",
    media_paths: list = None,
    created_at: str = "",
    thread_position: int = 1,
    thread_total: int = 1,
    source: str = "manual"
) -> int:
    with get_conn() as conn:
        cur = conn.execute(
            """INSERT INTO translations
               (tweet_id, author_username, author_display_name, original_text, translated_text,
                thread_position, thread_total, is_thread, tweet_url, media_paths, created_at, translated_at, source)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                tweet_id, author_username, author_display_name,
                original_text, translated_text,
                thread_position, thread_total, 1 if thread_total > 1 else 0,
                tweet_url, json.dumps(media_paths or []),
                created_at, datetime.now().isoformat(), source
            )
        )
        return cur.lastrowid


def get_recent_translations(limit: int = 20) -> list[dict]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM translations ORDER BY translated_at DESC LIMIT ?",
            (limit,)
        ).fetchall()
        return [dict(r) for r in rows]


def is_tweet_translated(tweet_id: str) -> bool:
    with get_conn() as conn:
        row = conn.execute(
            "SELECT id FROM translations WHERE tweet_id = ?", (tweet_id,)
        ).fetchone()
        return row is not None


# Initialize DB on import
init_db()
