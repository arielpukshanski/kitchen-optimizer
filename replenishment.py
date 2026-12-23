"""Replenishment recommendation: what to buy, and how much, in the next weekly order.

The question it answers: how many units of each product should I order on Sunday?

1. Work out a TARGET stock level per product (several candidate sources, the
   highest-priority one that exists wins).
2. Position  = stock on the shelf + stock already on its way.
   Need      = max(target - position, 0)
3. Round the need to whole packages, using a low-package threshold (LPT):
   a partial package is rounded up only if the leftover is bigger than the threshold.
4. Orders are placed once a week, on Sunday.

Target sources, highest priority first:
   special event  >  trend-adjusted target  >  rate-of-sale target  >  initial target
"""
import math
from datetime import date, timedelta

import numpy as np
import pandas as pd

ORDER_WEEKDAY = 6          # Sunday (Monday = 0)
ORDER_CYCLE_DAYS = 7       # one order per week
LEAD_DAYS = 1              # days between ordering and the goods arriving
HORIZON_DAYS = ORDER_CYCLE_DAYS + LEAD_DAYS   # stock must last until the NEXT delivery
SOS_LOOKBACK_WEEKS = 12
RECENCY_DECAY = 0.85       # each older week counts 15% less
MIN_DAYS_FOR_OUTLIERS = 30
MIN_WEEKS_FOR_TREND = 8

# Package sizes are a property of how each product is sold (units per package)
DEFAULT_PACK_SIZES = {
    "Oat Milk": 6, "Coffee Capsules": 10, "Apples": 6, "Protein Bars": 12,
    "Soda Water": 6, "Avocado": 4, "Cereal": 3,
}


def next_order_date(today=None):
    """The next Sunday (today, if today is Sunday)."""
    today = today or date.today()
    return today + timedelta(days=(ORDER_WEEKDAY - today.weekday()) % 7)


def daily_series(orders, item, as_of, days):
    """Units consumed per calendar day for one product, zero-filled, ending at as_of."""
    idx = pd.date_range(end=pd.Timestamp(as_of), periods=days, freq="D")
    s = orders.loc[orders["item_name"] == item].groupby("date")["amount_ordered"].sum()
    return s.reindex(idx, fill_value=0).astype(float)


def remove_spikes(series):
    """Drop unusually high days with an Isolation Forest, when there is enough history."""
    if len(series) < MIN_DAYS_FOR_OUTLIERS or series.nunique() < 3:
        return series
    from sklearn.ensemble import IsolationForest
    flagged = IsolationForest(contamination=0.05, random_state=0).fit_predict(series.values.reshape(-1, 1)) == -1
    return series[~(flagged & (series.values > series.median()))]


def initial_target(series, z):
    """Baseline: average daily demand (spikes removed) over the horizon, plus safety stock."""
    clean = remove_spikes(series)
    rate = clean.mean()
    safety = z * clean.std(ddof=0) * math.sqrt(HORIZON_DAYS)
    return rate * HORIZON_DAYS + safety


def rate_of_sale_target(series, z):
    """How fast it sells: 12-week lookback, spikes smoothed, recent weeks weighted
    more, and divided by the days the item was actually available."""
    first_day = series[series > 0].index.min()
    if pd.isna(first_day):
        return None
    weeks = [series.iloc[i:i + 7] for i in range(0, len(series), 7)]
    totals, avail = [], []
    for w in weeks:
        available_days = int(((w.index >= first_day)).sum())
        totals.append(w.sum())
        avail.append(available_days)
    totals, avail = np.array(totals, float), np.array(avail, float)
    ok = avail > 0
    if not ok.any():
        return None
    # smooth spikes: cap weekly totals at 2 median-absolute-deviations above the median
    med = np.median(totals[ok])
    mad = np.median(np.abs(totals[ok] - med)) or 1.0
    totals = np.minimum(totals, med + 2 * 1.4826 * mad)
    rates = totals[ok] / avail[ok]                       # units per available day
    weights = RECENCY_DECAY ** np.arange(len(rates))[::-1]  # newest week = weight 1
    daily_rate = float(np.average(rates, weights=weights))
    safety = z * remove_spikes(series).std(ddof=0) * math.sqrt(HORIZON_DAYS)
    return daily_rate * HORIZON_DAYS + safety


def trend_adjusted_target(series, sos_target):
    """Nudge the rate-of-sale target up when demand is rising and down when it is fading
    (last 2 weeks vs the 4 weeks before). Needs enough history."""
    if sos_target is None or len(series) < MIN_WEEKS_FOR_TREND * 7:
        return None
    recent = series.iloc[-14:].mean()
    before = series.iloc[-56:-14].mean()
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


def build_recommendation(inventory, orders, events, in_transit, pack_sizes,
                         sensitivity=0.6, lpt_share=0.3, today=None):
    """One row per product, with the target, where it came from, and the order quantity."""
    today = today or date.today()
    order_day = next_order_date(today)
    arrival = order_day + timedelta(days=LEAD_DAYS)
    next_arrival = arrival + timedelta(days=ORDER_CYCLE_DAYS)
    z = 1.65 * sensitivity   # 0 = avoid overstock, 1 = avoid running out

    orders = orders.copy()
    orders["date"] = pd.to_datetime(orders["order_date"]).dt.normalize()
    as_of = orders["date"].max() if not orders.empty else pd.Timestamp(today)
    lookback_days = SOS_LOOKBACK_WEEKS * 7

    rows = []
    for _, inv in inventory.iterrows():
        item = inv["item_name"]
        series = daily_series(orders, item, as_of, lookback_days)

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
            ev = events[(events["Product"] == item)]
            for _, e in ev.iterrows():
                d = pd.to_datetime(e["Date"]).date() if pd.notna(e["Date"]) else None
                if d and arrival <= d < next_arrival and (e["Extra units"] or 0) > 0:
                    extra += int(e["Extra units"])
        if extra:
            target += extra
            source = f"Special event (+{extra})"

        target = max(target, 0)
        transit = int(in_transit.get(item, 0))
        position = int(inv["current_qty"]) + transit
        need = max(target - position, 0)
        pack = int(pack_sizes.get(item, 1))
        rows.append({
            "id": inv["id"], "Product": item, "Category": inv["category"],
            "Stock": int(inv["current_qty"]), "In transit": transit,
            "Target": round(target, 1), "Target source": source,
            "Need": round(need, 1), "Pack size": pack,
            "Order qty": round_to_packages(need, pack, lpt_share),
        })
    return pd.DataFrame(rows), order_day
