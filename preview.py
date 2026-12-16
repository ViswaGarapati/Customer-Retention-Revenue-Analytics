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
