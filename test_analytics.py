"""Regression tests for censoring, attribution, billing and the published example."""
import csv
import sqlite3
import unittest

from investigate import ROOT, SQL, diagnostics, investigations
from validate import validate


class ContractTests(unittest.TestCase):
    def setUp(self):
        db = self.db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        db.row_factory = sqlite3.Row
        db.executescript((SQL / "01_sources.sql").read_text(encoding="utf-8"))
        months = [f"2024-{i:02}-01" for i in range(1, 9)]
        db.executemany("INSERT INTO calendar VALUES (?,?)", [(m, i) for i, m in enumerate(months)])
        # None is pre-signup. Zero is an observed month without an active contract.
        histories = [
            ("A", [100, 0, 100, 0, 0, 0, 100, 0]),       # two exits, back at M6
            ("A", [100, 100, 100, 0, 0, 0, 0, 100]),     # exit at M3, back too late
            ("A", [100, 100, 100, 100, 0, 0, 0, 0]),     # exit at M4
            ("A", [100, 100, 100, 100, 100, 100, 0, 0]), # exit at M6
            ("A", [100] * 7 + [0]),                       # exit after M6
            ("A", [None, 100, 0, 0, 0, 0, 0, 0]),        # reaches M6 in August
            ("B", [900] + [1000] * 7),
        ]
        for account, (channel, values) in enumerate(histories, 1):
            previous = None
            for month, amount in zip(months, values):
                if amount is None:
                    continue
                if previous is None:
                    db.execute("INSERT INTO account VALUES (?,?,?)", (account, channel, month))
                if amount != previous:
                    db.execute("INSERT INTO contract_event VALUES (?,?,?)", (account, month, amount))
                if amount:
                    invoice = db.execute("INSERT INTO invoice(account_id,month,amount) VALUES (?,?,?)",
                                         (account, month, amount)).lastrowid
                    db.execute("INSERT INTO payment_attempt VALUES (?,1,?)", (invoice, amount))
                previous = amount
        for name in ("02_lifecycle.sql", "03_marts.sql"):
            db.executescript((SQL / name).read_text(encoding="utf-8"))
        self.queries = dict(diagnostics())

    def report(self, name):
        return {(int(row["month"][5:7]), row["channel"]): row
                for row in self.db.execute(self.queries[name])}

    def test_first_exit_and_return_are_frozen_at_six_months(self):
        rows = self.report("first_exits")
        self.assertNotIn((6, "A"), rows)
        self.assertEqual(tuple(rows[7, "A"])[2:], (5, 2, 2, 1, 1, 2))
        self.assertEqual(tuple(rows[8, "A"])[2:], (6, 3, 2, 1, 1, 2))
        self.assertEqual(tuple(rows[8, "B"])[2:], (1, 0, 0, 1, 0, 1))

    def test_company_opening_weights_and_winbacks(self):
        rows = self.report("growth_drivers")
        self.assertIsNone(rows[1, "A"]["nrr_impact_bps"])
        self.assertAlmostEqual(rows[2, "A"]["nrr_impact_bps"], -10000 * 100 / 1400)
        self.assertAlmostEqual(rows[2, "B"]["nrr_impact_bps"], 10000 * 100 / 1400)
        self.assertEqual(rows[3, "A"]["added_mrr"], 100)
        self.assertEqual(rows[3, "A"]["existing_delta"], -100)
        self.assertEqual(rows[3, "A"]["net_change"], 0)

    def test_window_excludes_seventh_month_and_rejects_gaps(self):
        rows = self.report("growth_drivers")
        self.assertIsNone(rows[5, "A"]["existing_delta_6m"])
        self.assertEqual(rows[6, "B"]["net_change_6m"], 1000)
        self.assertEqual(rows[7, "B"]["net_change_6m"], 100)
        self.assertEqual(rows[8, "B"]["net_change_6m"], 0)
        self.db.execute("DELETE FROM customer_month WHERE channel='B' AND age=4")
        self.assertIsNone(self.report("growth_drivers")[8, "B"]["net_change_6m"])

    def test_billing_rejects_partial_charges_and_duplicate_attempts(self):
        validate(self.db)
        for bad in ("UPDATE payment_attempt SET collected=1 WHERE invoice_id=1",
                    "INSERT INTO payment_attempt VALUES (1,2,0)",
                    "DELETE FROM payment_attempt WHERE invoice_id=1"):
            with self.subTest(bad=bad), self.assertRaisesRegex(ValueError, "Retry integrity"):
                self.db.execute(bad)
                validate(self.db)
            self.db.rollback()

    def test_successful_retry_counts_the_invoice_once(self):
        self.db.execute("UPDATE payment_attempt SET collected=0 WHERE invoice_id=1")
        self.db.execute("INSERT INTO payment_attempt VALUES (1,2,100)")
        validate(self.db)
        row = self.db.execute("""
            SELECT invoices, billed, collected, failed, recovered, unpaid
            FROM collections WHERE month='2024-01-01' AND channel='A'
        """).fetchone()
        self.assertEqual(tuple(row), (5, 500, 500, 1, 1, 0))

    def test_no_failures_gives_null_recovery_rate(self):
        billing = list(investigations())[3]
        rows = self.db.execute(billing).fetchall()
        self.assertEqual(len(rows), 2)
        for row in rows:
            self.assertIsNone(row["recovery_pct"])
            self.assertEqual(row["recovered_inr"], 0)


