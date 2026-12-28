"""Time-ordered next-renewal backtests. The second population is a separate simulation."""
from collections import defaultdict
from math import ceil, exp, log1p
from random import Random

import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

from investigate import SQL

SEED = 673
CHANNELS = {"Organic": .030, "Paid search": .048, "Partner": .019}


def behavioural_history(signups, months, seed=SEED):
    """New paths from the starting mix. Only current information drives the next renewal."""
    rng = Random(seed)
    tiers = [490, 1490, 3990]
    for start, uid, channel, _, price, *_ in signups:
        tier = tiers.index(price)
        fit = rng.gauss(0, .75)
        health = fit
        active = True
        last_days = None
        for age, month in enumerate(months[months.index(start):]):
            if not active:
                if rng.random() >= .021:
                    continue
                active, last_days = True, None
            previous = tier
            if last_days is not None:
                step = rng.random()
                tier = min(2, tier+1) if step < .037 else max(0, tier-1) if step > .98 else tier
            health = .68*health + .32*fit + rng.gauss(0, .68)
            days = min(28, max(0, round(13 + 5*health + rng.gauss(0, 2))))
            drop = 0 if last_days is None else max(0, last_days - days)
            tickets = sum(rng.random() < (.28 if days < 8 else .08) for _ in range(4))
            retry = int(rng.random() < (.085 if channel == "Paid search" else .045))
            unpaid = int(retry and rng.random() >= .68)
            # These coefficients are design choices. Fit is hidden from the models.
            hazard = CHANNELS[channel] * (1.45 if age < 3 else 1)
            odds = (hazard / (1-hazard)) * exp(
                -.95 - .13*(days-13) + .10*drop + .50*tickets + .90*unpaid
                + .36*(tier < previous) - .16*fit)
            exit_next = None if month == months[-1] else int(rng.random() < odds/(1+odds))
            yield (month, uid, channel, age, tiers[tier], int(tier < previous),
                   retry, unpaid, exit_next, days, drop, tickets)
            active = not exit_next
            last_days = days


def features(row, use_activity):
    """Use only information available at the end of the snapshot month.

    Skip the date, account ID and next-month exit label. The behaviour
    simulation can also supply active days, usage decline and ticket count.
    """
    _, _, channel, age, price, down, retry, unpaid, _, *extra = row
    # Channel and tenure are the only drivers of baseline cancellation risk.
    x = [channel == "Paid search", channel == "Partner", age < 3, log1p(age),
         price/1000, down, retry, unpaid]
    return x + extra if use_activity else x


def candidates():
    return {
        "Logistic": make_pipeline(StandardScaler(), LogisticRegression(max_iter=500)),
        "Forest": RandomForestClassifier(n_estimators=80, max_depth=8,
                    min_samples_leaf=45, random_state=SEED, n_jobs=1),
        "Boosting": HistGradientBoostingClassifier(max_iter=70, max_leaf_nodes=8,
                    min_samples_leaf=80, l2_regularization=4., learning_rate=.07,
                    early_stopping=False, random_state=SEED),
    }


def partition(month):
    # Snapshot is the end of month t. Outcome is assessed at t+1.
    if month <= "2025-11-01":
        return "train"
    if month <= "2026-04-01":
        return "validation"
    if month <= "2026-09-01":
        return "test"
    return "score"


def priority(months, scores):
    """Select the highest-risk 10% each month, using stable row order to break ties."""
    result = np.zeros(len(scores), dtype=bool)
    for month in np.unique(months):
        ix = np.flatnonzero(months == month)
        best = np.argsort(-scores[ix], kind="stable")[:ceil(.10*len(ix))]
        result[ix[best]] = True
    return result


def evaluate(months, y, p):
    chosen = priority(months, p)
    precision = y[chosen].mean()
    return dict(rows=len(y), exits=int(sum(y)), base_rate=float(y.mean()),
                roc_auc=float(roc_auc_score(y,p)), average_precision=float(average_precision_score(y,p)),
                brier=float(brier_score_loss(y,p)), precision_10=float(precision),
                recall_10=float(y[chosen].sum()/y.sum()), lift_10=float(precision/y.mean()))


def backtest(population, rows):
    rows = sorted(rows, key=lambda r:(r[0],r[1]))
    bins = defaultdict(list)
    for row in rows:
        bins[partition(row[0])].append(row)
        if (row[8] is None) != (partition(row[0]) == "score"):
            raise ValueError("Expected labels through September and one unlabelled October")
    report = []
    trained = {}
    for rich in ([False, True] if population == "Behaviour" else [False]):
        def arrays(split):
            subset = bins[split]
            return (np.array([features(r,rich) for r in subset], dtype=float),
                    np.array([r[8] for r in subset]), np.array([r[0] for r in subset]))
        train_x, train_y, _ = arrays("train")
        val_x, val_y, dates = arrays("validation")
        for name, model in candidates().items():
            label = f"{name} + activity" if rich else name
            trained[label] = model.fit(train_x,train_y)
            score = evaluate(dates, val_y, model.predict_proba(val_x)[:,1])
            report.append(dict(population=population, split="validation", model=label,
                               training_rows=len(train_y), **score))
    # Select on validation AP. Do not choose the algorithm from test results.
    winner = max(report, key=lambda r:r["average_precision"])["model"]
    rich = winner.endswith("+ activity")
    model = trained[winner]
    test_x, test_y, dates = arrays("test")
    p = model.predict_proba(test_x)[:,1]
    report.append(dict(population=population, split="test", model=winner,
                       training_rows=len(train_y), **evaluate(dates, test_y, p)))
    calibration = []
    for i, idx in enumerate(np.array_split(np.argsort(p), 10), 1):
        calibration.append(dict(population=population, decile=i, observations=len(idx),
                                forecast=float(p[idx].mean()), observed=float(test_y[idx].mean())))
    # Freeze exactly the evaluated model for the final illustrative watchlist.
    scores = model.predict_proba(arrays("score")[0])[:,1]
    watch = []
    for index in np.argsort(-scores, kind="stable"):
        month, uid, ch, age, price, _, retry, unpaid, _, *extra = bins["score"][index]
        watch.append(dict(population=population, month=month, account_id=int(uid),
                          channel=ch, age=int(age), price_inr=int(price),
                          retry=int(retry), unpaid=int(unpaid),
                          active_days=extra[0] if extra else None,
                          tickets=extra[2] if extra else None,
                          probability=round(float(scores[index]), 8),
                          expected_loss_inr=round(price*float(scores[index]), 2)))
    return report, watch, calibration


def run_risk(db):
    original = db.execute((SQL / "11_risk_features.sql").read_text()).fetchall()
    months = [r[0] for r in db.execute("SELECT month FROM calendar ORDER BY month")]
    sandbox = behavioural_history([r for r in original if r[3] == 0], months)
    output = {"model_scores": [], "watchlist": [], "calibration": []}
    with threadpool_limits(limits=1):
        for label, rows in (("Original",original),("Behaviour",sandbox)):
            for key, records in zip(output, backtest(label, rows)):
                output[key].extend(records)
    return output
