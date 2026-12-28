"""Build and validate in staging, then replace each completed output."""
import csv
import json
import sqlite3
import tempfile
from pathlib import Path

from investigate import ROOT, SQL, diagnostics
from preview import growth_chart, tenure_chart
from simulate import populate
from validate import fixture, validate

OUTPUT = ROOT / "output"


def export_reports(db, stage, checks):
    from reports import supplemental
    queries = {
        view: f"SELECT * FROM {view} ORDER BY 1, 2, 3"
        for view in ("monthly_kpi", "collections", "cohorts", "first_churn_risk")
    }
    queries.update(diagnostics())
    data = {}
    for name, query in queries.items():
        result = db.execute(query)
        columns = [col[0] for col in result.description]
        rows = result.fetchall()
        with (stage / f"{name}.csv").open("w", encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(columns)
            writer.writerows(rows)
        # Keep one header per table in the offline file. Survival uses the full
        # observation period and belongs only in its dedicated export.
        if name != "first_churn_risk":
            data[name] = [columns, rows]

    settings = supplemental(db, stage, data, checks)
    (stage / "revenue_drivers.svg").write_text(
        growth_chart(data["growth_drivers"]), encoding="utf-8"
    )
    (stage / "tenure.svg").write_text(tenure_chart(data["tenure"]), encoding="utf-8")
    template = (ROOT / "dashboard.template.html").read_text(encoding="utf-8")
    for marker in ("__DATA__", "__SETTINGS__", "__DASHBOARD_JS__"):
        if template.count(marker) != 1:
            raise ValueError(f"Expected exactly one {marker} placeholder in the dashboard template")
    payload = json.dumps(data, separators=(",", ":"), allow_nan=False).replace("<", r"\u003c")
    (stage / "dashboard.html").write_text(
        template.replace("__DATA__", payload).replace("__SETTINGS__", json.dumps(settings))
        .replace("__DASHBOARD_JS__", (ROOT / "decisions.js").read_text(encoding="utf-8")), encoding="utf-8"
    )


def build():
    OUTPUT.mkdir(exist_ok=True)
    fixture(SQL)
    with tempfile.TemporaryDirectory(dir=OUTPUT) as tmp:
        stage = Path(tmp)
        db = sqlite3.connect(stage / "retention.sqlite")
        try:
            db.executescript((SQL / "01_sources.sql").read_text(encoding="utf-8"))
            populate(db)
            for filename in ("02_lifecycle.sql", "03_marts.sql"):
                db.executescript((SQL / filename).read_text(encoding="utf-8"))
            checks = validate(db)
            db.commit()
            export_reports(db, stage, checks)
        finally:
            db.close()
        for artifact in stage.iterdir():
            artifact.replace(OUTPUT / artifact.name)
    print(f"Built output/. Passed {checks} warehouse checks and the lifecycle fixture.")


if __name__ == "__main__":
    build()
