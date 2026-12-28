"""Descriptive uncertainty for the simulator and a prospective two-arm design."""
from math import ceil, exp, log, sqrt
from statistics import NormalDist

import numpy as np
from scipy.stats import chi2, chi2_contingency

NORMAL = NormalDist()
Z = NORMAL.inv_cdf(.975)


def wilson(k, n):
    if not n:
        return None, None
    centre = (k + Z**2/2)/(n + Z**2)
    half = Z*sqrt(k*(n-k)/n + Z**2/4)/(n + Z**2)
    return max(0, centre-half), min(1, centre+half)


def survival(rows):
    """Kaplan–Meier with Greenwood log-log intervals, grouped by channel."""
    accum = {}
    for ch, age, n, d in sorted(rows):
        s, g = accum.get(ch, (1., 0.))
        s *= 1 - d/n
        if n > d:
            g += d/(n*(n-d))
        accum[ch] = s, g
        lo = hi = s
        if 0 < s < 1:
            half = Z * sqrt(g) / abs(log(s))
            lo, hi = (exp(log(s)*exp(t)) for t in (half, -half))
        yield dict(channel=ch, age=age, at_risk=n, first_exits=d,
                   survival=s, lower=lo, upper=hi)


def log_rank(rows, a, b, horizon=6):
    """Two-group comparison of first cancellations with tied event times."""
    risk = {(ch, age): (n, d) for ch, age, n, d in rows}
    diff = var = 0.
    for age in range(1, horizon + 1):
        n1, d1 = risk.get((a, age), (0, 0))
        n2, d2 = risk.get((b, age), (0, 0))
        n, d = n1+n2, d1+d2
        if n > 1:
            diff += d1 - n1*d/n
            var += n1*n2*d*(n-d)/(n*n*(n-1))
    if not var:
        return None, None
    stat = diff**2/var
    return stat, float(chi2.sf(stat, 1))


def adjusted_m6(db):
    """Linear probability model with plan and signup-month indicators and HC1 SE."""
    rows = db.execute("""
      SELECT s.channel, s.joined, s.closing, e.closing>0
      FROM customer_month s JOIN customer_month e ON s.id=e.id AND e.age=6
      WHERE s.age=0 ORDER BY s.id""").fetchall()
    months = sorted({r[1] for r in rows})[1:]
    plans = sorted({r[2] for r in rows})[1:]
    x = np.array([[1, ch=="Paid search", ch=="Organic",
                   *[mo==m for m in months], *[price==p for p in plans]]
                  for ch, mo, price, y in rows], dtype=float)
    y = np.array([r[-1] for r in rows])
    n, k = x.shape
    beta, _, rank, _ = np.linalg.lstsq(x, y, rcond=None)
    if rank != k or n <= k:
        raise ValueError("M6 regression needs independent columns and residual degrees of freedom")
    bread = np.linalg.inv(x.T @ x)
    xe = x * (y - x @ beta)[:, None]
    cov = (n/(n-k)) * bread @ (xe.T @ xe) @ bread
    return float(beta[1]), float(sqrt(cov[1,1]))


def comparisons(db, risk):
    """Report M6 activity differences and tests of activity and first exits.

    The raw z-test pools the two rates under the equal-retention hypothesis.
    Its difference interval instead uses each channel's observed variance.
    Both signed estimates subtract partner retention from paid search.
    """
    counts = {ch:(active,n) for ch, active, n in db.execute(
        "SELECT channel, SUM(active), SUM(cohort_size) FROM cohorts WHERE age=6 GROUP BY channel")}
    a, b = "Paid search", "Partner"
    x,n = counts[a]
    y,m = counts[b]
    diff, p = x/n-y/m, (x+y)/(n+m)
    z = diff / sqrt(p*(1-p)*(1/n+1/m))
    raw_se = sqrt(x/n*(1-x/n)/n + y/m*(1-y/m)/m)
    beta, se = adjusted_m6(db)
    omnibus = chi2_contingency([[j, t-j] for j,t in counts.values()], correction=False)
    stat, prob = log_rank(risk,a,b)
    for label, estimate, error, score, pv in [
        ("M6 paid minus partner", diff, raw_se, z, 2*tail(z)),
        ("M6 adjusted paid minus partner", beta, se, beta/se, 2*tail(beta/se)),
        ("M6 all channels chi-square", None, None, float(omnibus.statistic),float(omnibus.pvalue)),
        ("First exit log-rank through M6", None, None, stat, prob)]:
        yield dict(comparison=label, difference=estimate,
                   lower=None if error is None else estimate-Z*error,
                   upper=None if error is None else estimate+Z*error,
                   statistic=score, p_value=pv)


def tail(z):
    from math import erfc
    return .5*erfc(abs(z)/sqrt(2))


def per_arm(p, lift, power=.80):
    """Normal approximation with equal allocation, two-sided alpha=.05."""
    q, mid = p+lift, p+lift/2
    if not 0 < p < q < 1 or not .5 < power < 1:
        raise ValueError("Invalid proportions or target power")
    return ceil(((Z*sqrt(2*mid*(1-mid)) +
                  NORMAL.inv_cdf(power)*sqrt(p*(1-p)+q*(1-q)))/lift)**2)


def experiment(db):
    p, = db.execute("""SELECT 1.0*SUM(active)/SUM(cohort_size)
                       FROM cohorts WHERE age=6 AND channel='Paid search'""").fetchone()
    volume, = db.execute("""SELECT COUNT(*)/6.0 FROM account WHERE channel='Paid search'
                            AND joined >= (SELECT date(MAX(month), '-5 months') FROM calendar)""").fetchone()
    for lift in (.03,.05,.08,.10):
        n = per_arm(p, lift)
        yield dict(baseline=p, lift=lift, per_arm=n, signups_per_month=volume,
                   recruitment_months=2*n/volume if volume else None,
                   months_to_m6=2*n/volume + 6 if volume else None)
