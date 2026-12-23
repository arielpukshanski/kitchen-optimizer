import streamlit as st
import pandas as pd
import datetime
import os

from replenishment import (DEFAULT_PACK_SIZES, LEAD_DAYS, build_recommendation,
                           next_order_date)

def show_orders_page(run_query):
    # --- 1. DATABASE SETUP ---
    run_query('''
        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            item_id INTEGER,
            amount_ordered INTEGER,
            order_date TEXT,
            FOREIGN KEY (item_id) REFERENCES inventory (id)
        )
    ''', is_select=False)

    # --- BRANDED HEADER ---
    col_l, col_t = st.columns([1, 6])
    with col_l:
        if os.path.exists("logo.png"):
            st.image("logo.png", width=70)
    with col_t:
        st.title("Refrige Smart Orders 🛒")
    
    # --- 2. RECOMMENDATIONS (The "Future") ---
    inv_df = run_query("SELECT * FROM inventory")
    hist_df = run_query("SELECT i.item_name, o.amount_ordered, o.order_date FROM orders o JOIN inventory i ON o.item_id = i.id")

    if not inv_df.empty:
        st.subheader("🔮 Next Order Recommendation")
        order_day = next_order_date()
        days_left = (order_day - datetime.date.today()).days
        st.caption(f"Orders are placed once a week, on **Sunday**. Next order: "
                   f"**{order_day.strftime('%A, %d %b %Y')}** "
                   f"({'today' if days_left == 0 else f'in {days_left} days'}).")

        s1, s2 = st.columns(2)
        sensitivity = s1.slider("Shortage vs surplus", 0.0, 1.0, 0.6, 0.05,
                                help="Left: avoid overstocking. Right: avoid running out. "
                                     "Sets how much safety stock is added to each target.")
        lpt_share = s2.slider("Round-up threshold (share of a package)", 0.0, 1.0, 0.3, 0.05,
                              help="A partial package is rounded up only if the leftover "
                                   "is bigger than this share of the package.")

        # Special events: extra demand the history can't know about (hosting, birthdays...)
        if "events_base" not in st.session_state:
            example_day = order_day + datetime.timedelta(days=LEAD_DAYS + 3)
            st.session_state["events_base"] = pd.DataFrame(
                [{"Date": example_day, "Event": "Friends over", "Product": "Soda Water", "Extra units": 24}])
        with st.expander("🎉 Special events (hosting friends, birthdays...)"):
            st.caption("Add extra units for events that fall inside the coming order cycle. "
                       "They override the statistical target.")
            events = st.data_editor(
                st.session_state["events_base"], num_rows="dynamic", hide_index=True, key="events_editor",
                width="stretch",
                column_config={
                    "Date": st.column_config.DateColumn("Date"),
                    "Product": st.column_config.SelectboxColumn("Product", options=sorted(inv_df["item_name"])),
                    "Extra units": st.column_config.NumberColumn("Extra units", min_value=0, step=1),
                })

        # Assumptions: what is already on its way, and how each product is packaged
        assumptions_base = pd.DataFrame({
            "Product": inv_df["item_name"],
            "In transit": 0,
            "Pack size": [DEFAULT_PACK_SIZES.get(n, 1) for n in inv_df["item_name"]],
        })
        with st.expander("📦 Packaging and in-transit stock"):
            assumptions = st.data_editor(assumptions_base, hide_index=True, key="assumptions_editor",
                                         width="stretch", disabled=["Product"],
                                         column_config={"In transit": st.column_config.NumberColumn(min_value=0, step=1),
                                                        "Pack size": st.column_config.NumberColumn(min_value=1, step=1)})
        in_transit = dict(zip(assumptions["Product"], assumptions["In transit"].fillna(0).astype(int)))
        pack_sizes = dict(zip(assumptions["Product"], assumptions["Pack size"].fillna(1).astype(int)))

        rec, order_day = build_recommendation(inv_df, hist_df, events, in_transit, pack_sizes,
                                              sensitivity=sensitivity, lpt_share=lpt_share)
        to_order = rec[rec["Order qty"] > 0].copy()

        m1, m2 = st.columns(2)
        m1.metric("Products to order", len(to_order))
        m2.metric("Total units", int(to_order["Order qty"].sum()))

        st.dataframe(rec.drop(columns=["id", "Category"]).sort_values("Order qty", ascending=False),
                     width="stretch", hide_index=True)

        if not to_order.empty:
            if st.button("Confirm & Log Order", type="primary"):
                batch_time = datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                for _, row in to_order.iterrows():
                    # 1. Log the order in the 'orders' table
                    run_query("INSERT INTO orders (item_id, amount_ordered, order_date) VALUES (?, ?, ?)",
                              (int(row['id']), int(row['Order qty']), batch_time), is_select=False)
                    # 2. Update inventory (new qty = old qty + ordered amount)
                    run_query("UPDATE inventory SET current_qty = ? WHERE id = ?",
                              (int(row['Stock'] + row['Order qty']), int(row['id'])), is_select=False)
                st.success("Order logged and Inventory updated automatically!")
                st.rerun()
        else:
            st.success("✅ Everything is covered until the following order. Nothing to buy.")

        with st.expander("How the recommendation is calculated"):
            st.markdown(
                "**1. Target stock per product.** The highest-priority source that exists wins: "
                "*special event* → *trend-adjusted* → *rate of sale* → *initial (history)*.\n"
                "- *Initial:* average daily demand over history, with demand spikes removed by an "
                "Isolation Forest, times the days the stock must last (order cycle + delivery lead time), "
                "plus safety stock set by the shortage-vs-surplus slider.\n"
                "- *Rate of sale:* 12-week lookback, spikes smoothed, recent weeks weighted more, "
                "divided by the days the product was actually available.\n"
                "- *Trend-adjusted:* the rate-of-sale target nudged up or down (within -20% / +30%) "
                "by recent demand vs the weeks before.\n"
                "- *Special event:* extra units added when an event falls inside the coming cycle.\n\n"
                "**2. Need** = max(target - (stock + in transit), 0).\n\n"
                "**3. Round to whole packages.** A partial package is rounded up only when the "
                "leftover is bigger than the round-up threshold.\n\n"
                "**4. Weekly rhythm.** Orders are placed on Sunday and arrive the next day.")
    else:
        st.info("Your inventory is empty. Go to the **Inventory** tab to add products first.")

    st.markdown("---")
    
    # --- 3. ORDER HISTORY (The "Past") ---
    st.subheader("📜 Past Orders Summary")
    
    # Query to get grouped orders (One row per unique timestamp)
    summary_query = '''
        SELECT order_date, COUNT(item_id) as unique_items, SUM(amount_ordered) as total_units
        FROM orders 
        GROUP BY order_date 
        ORDER BY order_date DESC
    '''
    summary_df = run_query(summary_query)
    
    if not summary_df.empty:
        # User selects a date from history
        selected_order_date = st.selectbox("View details for a specific date:", summary_df['order_date'].tolist())
        
        # Display summary metrics for that specific batch
        batch_summary = summary_df[summary_df['order_date'] == selected_order_date]
        c1, c2 = st.columns(2)
        c1.metric("Items in Batch", batch_summary['unique_items'].values[0])
        c2.metric("Total Units", int(batch_summary['total_units'].values[0]))

        # Table: The Detail View (Filtered by selected order)
        st.markdown(f"### 🔍 Details for Order: {selected_order_date}")
        detail_query = f'''
            SELECT i.item_name, i.category, o.amount_ordered 
            FROM orders o 
            JOIN inventory i ON o.item_id = i.id 
            WHERE o.order_date = '{selected_order_date}'
        '''
        details_df = run_query(detail_query)
        st.table(details_df) 
        
    else:
        st.info("No past orders found.")