"""Run seven read-only analyses against the checked-in SQLite database."""
from contextlib import closing
from pathlib import Path
import sqlite3

ROOT = Path(__file__).resolve().parent
SQL = ROOT / "sql"


def statements(script):
    """Read one complete statement at a time, preserving its heading comment.

    End each statement on its own line. SQLite checks completeness so a
    semicolon inside quoted text does not split a report into two queries.
    """
    pending = ""
    for line in script.splitlines(keepends=True):
        pending += line
        if sqlite3.complete_statement(pending):
            yield pending.strip()
            pending = ""
    if pending.strip():
        raise ValueError("Incomplete SQL statement")


def diagnostics():
    """These standalone queries also produce the dashboard's historical exports."""
    for name in ("05_growth_drivers", "06_first_exits"):
        query = (SQL / f"{name}.sql").read_text(encoding="utf-8").strip()
        yield name[3:], query.removesuffix(";")


def investigations():
    script = (SQL / "04_investigation.sql").read_text(encoding="utf-8")
    yield from statements(script)
    # Display the latest snapshot in rupees. Preserve all cutoffs and paise in CSVs.
    columns = {
        "growth_drivers": """month, channel, existing_delta / 100.0 AS existing_inr,
            added_mrr / 100.0 AS added_inr, net_change / 100.0 AS net_inr,
            ROUND(nrr_impact_bps, 2) AS impact_bps,
            existing_delta_6m / 100.0 AS existing_6m_inr,
            net_change_6m / 100.0 AS net_6m_inr, declining_months_6m""",
        "first_exits": """month, channel, eligible, early_exits, later_exits,
            uninterrupted, back_at_m6, active_m6,
            ROUND(100.0 * early_exits / eligible, 2) AS early_exit_pct""",
    }
    for name, query in diagnostics():
        yield f"""SELECT {columns[name]} FROM (
{query}
)
                  WHERE month = (SELECT MAX(month) FROM calendar) ORDER BY channel"""


def main():
    uri = (ROOT / "output" / "retention.sqlite").as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as db:
        for query in investigations():
            title = next(line for line in query.splitlines() if line.startswith("-- "))
            print(title[3:])
            result = db.execute(query)
            print(" | ".join(col[0] for col in result.description))
            for row in result:
                print(" | ".join("—" if v is None else str(v) for v in row))
            print()


if __name__ == "__main__":
    main()
