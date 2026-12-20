import streamlit as st
import plotly.express as px
import pandas as pd
import os

def show_brand_header():
    st.markdown("""
        <style>
        .main-header { font-size: 55px !important; font-weight: 800; color: #1E3A8A; text-align: center; margin-top: -50px; }
        .sub-header { font-size: 22px !important; color: #4B5563; text-align: center; }
        </style>
    """, unsafe_allow_html=True)

    _, cent_co, _ = st.columns(3)
    with cent_co:
        if os.path.exists("logo.png"):
            st.image("logo.png", width=220)

    st.markdown('<p class="main-header">Refrige</p>', unsafe_allow_html=True)
    st.markdown('<p class="sub-header">Smart AI Kitchen Management</p>', unsafe_allow_html=True)
    st.divider()

def show_insights_page(run_query):
    show_brand_header()
    # --- 1. DATABASE SAFETY CHECK ---
    # Ensure the orders table exists before we try to query it
    run_query('''
        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            item_id INTEGER,
            amount_ordered INTEGER,
            order_date TEXT,
            status TEXT DEFAULT 'Completed',
            FOREIGN KEY (item_id) REFERENCES inventory (id)
        )
    ''', is_select=False)

    st.title("Kitchen Insights & BI 📈")
    
    # --- 2. DATA RETRIEVAL ---
    # Fetch historical order data joined with inventory for category info
    query = '''
        SELECT i.item_name, i.category, o.amount_ordered, o.order_date 
        FROM orders o 
        JOIN inventory i ON o.item_id = i.id
    '''
    
    try:
        history_df = run_query(query)
    except Exception as e:
        # If the JOIN fails (e.g., inventory table doesn't exist yet)
        st.warning("Please set up your Inventory before viewing insights.")
        return

    # --- 3. DASHBOARD LOGIC ---
    if not history_df.empty:
        # Calculate high-level KPIs
        total_items = history_df['amount_ordered'].sum()
        # Grouping to find the most popular item
        popularity = history_df.groupby('item_name')['amount_ordered'].sum()
        most_popular = popularity.idxmax()
        
        # Display Metrics
        col_m1, col_m2, col_m3 = st.columns(3)
        col_m1.metric("Total Units Ordered", f"{int(total_items)} units")
        col_m2.metric("Top Product", most_popular)
        col_m3.metric("Order Transactions", len(history_df))

        st.divider()

        # --- VISUALIZATIONS ---
        col1, col2 = st.columns(2)
        
        with col1:
            st.subheader("Consumption by Category")
            fig_pie = px.pie(history_df, values='amount_ordered', names='category', hole=0.4,
                             color_discrete_sequence=px.colors.qualitative.Pastel)
            st.plotly_chart(fig_pie, use_container_width=True)
            
        with col2:
            st.subheader("Top Items Ranking")
            top_items = history_df.groupby('item_name')['amount_ordered'].sum().sort_values(ascending=False).reset_index()
            fig_bar = px.bar(top_items, x='item_name', y='amount_ordered', 
                             color='amount_ordered', color_continuous_scale='Blues')
            st.plotly_chart(fig_bar, use_container_width=True)

        st.divider()
        
        # --- TREND ANALYSIS ---
        st.subheader("Consumption Timeline")
        history_df['date'] = pd.to_datetime(history_df['order_date']).dt.date
        timeline = history_df.groupby('date')['amount_ordered'].sum().reset_index()
        
        fig_line = px.line(timeline, x='date', y='amount_ordered', 
                           markers=True, line_shape='spline')
        st.plotly_chart(fig_line, use_container_width=True)
            
        st.info("💡 **Refrige Insight:** You tend to order more on specific days. Use this to automate your delivery schedule.")
    else:
        # Beautiful "Empty State"
        st.empty()
        st.image("https://images.unsplash.com/photo-1551288049-bebda4e38f71?q=80&w=600", width=400)
        st.info("📊 **Waiting for Data...** Once you start placing orders in the **Orders** tab, your consumption charts will appear here automatically!")