import streamlit as st
import plotly.express as px
import pandas as pd

def show_brand_header():
    st.markdown("""
        <style>
        .block-container { padding-top: 1rem !important; }
        .main-header { font-size: 55px !important; font-weight: 800; color: #1E3A8A; text-align: center; margin: 0; }
        .sub-header { font-size: 22px !important; color: #4B5563; text-align: center; }
        </style>
    """, unsafe_allow_html=True)

    st.markdown('<p class="main-header">Refrige</p>', unsafe_allow_html=True)
    st.markdown('<p class="sub-header">Smart AI Kitchen Management</p>', unsafe_allow_html=True)
    st.divider()

def _pct(new, old):
    return None if not old else (new - old) / old * 100


def show_insights_page(run_query):
    show_brand_header()
    st.title("Kitchen Insights & BI 📈")

    # --- 1. DATA ---
    orders = run_query('''
        SELECT o.id, i.item_name, i.category, o.amount_ordered, o.order_date
        FROM orders o JOIN inventory i ON o.item_id = i.id
    ''')
    inventory = run_query("SELECT item_name, category, current_qty, min_threshold FROM inventory")

    if orders.empty:
        st.info("📊 **Waiting for Data...** Once you start placing orders in the **Orders** tab, "
                "your analysis will appear here automatically!")
        return

    orders["order_date"] = pd.to_datetime(orders["order_date"])
    orders["date"] = orders["order_date"].dt.normalize()

    # --- 2. FILTERS ---
    f1, f2, f3 = st.columns([2, 2, 2])
    min_d, max_d = orders["date"].min().date(), orders["date"].max().date()
    date_range = f1.date_input("Date range", (min_d, max_d), min_value=min_d, max_value=max_d)
    cats = f2.multiselect("Categories", sorted(orders["category"].dropna().unique()))
    items_pool = orders if not cats else orders[orders["category"].isin(cats)]
    items = f3.multiselect("Products", sorted(items_pool["item_name"].unique()))

    if isinstance(date_range, tuple) and len(date_range) == 2:
        start, end = pd.Timestamp(date_range[0]), pd.Timestamp(date_range[1])
    else:
        start, end = pd.Timestamp(min_d), pd.Timestamp(max_d)

    df = orders[(orders["date"] >= start) & (orders["date"] <= end)]
    if cats:
        df = df[df["category"].isin(cats)]
    if items:
        df = df[df["item_name"].isin(items)]

    if df.empty:
        st.warning("No orders match these filters.")
        return

    # previous period of the same length, for comparison
    span = (end - start) + pd.Timedelta(days=1)
    prev = orders[(orders["date"] >= start - span) & (orders["date"] < start)]
    if cats:
        prev = prev[prev["category"].isin(cats)]
    if items:
        prev = prev[prev["item_name"].isin(items)]

    # --- 3. KPIs ---
    units = int(df["amount_ordered"].sum())
    prev_units = int(prev["amount_ordered"].sum())
    delta = _pct(units, prev_units)
    by_item = df.groupby("item_name")["amount_ordered"].sum().sort_values(ascending=False)
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Units ordered", f"{units}",
              None if delta is None else f"{delta:+.0f}% vs previous period")
    k2.metric("Top product", by_item.index[0], f"{by_item.iloc[0] / units:.0%} of units", delta_color="off")
    k3.metric("Order transactions", len(df))
    k4.metric("Avg order size", f"{df['amount_ordered'].mean():.1f} units")

    # --- 4. AUTO INSIGHTS (computed from the filtered data) ---
    insights = []
    by_dow = df.groupby(df["order_date"].dt.day_name())["amount_ordered"].sum()
    insights.append(f"📅 **{by_dow.idxmax()}** is your busiest day ({by_dow.max() / units:.0%} of units).")
    weeks = df.set_index("order_date").groupby([pd.Grouper(freq="W"), "category"])["amount_ordered"].sum().unstack(fill_value=0)
    if len(weeks) >= 2:
        chg = (weeks.iloc[-1] - weeks.iloc[-2]).sort_values()
        if chg.iloc[-1] > 0:
            insights.append(f"📈 **{chg.index[-1]}** grew the most week over week ({chg.iloc[-1]:+.0f} units).")
        if chg.iloc[0] < 0:
            insights.append(f"📉 **{chg.index[0]}** dropped the most week over week ({chg.iloc[0]:+.0f} units).")

    # stock health: weekly demand vs. what is on the shelf
    days = max((df["date"].max() - df["date"].min()).days + 1, 7)
    weekly = (df.groupby("item_name")["amount_ordered"].sum() / days * 7).rename("weekly_demand")
    health = inventory.merge(weekly, left_on="item_name", right_index=True, how="left").fillna({"weekly_demand": 0})
    health["weeks_of_cover"] = health.apply(
        lambda r: r["current_qty"] / r["weekly_demand"] if r["weekly_demand"] > 0 else float("inf"), axis=1)
    at_risk = health[(health["weeks_of_cover"] < 1.5) | (health["current_qty"] <= health["min_threshold"])]
    if not at_risk.empty:
        names = ", ".join(at_risk.sort_values("weeks_of_cover")["item_name"].head(3))
        insights.append(f"⚠️ **Restock soon:** {names}.")
    st.info("\n\n".join(insights))

    # --- 5. ANALYSIS TABS ---
    t1, t2, t3, t4 = st.tabs(["📈 Trends", "🛒 Products", "🗓️ Patterns", "📦 Stock health"])

    with t1:
        weekly_cat = (df.set_index("order_date").groupby([pd.Grouper(freq="W"), "category"])["amount_ordered"]
                      .sum().reset_index().rename(columns={"order_date": "week"}))
        fig = px.bar(weekly_cat, x="week", y="amount_ordered", color="category",
                     labels={"amount_ordered": "Units", "week": "Week ending"},
                     color_discrete_sequence=px.colors.qualitative.Pastel)
        st.subheader("Weekly consumption by category")
        st.plotly_chart(fig, width="stretch")

        daily = df.groupby("date")["amount_ordered"].sum().reset_index()
        daily["7-day average"] = daily["amount_ordered"].rolling(7, min_periods=1).mean()
        fig2 = px.line(daily, x="date", y=["amount_ordered", "7-day average"], markers=True,
                       labels={"value": "Units", "date": "Date", "variable": ""})
        st.subheader("Daily consumption")
        st.plotly_chart(fig2, width="stretch")

    with t2:
        c1, c2 = st.columns(2)
        with c1:
            st.subheader("Top products")
            top = by_item.reset_index()
            st.plotly_chart(px.bar(top, x="amount_ordered", y="item_name", orientation="h",
                                   color="amount_ordered", color_continuous_scale="Blues",
                                   labels={"amount_ordered": "Units", "item_name": ""})
                            .update_layout(yaxis={"categoryorder": "total ascending"}, coloraxis_showscale=False),
                            width="stretch")
        with c2:
            st.subheader("Category mix")
            st.plotly_chart(px.pie(df, values="amount_ordered", names="category", hole=0.4,
                                   color_discrete_sequence=px.colors.qualitative.Pastel), width="stretch")
        st.subheader("Share of units (cumulative)")
        pareto = by_item.reset_index()
        pareto["cumulative share"] = pareto["amount_ordered"].cumsum() / units
        st.dataframe(pareto.rename(columns={"item_name": "Product", "amount_ordered": "Units"})
                     .style.format({"cumulative share": "{:.0%}"}), width="stretch", hide_index=True)

    with t3:
        order = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
        heat = (df.assign(day=df["order_date"].dt.day_name())
                .pivot_table(index="category", columns="day", values="amount_ordered", aggfunc="sum", fill_value=0)
                .reindex(columns=[d for d in order if d in set(df["order_date"].dt.day_name())]))
        st.subheader("When does each category get ordered?")
        st.plotly_chart(px.imshow(heat, text_auto=True, color_continuous_scale="Blues", aspect="auto",
                                  labels={"x": "", "y": "", "color": "Units"}), width="stretch")

    with t4:
        st.subheader("Weeks of cover per product")
        st.caption("Current stock divided by average weekly demand in the selected period. "
                   "Red = below 1.5 weeks or at/under the minimum threshold.")
        h = health.copy()
        h["status"] = h.apply(lambda r: "Restock" if (r["weeks_of_cover"] < 1.5 or r["current_qty"] <= r["min_threshold"]) else "OK", axis=1)
        h["cover"] = h["weeks_of_cover"].replace(float("inf"), 12).clip(upper=12)
        st.plotly_chart(px.bar(h.sort_values("cover"), x="cover", y="item_name", orientation="h", color="status",
                               color_discrete_map={"Restock": "#DC2626", "OK": "#1E3A8A"},
                               labels={"cover": "Weeks of cover (capped at 12)", "item_name": ""}),
                        width="stretch")
        st.dataframe(h[["item_name", "category", "current_qty", "min_threshold", "weekly_demand", "weeks_of_cover", "status"]]
                     .rename(columns=lambda c: c.replace("_", " ").title())
                     .style.format({"Weekly Demand": "{:.1f}", "Weeks Of Cover": "{:.1f}"}),
                     width="stretch", hide_index=True)
