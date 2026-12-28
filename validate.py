"""Warehouse checks run on every build, including under python -O."""
from contextlib import closing
import sqlite3

from investigate import SQL, statements


def validate(db, sql_dir=SQL):
    """Each query returns violating keys. Stop on the first failure."""
    script = (sql_dir / "07_quality_checks.sql").read_text(encoding="utf-8")
    checks = list(statements(script))
    if not checks:
        raise ValueError("Missing warehouse checks")
    for query in checks:
        row = db.execute(query).fetchone()
        if row is not None:
            name = query.splitlines()[0].removeprefix("-- ")
            raise ValueError(f"Failed check: {name} {tuple(row)}")
    return len(checks)


def fixture(sql_dir):
    """Hand-calculated contract, with a failed renewal and a win-back."""
    with closing(sqlite3.connect(":memory:")) as db:
        db.executescript((sql_dir / "01_sources.sql").read_text(encoding="utf-8"))
        for i in range(6):
            db.execute("INSERT INTO calendar VALUES (?,?)", (f"2024-0{i+1}-01", i))
        db.execute("INSERT INTO account VALUES (1,'Organic','2024-01-01')")
        for i, amount in enumerate([100, 150, 120, 0, 0, 90], 1):
            month = f"2024-0{i}-01"
            if i != 5:
                db.execute("INSERT INTO contract_event VALUES (1,?,?)", (month, amount))
            if amount:
                db.execute("INSERT INTO invoice VALUES (?,1,?,?)", (i, month, amount))
                db.execute("INSERT INTO payment_attempt VALUES (?,1,?)", (i, 0 if i == 2 else amount))
                if i == 2:
                    db.execute("INSERT INTO payment_attempt VALUES (?,2,150)", (i,))
        for name in ("02_lifecycle.sql", "03_marts.sql"):
            db.executescript((sql_dir / name).read_text(encoding="utf-8"))
        validate(db, sql_dir)
        expected = {
            "SELECT movement FROM customer_month ORDER BY month": [
                ("new",), ("expansion",), ("contraction",), ("churn",),
                ("inactive",), ("reactivation",),
            ],
            "SELECT nrr,grr FROM monthly_kpi WHERE month='2024-02-01'": [(1.5, 1)],
            "SELECT opening,new_mrr,winback,closing FROM bridge WHERE month='2024-06-01'": [
                (0, 0, 90, 90)
            ],
            "SELECT billed,collected,recovered FROM collections WHERE failed=1": [(150, 150, 1)],
            "SELECT max(age),sum(first_churns) FROM first_churn_risk": [(3, 1)],
        }
        for query, rows in expected.items():
            if db.execute(query).fetchall() != rows:
                raise ValueError(f"Lifecycle fixture failed: {query}")
