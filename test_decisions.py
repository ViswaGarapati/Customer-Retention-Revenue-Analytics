"""Cross-check decision metrics, inference, scoring dates and incremental history."""
import csv
import json
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from economics import price, profile
from inference import log_rank, per_arm, survival, wilson
from investigate import ROOT, SQL
from incremental import SOURCE, refresh
from risk import behavioural_history, features, partition


def records(name):
    with (ROOT / "output" / (name+".csv")).open(newline="") as f:
        return list(csv.DictReader(f))


class Decisions(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(SOURCE.as_uri()+"?mode=ro",uri=True)
        self.addCleanup(self.db.close)

    def query(self, name):
        return self.db.execute((SQL / (name+".sql")).read_text()).fetchall()

    def test_tenure_loss_uses_only_opening_accounts(self):
        data = [r for r in self.query("08_tenure") if r[0]>="2026-05-01" and r[1]=="Paid search"]
        self.assertEqual(sum(r[6] for r in data),26089000)
        self.assertEqual(sum(r[6] for r in data if r[2]=="7+"),15483000)
        self.assertEqual(sum(r[-1] for r in data),-14639000)
        self.assertEqual(sum(r[3] for r in data if r[2]=="1-3"),714)

    def test_cash_matches_individual_accounts(self):
        cash = self.query("09_cohort_cash")
        self.assertEqual(profile(cash,"Partner","2024-11-01"), (0,[]))
        customers = self.query("10_customers")
        terms = json.loads((ROOT/"settings.json").read_text())
        expected = [r for r in records("scenarios") if r["base"]=="1"]
        for row in expected:
            group = [c for c in customers if c[1]==row["channel"]]
            n,values = profile(cash,row["channel"],row["cutoff"])
            self.assertEqual(n,len(group))
            self.assertAlmostEqual(sum(c[3] for c in group)/n,sum(values))
            self.assertAlmostEqual(sum(c[-1] for c in group)/n,float(row["contribution_12_inr"]),3)
            self.assertEqual(terms["cac_inr"][row["channel"]], group[0][-2])

    def test_horizon_discount_and_no_payback(self):
        p = price([100]*12, 1000, .5, 0, 0)
        self.assertEqual(p["clv_inr"],3000)
        self.assertEqual(p["npv_inr"],2000)
        self.assertIsNone(p["payback_cycles"])
        self.assertIsNone(price([0]*12,0,.7,.12,.05)["clv_cac"])
        self.assertEqual(price([100]*12,300,1,0,1)["payback_cycles"],3)
        self.assertLess(price([100]*12,0,1,.12,.05)["clv_inr"],6000)

    def test_projection_starts_after_twelve_observed_cycles(self):
        cash = [0] * 9 + [100, 200, 300]
        year = price(cash, 650, 1, 0, .25, forecast_months=12)
        extra = price(cash, 650, 1, 0, .25, forecast_months=13)
        self.assertEqual(year["discounted_tail_inr"], 0)
        self.assertEqual(extra["discounted_tail_inr"], 150)
        self.assertEqual(extra["clv_inr"], 750)
        self.assertIsNone(extra["payback_cycles"])

    def test_only_mature_cohorts_and_no_survivor_bias(self):
        rows = [("A","X",0,"1",2,0,200),("A","X",1,"2",2,0,0),
                ("B","X",0,"2",500,0,100000)]
        self.assertEqual(profile(rows,"X","2",2),(2,[1,0]))

    def test_intervals_survival_and_power(self):
        self.assertEqual(wilson(0,0),(None,None))
        lo,hi = wilson(688,970)
        self.assertLess(lo,688/970)
        self.assertGreater(hi,688/970)
        rows = [("X",1,4,1),("X",2,2,1),("X",3,1,1)]
        out = list(survival(rows))
        self.assertEqual(out[1]["survival"],.375)
        self.assertEqual(out[2]["upper"],0.)
        self.assertEqual(log_rank(rows,"X","Y"),(None,None))
        self.assertEqual(per_arm(688/970,.05),1224)
        self.assertGreater(per_arm(.7,.03),per_arm(.7,.08))

    def test_next_month_and_future_is_unlabelled(self):
        rows = self.query("11_risk_features")
        self.assertEqual(len(rows),50811)
        self.assertEqual(sum(r[-1] is None for r in rows),2908)
        self.assertEqual(sum(r[-1] or 0 for r in rows),1635)
        self.assertTrue(all((partition(r[0])=="score") == (r[8] is None) for r in rows))
        self.assertEqual(partition("2025-12-01"),"validation")
        self.assertEqual(partition("2026-05-01"),"test")
        sample = rows[0]
        self.assertEqual(features(sample,False),features((*sample[:8],1-sample[8]),False))

    def test_sandbox_labels_and_visibility(self):
        starts = [("2024-01-01",x,"Organic",0,490,0,0,0,0) for x in range(100)]
        months = [f"2024-{m:02}-01" for m in range(1,10)]
        sim = list(behavioural_history(starts,months))
        keys = {(r[0],r[1]) for r in sim}
        for r in sim:
            if r[0] != months[-1]:
                self.assertEqual(r[8],int((months[r[3]+1],r[1]) not in keys))
            else:
                self.assertIsNone(r[8])

    def test_frozen_winners_and_calibration(self):
        for group in ("Original","Behaviour"):
            scores = [r for r in records("model_scores") if r["population"]==group]
            winner = max((r for r in scores if r["split"]=="validation"),
                         key=lambda r:float(r["average_precision"]))
            test, = [r for r in scores if r["split"]=="test"]
            self.assertEqual(test["model"],winner["model"])
            bins = [r for r in records("calibration") if r["population"]==group]
            self.assertEqual(sum(int(r["observations"]) for r in bins),int(test["rows"]))
            self.assertAlmostEqual(sum(float(r["observed"])*int(r["observations"]) for r in bins),
                                   int(test["exits"]))
            watch = [r for r in records("watchlist") if r["population"]==group]
            self.assertEqual(len(watch),len({r["account_id"] for r in watch}))
            self.assertTrue(all(0<=float(r["probability"])<=1 for r in watch))

    def test_incremental_is_idempotent_and_matches_all_rows(self):
        with tempfile.TemporaryDirectory() as folder:
            dest = Path(folder)/"report.sqlite"
            self.assertEqual(refresh(dest,"2026-09-01"),33)
            self.assertEqual(refresh(dest,"2026-10-01"),1)
            self.assertEqual(refresh(dest,"2026-10-01"),0)
            with self.assertRaises(ValueError):
                refresh(dest,"2026-09-01")
            with closing(sqlite3.connect(dest)) as stored:
                stmt = "SELECT * FROM customer_month ORDER BY id,month"
                self.assertEqual(stored.execute(stmt).fetchall(),self.db.execute(stmt).fetchall())
