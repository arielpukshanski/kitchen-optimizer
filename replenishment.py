"""Replenishment recommendation: what to buy, and how much, in the next weekly order.

The question it answers: how many units of each product should I order on Sunday?

1. Work out a TARGET stock level per product (several candidate sources, the
   highest-priority one that exists wins).
2. Need = max(target - stock on the shelf, 0)
3. Round the need to whole packages, using a low-package threshold (LPT):
   a partial package is rounded up only if the leftover is bigger than the threshold.
4. Orders are placed once a week, on Sunday.

Target sources, highest priority first:
   special event  >  trend-adjusted target  >  rate-of-sale target  >  initial target

Demand is measured per week, because that is how the basket is bought.
"""
import math
from datetime import date, timedelta

import numpy as np
import pandas as pd

ORDER_WEEKDAY = 6          # Sunday (Monday = 0)
ORDER_CYCLE_DAYS = 7       # one order per week
LEAD_DAYS = 1              # days between ordering and the goods arriving
HORIZON_DAYS = ORDER_CYCLE_DAYS + LEAD_DAYS   # stock must last until the NEXT delivery
HORIZON_WEEKS = HORIZON_DAYS / 7
SOS_LOOKBACK_WEEKS = 10
RECENCY_DECAY = 0.85       # each older week counts 15% less
MIN_WEEKS_FOR_OUTLIERS = 8
MIN_WEEKS_FOR_TREND = 8
STAPLE_SHARE = 0.8         # in at least 80% of the weekly orders = a staple

# Package sizes: units per package, when a product is sold in multi-packs (default 1)
DEFAULT_PACK_SIZES = {}


def next_order_date(today=None):
    """The next Sunday (today, if today is Sunday)."""
    today = today or date.today()
    return today + timedelta(days=(ORDER_WEEKDAY - today.weekday()) % 7)


def week_ending(dates):
    """The Sunday that closes the Monday-Sunday week of each date."""
    return dates + pd.to_timedelta((ORDER_WEEKDAY - dates.dt.weekday) % 7, unit="D")


def weekly_series(orders, item, weeks):
    """Units bought per week for one product, zero-filled across all weeks."""
    s = orders.loc[orders["item_name"] == item].groupby("week")["amount_ordered"].sum()
    return s.reindex(weeks, fill_value=0).astype(float)


def remove_spikes(series):
    """Drop unusually high weeks with an Isolation Forest, when there is enough history."""
    if len(series) < MIN_WEEKS_FOR_OUTLIERS or series.nunique() < 3:
        return series
    from sklearn.ensemble import IsolationForest
    flagged = IsolationForest(contamination=0.05, random_state=0).fit_predict(series.values.reshape(-1, 1)) == -1
    return series[~(flagged & (series.values > series.median()))]


def initial_target(series, z):
    """Baseline: average weekly demand (spikes removed) over the horizon, plus safety stock."""
    clean = remove_spikes(series)
    return clean.mean() * HORIZON_WEEKS + z * clean.std(ddof=0) * math.sqrt(HORIZON_WEEKS)


def rate_of_sale_target(series, z):
    """How fast it sells: 10-week lookback, spikes smoothed, recent weeks weighted
    more, and only counting the weeks since the product was first bought."""
    bought = series[series > 0]
    if bought.empty:
        return None
    window = series.iloc[-SOS_LOOKBACK_WEEKS:]
    window = window[window.index >= bought.index.min()]   # weeks the product was available
    if window.empty:
        return None
    # smooth spikes: cap weekly totals at 2 median-absolute-deviations above the median
    med = window.median()
    mad = (window - med).abs().median() or 1.0
    capped = window.clip(upper=med + 2 * 1.4826 * mad)
    weights = RECENCY_DECAY ** np.arange(len(capped))[::-1]   # newest week = weight 1
    weekly_rate = float(np.average(capped.values, weights=weights))
    safety = z * remove_spikes(series).std(ddof=0) * math.sqrt(HORIZON_WEEKS)
    return weekly_rate * HORIZON_WEEKS + safety


def trend_adjusted_target(series, sos_target):
    """Nudge the rate-of-sale target up when demand is rising and down when it is fading
    (last 2 weeks vs the 6 weeks before). Needs enough history."""
    if sos_target is None or len(series) < MIN_WEEKS_FOR_TREND:
        return None
    recent = series.iloc[-2:].mean()
    before = series.iloc[-8:-2].mean()
    if before <= 0:
        return None
    return sos_target * float(np.clip(recent / before, 0.8, 1.3))


def round_to_packages(need, pack, lpt_share):
    """Whole packages only. A leftover bigger than the threshold rounds up, else down."""
    pack = max(int(pack), 1)
    full = math.floor(need / pack)
    leftover = need - full * pack
    if leftover > lpt_share * pack:
        full += 1
    return int(full * pack)


def build_recommendation(inventory, orders, events, pack_sizes,
                         sensitivity=0.6, lpt_share=0.5, today=None):
    """One row per product, with the target, where it came from, and the order quantity."""
    today = today or date.today()
    order_day = next_order_date(today)
    arrival = order_day + timedelta(days=LEAD_DAYS)
    next_arrival = arrival + timedelta(days=ORDER_CYCLE_DAYS)
    z = 1.65 * sensitivity   # 0 = avoid overstock, 1 = avoid running out

    orders = orders.copy()
    orders["date"] = pd.to_datetime(orders["order_date"]).dt.normalize()
    orders["week"] = week_ending(orders["date"])
    weeks = pd.date_range(orders["week"].min(), orders["week"].max(), freq="7D")

    rows = []
    for _, inv in inventory.iterrows():
        item = inv["item_name"]
        series = weekly_series(orders, item, weeks)

        initial = initial_target(series, z) if series.sum() > 0 else None
        sos = rate_of_sale_target(series, z)
        adjusted = trend_adjusted_target(series, sos)

        # highest-priority candidate that exists
        if adjusted is not None:
            target, source = adjusted, "Trend-adjusted"
        elif sos is not None:
            target, source = sos, "Rate of sale"
        elif initial is not None:
            target, source = initial, "Initial (history)"
        else:
            target, source = float(inv["min_threshold"]), "Minimum level"

        # special events overlay: extra units for events inside the coming order cycle
        extra = 0
        if events is not None and not events.empty:
            for _, e in events[events["Product"] == item].iterrows():
                d = pd.to_datetime(e["Date"]).date() if pd.notna(e["Date"]) else None
                if d and arrival <= d < next_arrival and (e["Extra units"] or 0) > 0:
                    extra += int(e["Extra units"])
        if extra:
            target += extra
            source = f"Special event (+{extra})"

        target = max(target, 0)
        need = max(target - int(inv["current_qty"]), 0)
        pack = int(pack_sizes.get(item, 1))
        rows.append({
            "id": inv["id"], "Product": item, "Category": inv["category"],
            "In orders": float((series > 0).mean()),
            "Stock": int(inv["current_qty"]),
            "Target": round(target, 1), "Target source": source,
            "Need": round(need, 1), "Pack size": pack,
            "Order qty": round_to_packages(need, pack, lpt_share),
        })
    return pd.DataFrame(rows), order_day
