"""Build the supplemental exports and the compact, offline dashboard payload."""
from collections import defaultdict
import csv
import json
from math import ceil

from economics import scenarios
from inference import comparisons, experiment, survival, wilson
from investigate import ROOT, SQL
from risk import run_risk


def write_table(stage, name, records):
    rows = list(records)
    if not rows:
        raise ValueError(f"Empty report: {name}")
    keys = list(rows[0])
    with (stage / f"{name}.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=keys)
        writer.writeheader()
        writer.writerows(rows)
    return [keys, [[r[k] for k in keys] for r in rows]]


def watch_groups(watch):
    """Summarize a risk-ranked watchlist for each population and channel.

    The overall queue takes the top tenth across all accounts. Each channel
    also gets its own cutoff, so combining channel queues can select different
    accounts from the overall queue.
    """
    groups = defaultdict(list)
    for row in watch:
        for key in ("All",row["channel"]):
            groups[row["population"],key].append(row)
    for (pop,ch), group in sorted(groups.items()):
        # Already sorted by probability within each population.
        top = group[:ceil(len(group)*.1)]
        yield dict(population=pop, channel=ch, active=len(group), reviewed=len(top),
                   closing_inr=sum(r["price_inr"] for r in group),
                   expected_losses=round(sum(r["probability"] for r in group), 2),
                   expected_loss_inr=round(sum(r["expected_loss_inr"] for r in group), 2),
                   top_loss_inr=round(sum(r["expected_loss_inr"] for r in top), 2))


def audit(db, data):
    """Independently reconcile tenure and receipts for every month and channel."""
    by_month = defaultdict(lambda: [0]*6)
    for mo,ch,_,n,opening,lost,value,down,up,net in data["tenure"][1]:
        if net != up-down-value or not 0 <= lost <= n:
            raise ValueError("Tenure movement mismatch")
        target = by_month[mo,ch]
        for i,v in enumerate([n,opening,lost,value,down,up]):
            target[i] += v
    receipts = defaultdict(int)
    for _,ch,_,mo,_,_,cash in data["cohort_cash"][1]:
        receipts[mo,ch] += cash
    for row in db.execute("""SELECT month,channel,starting_logos,opening,lost_logos,churn,
                             contraction,expansion,collected FROM bridge
                             JOIN collections USING(month,channel)"""):
        if list(row[2:8]) != by_month[row[:2]] or row[8] != receipts[row[:2]]:
            raise ValueError(f"Failed channel reconciliation for {row[:2]}")
    return len(receipts)


def supplemental(db, stage, data, checks):
    for filename in ("08_tenure","09_cohort_cash"):
        cur = db.execute((SQL / (filename+".sql")).read_text())
        fields = [col[0] for col in cur.description]
        name = filename[3:]
        data[name] = write_table(stage, name, (dict(zip(fields, row)) for row in cur))
    groups = audit(db, data)
    cutoff = db.execute("SELECT MAX(month) FROM calendar").fetchone()[0]
    settings = json.loads((ROOT/"settings.json").read_text())
    write_table(stage, "scenarios", scenarios(data["cohort_cash"][1], cutoff, settings))
    # Cumulative cash profiles only require the first twelve billing cycles.
    data["cohort_cash"][1] = [r for r in data["cohort_cash"][1] if r[2] < 12]
    risk = data["first_churn_risk"][1] if "first_churn_risk" in data else db.execute(
        "SELECT * FROM first_churn_risk ORDER BY channel, age").fetchall()
    for name, rows in [("survival",survival(risk)), ("comparisons",comparisons(db,risk)),
                       ("experiment",experiment(db))]:
        data[name] = write_table(stage, name, rows)
    intervals = []
    for mo,ch,n,early,later,continuous,back,active in data["first_exits"][1]:
        lo,hi = wilson(active,n)
        intervals.append(dict(month=mo, channel=ch, eligible=n, active=active,
                              retention=active/n, lower=lo, upper=hi))
    data["m6_intervals"] = write_table(stage,"m6_intervals",intervals)
    outputs = run_risk(db)
    outputs["risk_summary"] = list(watch_groups(outputs["watchlist"]))
    for name, records in outputs.items():
        data[name] = write_table(stage, name, records)
    # Full watchlist is in CSV. A channel's top 20 suffice for any top-20 view.
    seen = defaultdict(int)
    subset = []
    for r in data["watchlist"][1]:
        key = (r[0],r[3])
        seen[key] += 1
        if seen[key] <= 20:
            subset.append(r)
    data["watchlist"][1] = subset
    for row in outputs["risk_summary"]:
        if row["population"] == "Original" and row["channel"] == "All":
            n, mrr = db.execute("""SELECT SUM(ending_logos), SUM(closing)/100.0
                                      FROM bridge WHERE month=?""",(cutoff,)).fetchone()
            if (n,mrr) != (row["active"],row["closing_inr"]):
                raise ValueError("Watchlist and ledger differ")
    quality = {"cutoff":cutoff, "warehouse_checks_passed":checks, "fixture":"passed",
               "tenure_and_cash_groups_reconciled":groups,"original_watchlist":"reconciled",
               "rows":{name:db.execute("SELECT COUNT(*) FROM "+name).fetchone()[0]
                       for name in ("account","contract_event","customer_month","invoice","payment_attempt")}}
    (stage/"quality.json").write_text(json.dumps(quality,indent=2)+"\n")
    return settings
