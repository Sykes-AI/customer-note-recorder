#!/usr/bin/env python3
"""
View Customer Notes
===================
Prints saved notes from the SQLite database in a readable format.

Usage:
    python view_notes.py                        # all notes (newest first)
    python view_notes.py --date 2026-04-09      # notes on a specific date
    python view_notes.py --customer John        # filter by customer name
    python view_notes.py --last 10              # most recent N notes
    python view_notes.py --detail 42            # full detail for note ID 42
    python view_notes.py --search "refund"      # search transcript text
"""

import argparse
import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).parent / "notes.db"
DIVIDER = "─" * 74


def get_notes(date_filter=None, customer_filter=None, last_n=None, search=None):
    if not DB_PATH.exists():
        print("  No notes database found. Run recorder.py first to create some notes.")
        return []

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row

    query  = "SELECT * FROM notes WHERE 1=1"
    params = []

    if date_filter:
        query += " AND DATE(timestamp) = ?"
        params.append(date_filter)

    if customer_filter:
        query += " AND customer_name LIKE ?"
        params.append(f"%{customer_filter}%")

    if search:
        query += " AND raw_transcript LIKE ?"
        params.append(f"%{search}%")

    query += " ORDER BY timestamp DESC"

    if last_n:
        query += " LIMIT ?"
        params.append(last_n)

    rows = conn.execute(query, params).fetchall()
    conn.close()
    return rows


def print_table(rows):
    if not rows:
        print("\n  No notes found.\n")
        return

    print(f"\n{DIVIDER}")
    print(f"  {'ID':<5} {'Timestamp':<22} {'Customer':<18} {'Dur':>6}  Transcript preview")
    print(DIVIDER)

    for row in reversed(rows):   # show oldest-first so newest lands at bottom
        customer = row["customer_name"] or "—"
        preview  = row["raw_transcript"][:40].replace("\n", " ")
        if len(row["raw_transcript"]) > 40:
            preview += "..."
        dur_str = f"{row['duration_seconds']:.1f}s"
        print(f"  {row['id']:<5} {row['timestamp']:<22} {customer:<18} {dur_str:>6}  {preview}")

    print(DIVIDER)
    print(f"  {len(rows)} note(s)\n")


def print_detail(note_id: int):
    if not DB_PATH.exists():
        print("  No notes database found.")
        return

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    row = conn.execute("SELECT * FROM notes WHERE id = ?", (note_id,)).fetchone()
    conn.close()

    if not row:
        print(f"\n  Note #{note_id} not found.\n")
        return

    print(f"\n{DIVIDER}")
    print(f"  Note #{row['id']}")
    print(DIVIDER)
    print(f"  Timestamp  : {row['timestamp']}")
    print(f"  Duration   : {row['duration_seconds']}s")
    print(f"  Customer   : {row['customer_name'] or '—'}")
    print(f"  Audio file : {row['audio_file']}")
    print(DIVIDER)
    print()
    # Wrap transcript at 70 chars for readability
    text = row["raw_transcript"]
    words, line = [], ""
    for word in text.split():
        if len(line) + len(word) + 1 > 70:
            words.append("  " + line)
            line = word
        else:
            line = (line + " " + word).strip()
    if line:
        words.append("  " + line)
    print("\n".join(words))
    print(f"\n{DIVIDER}\n")


def print_stats():
    if not DB_PATH.exists():
        return

    conn = sqlite3.connect(DB_PATH)
    row = conn.execute("""
        SELECT
            COUNT(*)                          AS total,
            ROUND(SUM(duration_seconds), 1)   AS total_seconds,
            COUNT(DISTINCT DATE(timestamp))   AS days_with_notes,
            COUNT(DISTINCT customer_name)     AS unique_customers
        FROM notes
    """).fetchone()
    conn.close()

    if row and row[0]:
        print(f"\n  Database: {DB_PATH}")
        print(f"  {row[0]} total notes  |  {row[1]}s recorded  "
              f"|  {row[2]} days  |  {row[3]} customers\n")


def main():
    parser = argparse.ArgumentParser(
        description="View customer notes",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument("--date",     metavar="YYYY-MM-DD", help="Filter by date")
    parser.add_argument("--customer", metavar="NAME",       help="Filter by customer name")
    parser.add_argument("--last",     type=int, metavar="N", help="Show last N notes")
    parser.add_argument("--search",   metavar="TEXT",       help="Search transcript text")
    parser.add_argument("--detail",   type=int, metavar="ID", help="Full detail for note ID")
    parser.add_argument("--stats",    action="store_true",  help="Show database summary stats")
    args = parser.parse_args()

    if args.detail:
        print_detail(args.detail)
        return

    if args.stats:
        print_stats()
        return

    rows = get_notes(
        date_filter=args.date,
        customer_filter=args.customer,
        last_n=args.last,
        search=args.search,
    )
    print_table(rows)

    if not any([args.date, args.customer, args.last, args.search]):
        print_stats()


if __name__ == "__main__":
    main()
