import streamlit as st
import pandas as pd
import datetime
import os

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
    
    if not inv_df.empty:
        st.subheader("🚀 AI Next Order Recommendations")
        
        # AI Logic: Offices get a bigger buffer (3x threshold) than private homes (1.5x)
        multiplier = 3 if st.session_state.get('user_type') == "Company / Office" else 1.5
        
        # Filter items where current stock is at or below the minimum threshold
        to_order = inv_df[inv_df['current_qty'] <= inv_df['min_threshold']].copy()
        
        if not to_order.empty:
            st.warning("The following items are low on stock!")
            # Calculate recommended amount
            to_order['Recommended'] = (to_order['min_threshold'] * multiplier - to_order['current_qty']).astype(int)
            
            # Show the table to the user
            st.dataframe(to_order[['item_name', 'current_qty', 'min_threshold', 'Recommended']], 
                         use_container_width=True, hide_index=True)
            
            if st.button("Confirm & Log Order", type="primary"):
                batch_time = datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                
                for _, row in to_order.iterrows():
                    # 1. Log the order in the 'orders' table
                    run_query("INSERT INTO orders (item_id, amount_ordered, order_date) VALUES (?, ?, ?)", 
                              (row['id'], int(row['Recommended']), batch_time), is_select=False)
                    
                    # 2. AUTOMATICALLY update inventory (New qty = old qty + ordered amount)
                    new_stock = row['current_qty'] + row['Recommended']
                    run_query("UPDATE inventory SET current_qty = ? WHERE id = ?", 
                              (int(new_stock), row['id']), is_select=False)
                
                st.success("Order logged and Inventory updated automatically!")
                st.rerun()
        else:
            st.success("✅ Everything is fully stocked. No orders needed right now!")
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