"""Scenario calculations in INR. Only cash receipts come from the simulation."""
from collections import defaultdict
from itertools import product
from statistics import mean


def profile(rows, channel, cutoff, length=12):
    """Use exactly the same original customers at every age in a comparison."""
    by_age = defaultdict(dict)
    for signup, ch, age, month, count, _, cash in rows:
        if ch == channel and month <= cutoff and age < length:
            by_age[signup][age] = (count, cash)
    full = [x for x in by_age.values() if len(x) == length]
    n = sum(x[0][0] for x in full)
    if not n:
        return 0, []
    return n, [sum(x[age][1] for x in full) / (100 * n) for age in range(length)]


def price(cash, cac, margin, annual_discount, monthly_decay, forecast_months=60):
    """Value per-signup cash in INR, with the first billing cycle at time zero.

    Cycle 13 applies one month of decay to mean receipts from cycles 10–12.
    Payback uses only undiscounted receipts from the observed year. CLV also
    includes the discounted projection through the selected horizon.
    """
    if len(cash) != 12 or not 0 <= margin <= 1 or not 0 <= monthly_decay <= 1:
        raise ValueError("Expected twelve payments and rates between zero and one")
    if cac < 0 or annual_discount < 0 or forecast_months < 12:
        raise ValueError("Invalid cost, discount rate or horizon")
    discount = (1 + annual_discount) ** (-1 / 12)
    observed = sum(x * margin * discount ** i for i, x in enumerate(cash))
    tail = sum(mean(cash[-3:]) * (1-monthly_decay)**(i-11) * margin * discount**i
               for i in range(12, forecast_months))
    clv = observed + tail
    payback = next((i for i in range(1, 13) if margin * sum(cash[:i]) >= cac), None)
    return dict(cash_12_inr=sum(cash), assumed_cac_inr=cac,
                contribution_12_inr=sum(cash)*margin-cac, payback_cycles=payback,
                discounted_year1_inr=observed, discounted_tail_inr=tail,
                clv_inr=clv, clv_cac=clv/cac if cac else None, npv_inr=clv-cac)


def scenarios(rows, cutoff, assumptions):
    terms = assumptions.copy()
    costs = terms.pop("cac_inr")
    for channel, cac in costs.items():
        count, cash = profile(rows, channel, cutoff)
        if not count:
            continue
        for margin, decay, multiplier in product(
                sorted({0.55, 0.85, terms["margin"]}),
                sorted({0.03, 0.08, terms["monthly_decay"]}), (0.75, 1., 1.25)):
            inputs = dict(terms, margin=margin, monthly_decay=decay)
            results = price(cash, cac * multiplier, **inputs)
            yield dict(cutoff=cutoff, channel=channel, signups=count,
                       base=int(inputs == terms and multiplier == 1), **inputs,
                       **{k: round(v, 4) if v is not None else None for k,v in results.items()})
