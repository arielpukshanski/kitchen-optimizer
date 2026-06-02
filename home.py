import streamlit as st
import os

def show_home_page():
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

    if 'user_type' not in st.session_state:
        st.subheader("🚀 Get Started")
        col1, col2 = st.columns(2)
        with col1:
            u_type = st.radio("Account Type:", ["Private Person", "Company / Office"])
        with col2:
            u_name = st.text_input("Name")
            if st.button("Launch App", type="primary"):
                if u_name:
                    st.session_state['user_type'] = u_type
                    st.session_state['user_name'] = u_name
                    st.rerun()
    else:
        st.success(f"Welcome back, **{st.session_state['user_name']}**!")
        st.info("Select a module from the sidebar to begin.")