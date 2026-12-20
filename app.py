import streamlit as st
import sqlite3
import pandas as pd
import os

from home import show_home_page
from inventory import show_inventory_page
from orders import show_orders_page
from insights import show_insights_page

# --- CONFIG ---
st.set_page_config(page_title="Refrige | AI Kitchen", page_icon="🧊", layout="wide")

# --- DB BOOTSTRAP ---
# kitchen.db is not in git, so on a fresh deploy (or fresh container) create the
# tables and fill them with demo data if the inventory is empty.
from database import init_db
from seed_data import seed_database

@st.cache_resource
def bootstrap_db():
    init_db()
    conn = sqlite3.connect('kitchen.db')
    try:
        empty = conn.execute('SELECT COUNT(*) FROM inventory').fetchone()[0] == 0
    finally:
        conn.close()
    if empty:
        seed_database()

bootstrap_db()

# --- DB HELPER ---
def run_query(query, params=(), is_select=True):
    conn = sqlite3.connect('kitchen.db', check_same_thread=False)
    try:
        if is_select:
            return pd.read_sql_query(query, conn, params=params).copy()
        else:
            cursor = conn.cursor()
            cursor.execute(query, params)
            conn.commit()
            return None
    except Exception as e:
        st.error(f"Database Error: {e}")
        return pd.DataFrame()
    finally:
        conn.close()

# --- SIDEBAR ---
with st.sidebar:
    if os.path.exists("logo.png"):
        st.image("logo.png", width=120)
    st.title("Refrige HQ")
    st.write("---")
    page = st.radio("Navigate to:", ["Home", "Inventory", "Orders", "Insights"], key="main_nav_menu")
    
    if 'user_name' in st.session_state:
        st.write("---")
        st.caption(f"Logged in as: {st.session_state['user_name']}")
        if st.button("Log Out"):
            st.session_state.clear()
            st.rerun()

# --- ROUTING ---
if page == "Home":
    show_home_page()
elif page == "Inventory":
    show_inventory_page(run_query)
elif page == "Orders":
    show_orders_page(run_query)
elif page == "Insights":
    show_insights_page(run_query)