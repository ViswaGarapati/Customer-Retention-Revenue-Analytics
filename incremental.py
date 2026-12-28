"""Append newly closed months to a separate reporting database, without replaying all history."""
import argparse
from contextlib import closing
from pathlib import Path
import sqlite3

from investigate import ROOT, SQL

SOURCE = ROOT / "output/retention.sqlite"


def refresh(dest, through, source=SOURCE):
    """Append closed months through the inclusive cutoff and return the count.

    Each month reads the preceding closing balance. The batch rolls back if a
    month fails its row check. Repeating the same cutoff returns zero. Replay
    into a fresh destination to include corrections to earlier months.
    """
    dest = Path(dest)
    if dest.resolve() == source.resolve():
        raise ValueError("Use a separate database")
    with closing(sqlite3.connect(dest.as_uri() if dest.is_absolute() else str(dest), uri=True)) as db:
        db.execute("ATTACH DATABASE ? AS src", (source.resolve().as_uri()+"?mode=ro",))
        if not db.execute("SELECT 1 FROM src.calendar WHERE month=?", (through,)).fetchone():
            raise ValueError("Choose a month from the source calendar, e.g. 2026-10-01")
        with db:
            db.execute("BEGIN")
            db.execute("""CREATE TABLE IF NOT EXISTS main.customer_month AS
                          SELECT * FROM src.customer_month WHERE 0""")
            db.execute("""CREATE UNIQUE INDEX IF NOT EXISTS main.month_id
                          ON customer_month(month,id)""")
            last = db.execute("SELECT MAX(month) FROM main.customer_month").fetchone()[0]
            if last and through < last:
                raise ValueError("This store already includes a later month")
            pending = db.execute("""SELECT month FROM src.calendar
                                    WHERE month > ? AND month <= ? ORDER BY month""",
                                 (last or "", through)).fetchall()
            query = (SQL / "13_append_month.sql").read_text()
            for (month,) in pending:
                db.execute(query, {"month": month})
                expected, actual = db.execute("""
                    SELECT (SELECT COUNT(*) FROM src.account WHERE joined<=:month),
                           (SELECT COUNT(*) FROM main.customer_month WHERE month=:month)""",
                    {"month":month}).fetchone()
                if actual != expected:
                    raise ValueError(f"Missing history for {month}")
            return len(pending)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("through", help="Last closed month, YYYY-MM-01")
    parser.add_argument("--dest", type=Path, default=ROOT/"history.local.sqlite")
    args = parser.parse_args()
    print(f"Appended {refresh(args.dest, args.through)} month(s) through {args.through}.")
