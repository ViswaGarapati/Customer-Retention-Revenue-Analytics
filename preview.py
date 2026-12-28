"""Render a GitHub-friendly chart from the same six-month SQL window as the dashboard."""
from datetime import date
from html import escape


def rupees(paise):
    whole, fraction = divmod(abs(paise), 100)
    prefix, last = divmod(whole, 1000)
    grouped = f"{last:03}" if prefix else str(last)
    while prefix:
        prefix, pair = divmod(prefix, 100)
        grouped = (f"{pair:02}" if prefix else str(pair)) + "," + grouped
    sign = "−" if paise < 0 else "+" if paise else ""
    return sign + "₹" + grouped + (f".{fraction:02}" if fraction else "")


def growth_chart(drivers):
    fields, values = drivers
    records = [dict(zip(fields, row)) for row in values]
    cutoff = max(row["month"] for row in records)
    months = sorted({row["month"] for row in records})[-6:]
    period = " – ".join(date.fromisoformat(m).strftime("%b %Y") for m in (months[0], cutoff))
    rows = [r for r in records if r["month"] == cutoff and r["net_change_6m"] is not None]
    rows.sort(key=lambda r: r["existing_delta_6m"])
    bars = (("net_change_6m", "#00735f"), ("existing_delta_6m", "#c67336"))
    amounts = [r[key] for r in rows for key, _ in bars]
    low, high = min([0, *amounts]), max([0, *amounts])
    scale = 452 / (high - low or 1)
    origin = 288 - low * scale
    height = 136 + 90 * len(rows)
    svg = [f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1040 {height}" width="1040" height="{height}" role="img" aria-labelledby="title desc">
<title id="title">Six-month MRR changes by channel, {period}</title>
<desc id="desc">Total change in monthly recurring revenue compared with the sum of changes from customers active at the start of each month. Months down counts declines in the latter.</desc>
<rect width="100%" height="100%" rx="16" fill="#f4f7f5"/>
<g font-family="Inter, DejaVu Sans, sans-serif" font-size="17" fill="#143531">
<text x="32" y="44" font-size="26" font-weight="bold">MRR change by acquisition channel</text>
<text x="1006" y="43" text-anchor="end" fill="#41625d">{period} · Simulated INR</text>
<rect x="33" y="72" width="14" height="14" rx="3" fill="{bars[0][1]}"/>
<text x="57" y="85">Total change</text>
<rect x="203" y="72" width="14" height="14" rx="3" fill="{bars[1][1]}"/>
<text x="227" y="85">Change from customers active at each month’s start</text>
<text x="939" y="85" text-anchor="middle" font-size="16" fill="#41625d">Months down¹</text>
<path d="M{origin:.1f} 102V{height - 33}" stroke="#96aaa5"/>"""]
    for i, row in enumerate(rows):
        y = 102 + 90 * i
        svg.append(f'<path d="M32 {y}H1008" stroke="#d5dfdb"/>')
        svg.append(f'<text x="32" y="{y+51}" font-weight="bold">{escape(row["channel"])}</text>')
        svg.append(f'<text x="939" y="{y+51}" text-anchor="middle">{row["declining_months_6m"]} of 6</text>')
        for j, (key, color) in enumerate(bars):
            amount = row[key]
            end = origin + amount * scale
            label_x, anchor = (end - 10, "end") if amount < 0 else (end + 10, "start")
            top = y + 20 + j * 29
            svg.append(f'<rect x="{min(origin, end):.1f}" y="{top}" width="{abs(amount)*scale:.1f}" height="19" rx="3" fill="{color}"/>')
            svg.append(f'<text x="{label_x:.1f}" y="{top+16}" text-anchor="{anchor}">{rupees(amount)}</text>')
    svg.append(f'<text x="32" y="{height-14}" font-size="14" fill="#41625d">¹ Months in which opening customers ended the month with less MRR.</text>')
    return "\n".join([*svg, "</g></svg>\n"])

def tenure_chart(dataset):
    """Chart paid-search tenure bands over the last six reporting months.

    Pool exits over opening customer-months within each band. The second
    column uses a common denominator across bands, total cancelled MRR.
    The monthly rate scale tops out at 10% and the loss share at 100%.
    """
    fields, rows = dataset
    data = [dict(zip(fields,r)) for r in rows]
    months = sorted({r["month"] for r in data})[-6:]
    paid = [r for r in data if r["month"] in months and r["channel"]=="Paid search"]
    total = sum(r["lost_mrr"] for r in paid)
    period = " – ".join(date.fromisoformat(m).strftime("%b %Y") for m in (months[0],months[-1]))
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 960 312" role="img" '
           'aria-label="Paid search churn and share of lost MRR by account age">',
           '<rect width="960" height="312" rx="16" fill="#f1f6f4"/>',
           '<g font-family="system-ui,sans-serif" fill="#123e39">',
           f'<text x="34" y="36" font-size="14" font-weight="600">PAID SEARCH    /    {period}</text>',
           '<text x="34" y="76" font-size="25" font-weight="700">Who cancels most often? Who accounts for the largest loss?</text>',
           '<g font-size="16" font-weight="600"><text x="34" y="116">Account age</text>'
           '<text x="232" y="116">Monthly churn</text><text x="590" y="116">Share of MRR cancelled</text></g>']
    for i,group in enumerate(("1-3","4-6","7+")):
        subset = [r for r in paid if r["tenure"]==group]
        n = sum(r["exposures"] for r in subset)
        rate = sum(r["cancellations"] for r in subset) / n if n else None
        share = sum(r["lost_mrr"] for r in subset) / total if total else None
        y = 155+i*44
        svg.append(f'<text x="34" y="{y}" font-size="17">{group.replace("-","–")} months</text>')
        for x,value,color,scale in ((232,rate,"#007961",.10),(590,share,"#b4562c",1)):
            width = 210 * min(1,(value or 0)/scale)
            text = f"{value:.2%}" if value is not None else "—"
            svg.append(f'<rect x="{x}" y="{y-14}" width="210" height="15" rx="3" fill="#d8e6e3"/>'
                       f'<rect x="{x}" y="{y-14}" width="{width:.2f}" height="15" rx="3" fill="{color}"/>'
                       f'<text x="{x+225}" y="{y}" font-size="17" font-weight="600">{text}</text>')
    svg.append('<text x="34" y="286" fill="#4c6968" font-size="14">Simulated subscriptions   ·   Monthly rate scale 0–10%   ·   Share of lost MRR scale 0–100%   ·   Age since signup</text></g></svg>')
    return "\n".join(svg)+"\n"