class PublishedResults(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        uri = (ROOT / "output" / "retention.sqlite").as_uri() + "?mode=ro"
        cls.db = sqlite3.connect(uri, uri=True)
        cls.addClassCleanup(cls.db.close)
        cls.db.row_factory = sqlite3.Row

    def test_seven_reports_match_decision_brief(self):
        reports = [self.db.execute(q).fetchall() for q in investigations()]
        self.assertEqual(len(reports), 7)
        monthly, cohorts, survival, billing, endpoints, growth, exits = reports
        self.assertEqual(monthly[0]["closing_inr"], 4198420)
        self.assertEqual(monthly[0]["nrr_pct"], 99.30)
        self.assertEqual(cohorts[0]["channel"], "Partner")
        self.assertEqual(len(survival), 9)
        self.assertEqual(sum(r["recovered_inr"] for r in billing), 2502310)
        self.assertEqual(max(r["endpoint_nrr_pct"] for r in endpoints), 113.59)
        self.assertEqual(sum(r["existing_inr"] for r in growth), -28160)
        paid = next(r for r in exits if r["channel"] == "Paid search")
        self.assertEqual((paid["early_exits"], paid["eligible"]), (194, 970))

    def test_all_cutoffs_reconcile_to_independent_marts(self):
        queries = dict(diagnostics())
        for row in self.db.execute(queries["growth_drivers"]):
            self.assertEqual(row["net_change"], row["existing_delta"] + row["added_mrr"])
        counts = {}
        for row in self.db.execute("SELECT * FROM cohorts WHERE age=6"):
            counts[row["month"], row["channel"]] = (row["cohort_size"], row["active"])
        for row in self.db.execute(queries["first_exits"]):
            eligible = [v for (m, ch), v in counts.items() if m <= row["month"] and ch == row["channel"]]
            self.assertEqual(row["eligible"], sum(n for n, _ in eligible))
            self.assertEqual(row["active_m6"], sum(n for _, n in eligible))
            self.assertEqual(row["active_m6"], row["uninterrupted"] + row["back_at_m6"])
            self.assertEqual(row["eligible"], row["uninterrupted"] + row["early_exits"] + row["later_exits"])

    def test_diagnostic_csvs_match_sql(self):
        for name, query in diagnostics():
            with (ROOT / "output" / f"{name}.csv").open(encoding="utf-8", newline="") as stream:
                rows = list(csv.reader(stream))
            result = self.db.execute(query)
            self.assertEqual(rows[0], [column[0] for column in result.description])
            self.assertEqual(rows[1:], [["" if v is None else str(v) for v in row] for row in result])


if __name__ == "__main__":
    unittest.main()
