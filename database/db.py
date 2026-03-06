from __future__ import annotations

import json
import sqlite3
from contextlib import closing
from datetime import datetime
from pathlib import Path
from typing import Dict, List

DB_PATH = Path(__file__).resolve().parent / "consumer_gap_radar.db"



def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn



def _table_columns(conn: sqlite3.Connection, table: str) -> set[str]:
    cursor = conn.execute(f"PRAGMA table_info({table})")
    return {row["name"] for row in cursor.fetchall()}



def _ensure_column(conn: sqlite3.Connection, table: str, column: str, ddl_suffix: str) -> None:
    columns = _table_columns(conn, table)
    if column not in columns:
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {ddl_suffix}")



def init_db() -> None:
    with closing(get_connection()) as conn:
        cursor = conn.cursor()

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS analysis_runs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                category TEXT NOT NULL,
                created_at TEXT NOT NULL,
                analysis_engine TEXT NOT NULL,
                amazon_count INTEGER NOT NULL,
                reddit_count INTEGER NOT NULL,
                trend_points INTEGER NOT NULL,
                summary_json TEXT NOT NULL
            )
            """
        )

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS amazon_reviews (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                run_id INTEGER NOT NULL,
                asin TEXT,
                product_name TEXT,
                rating REAL,
                review_text TEXT,
                review_date TEXT,
                complaint_signals TEXT,
                source TEXT DEFAULT 'amazon',
                review_url TEXT DEFAULT '',
                FOREIGN KEY(run_id) REFERENCES analysis_runs(id)
            )
            """
        )

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS reddit_discussions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                run_id INTEGER NOT NULL,
                source TEXT,
                subreddit TEXT,
                score INTEGER,
                title TEXT,
                text TEXT,
                url TEXT,
                created_utc REAL,
                FOREIGN KEY(run_id) REFERENCES analysis_runs(id)
            )
            """
        )

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS trend_points (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                run_id INTEGER NOT NULL,
                date TEXT,
                value INTEGER,
                FOREIGN KEY(run_id) REFERENCES analysis_runs(id)
            )
            """
        )

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS opportunities (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                run_id INTEGER NOT NULL,
                title TEXT,
                score REAL,
                payload_json TEXT,
                FOREIGN KEY(run_id) REFERENCES analysis_runs(id)
            )
            """
        )

        _ensure_column(conn, "amazon_reviews", "source", "TEXT DEFAULT 'amazon'")
        _ensure_column(conn, "amazon_reviews", "review_url", "TEXT DEFAULT ''")

        conn.commit()



def save_analysis_run(
    category: str,
    analysis_engine: str,
    signal_summary: Dict,
    marketplace_reviews: List[Dict],
    reddit_discussions: List[Dict],
    trend_points: List[Dict],
    opportunities: List[Dict],
) -> int:
    created_at = datetime.utcnow().isoformat()

    with closing(get_connection()) as conn:
        cursor = conn.cursor()

        cursor.execute(
            """
            INSERT INTO analysis_runs (
                category, created_at, analysis_engine,
                amazon_count, reddit_count, trend_points, summary_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                category,
                created_at,
                analysis_engine,
                len(marketplace_reviews),
                len(reddit_discussions),
                len(trend_points),
                json.dumps(signal_summary),
            ),
        )

        run_id = cursor.lastrowid

        cursor.executemany(
            """
            INSERT INTO amazon_reviews (
                run_id, asin, product_name, rating, review_text, review_date, complaint_signals, source, review_url
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    run_id,
                    review.get("asin"),
                    review.get("product_name"),
                    review.get("rating"),
                    review.get("review_text"),
                    review.get("review_date"),
                    json.dumps(review.get("complaint_signals", [])),
                    review.get("source", "amazon"),
                    review.get("review_url") or review.get("product_url") or "",
                )
                for review in marketplace_reviews
            ],
        )

        cursor.executemany(
            """
            INSERT INTO reddit_discussions (
                run_id, source, subreddit, score, title, text, url, created_utc
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    run_id,
                    post.get("source"),
                    post.get("subreddit"),
                    post.get("score", 0),
                    post.get("title", ""),
                    post.get("text", ""),
                    post.get("url", ""),
                    post.get("created_utc"),
                )
                for post in reddit_discussions
            ],
        )

        cursor.executemany(
            """
            INSERT INTO trend_points (run_id, date, value)
            VALUES (?, ?, ?)
            """,
            [
                (
                    run_id,
                    point.get("date"),
                    point.get("value", 0),
                )
                for point in trend_points
            ],
        )

        cursor.executemany(
            """
            INSERT INTO opportunities (run_id, title, score, payload_json)
            VALUES (?, ?, ?, ?)
            """,
            [
                (
                    run_id,
                    item.get("opportunity_title", ""),
                    item.get("opportunity_score", 0),
                    json.dumps(item),
                )
                for item in opportunities
            ],
        )

        conn.commit()

    return run_id
