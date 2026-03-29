#!/usr/bin/env python3
"""
Migration: add evidence_source, source_url, source_date to policy_scores.

Run once after updating database.py with the new columns.

Usage:
    python3 scripts/migrate_add_enrichment_columns.py
"""

import sqlite3
import sys
from pathlib import Path

DB_PATH = Path("data/political_dashboard.db")


def column_exists(conn: sqlite3.Connection, table: str, column: str) -> bool:
    cursor = conn.execute(f"PRAGMA table_info({table})")
    return any(row[1] == column for row in cursor.fetchall())


def main() -> None:
    if not DB_PATH.exists():
        print(f"ERROR: {DB_PATH} not found. Run the seed script first.")
        sys.exit(1)

    conn = sqlite3.connect(DB_PATH)

    migrations = [
        (
            "issue_stance",
            "ALTER TABLE policy_scores ADD COLUMN issue_stance TEXT DEFAULT 'insufficient_evidence'",
        ),
        (
            "proposal_stance",
            "ALTER TABLE policy_scores ADD COLUMN proposal_stance TEXT DEFAULT 'insufficient_evidence'",
        ),
        (
            "evidence_source",
            "ALTER TABLE policy_scores ADD COLUMN evidence_source TEXT DEFAULT 'no_evidence'",
        ),
        (
            "source_url",
            "ALTER TABLE policy_scores ADD COLUMN source_url TEXT",
        ),
        (
            "source_date",
            "ALTER TABLE policy_scores ADD COLUMN source_date TEXT",
        ),
        (
            "evidence_items",
            "ALTER TABLE policy_scores ADD COLUMN evidence_items JSON DEFAULT '[]'",
        ),
        (
            "stance_details",
            "ALTER TABLE policy_scores ADD COLUMN stance_details JSON DEFAULT '{}'",
        ),
    ]

    applied = 0
    for col_name, sql in migrations:
        if column_exists(conn, "policy_scores", col_name):
            print(f"  Column '{col_name}' already exists — skipping")
        else:
            conn.execute(sql)
            print(f"  Added column '{col_name}'")
            applied += 1

    if applied > 0:
        conn.commit()
        print(f"\nMigration complete: {applied} column(s) added.")
    else:
        print("\nNo changes needed — schema already up to date.")

    conn.close()


if __name__ == "__main__":
    main()
