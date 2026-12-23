import streamlit as st
import os

def show_inventory_page(run_query):
    # Initialize Table
    run_query("""
        CREATE TABLE IF NOT EXISTS inventory (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            item_name TEXT UNIQUE,
            category TEXT,
            min_threshold INTEGER,
            current_qty INTEGER DEFAULT 0
        )
    """, is_select=False)

    # Header with Logo
    col_l, col_t = st.columns([1, 6])
    with col_l:
        if os.path.exists("logo.png"): st.image("logo.png", width=70)
    with col_t: st.title("Refrige Inventory")

    # Add Product
    with st.expander("➕ Add New Item"):
        c1, c2, c3 = st.columns(3)
        with c1: name = st.text_input("Item Name")
        with c2: cat = st.selectbox("Category", ["Vegetables", "Fruit", "Dairy & Eggs", "Protein", "Pantry", "Frozen", "Household", "Other"])
        with c3: thresh = st.number_input("Min Level", min_value=1, value=5)
        
        if st.button("Save Item"):
            if name:
                run_query("INSERT OR IGNORE INTO inventory (item_name, category, min_threshold) VALUES (?, ?, ?)", 
                          (name, cat, thresh), is_select=False)
                st.rerun()

    # View & Update
    df = run_query("SELECT * FROM inventory")
    if not df.empty:
        st.subheader("Current Stock")
        st.dataframe(df, use_container_width=True, hide_index=True)
        
        st.write("---")
        st.subheader("Update Stock Level")
        u1, u2 = st.columns(2)
        with u1: item = st.selectbox("Select Item", df['item_name'].tolist())
        with u2: qty = st.number_input("New Quantity", min_value=0)
        if st.button("Update"):
            run_query("UPDATE inventory SET current_qty = ? WHERE item_name = ?", (qty, item), is_select=False)
            st.rerun()