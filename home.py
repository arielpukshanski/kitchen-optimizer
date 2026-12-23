import streamlit as st

from insights import show_brand_header

GITHUB_URL = "https://github.com/arielpukshanski/kitchen-optimizer"


def _go_to(page):
    # Runs as a button callback, i.e. before the sidebar radio is drawn on the rerun
    st.session_state["main_nav_menu"] = page


def show_home_page():
    show_brand_header()

    st.markdown(
        "<p style='text-align:center; font-size:18px; color:#1E3A8A; margin-top:-8px;'>"
        "A personal project by <b>Ariel Pukshanski</b> &nbsp;·&nbsp; "
        "built as a data analyst portfolio piece</p>",
        unsafe_allow_html=True,
    )

    st.subheader("The idea")
    st.write(
        "I wanted to manage my own kitchen shopping basket in a smarter way: know what I "
        "actually consume, when I consume it, and what I should reorder before it runs out. "
        "Refrige turns order history and current stock into answers, instead of guesses."
    )

    c1, c2, c3 = st.columns(3)
    with c1:
        st.markdown("#### 📈 Understand")
        st.write("Consumption trends, category mix and weekday patterns, with filters and "
                 "automatic insights computed from the data.")
    with c2:
        st.markdown("#### 🔮 Anticipate")
        st.write("A forecasting model recommends what to buy, and how much, in the next "
                 "weekly order. Estimates how many weeks of stock are left per product.")
    with c3:
        st.markdown("#### 🛒 Manage")
        st.write("Inventory and order pages that keep the basket up to date and feed "
                 "the analysis.")

    st.subheader("The forecasting model")
    st.write(
        "The app includes a forecasting model that recommends what to buy, and how much, in my "
        "next shopping order. It is based on my hands-on experience with demand forecasting and "
        "replenishment, and works in four steps:"
    )
    st.markdown(
        "1. **Target stock per product**, from the highest-priority source available: a special "
        "event (hosting friends, a birthday), a trend-adjusted target, a rate-of-sale target "
        "(12-week lookback, recent weeks weighted more) or a baseline from history, with demand "
        "spikes removed by an Isolation Forest.\n"
        "2. **Need** = target minus what I have (stock plus what is already on its way).\n"
        "3. **Rounded to whole packages**, using a low-package threshold to decide when a partial "
        "package rounds up.\n"
        "4. **Weekly rhythm:** I order once a week, on Sunday, so the target covers the days until "
        "the following delivery."
    )
    st.caption("See it live on the **Orders** page.")

    st.subheader("If you only have two minutes")
    st.markdown(
        "1. Open **Insights** and play with the filters (dates, categories, products).\n"
        "2. Check the **Stock health** tab to see what the app suggests restocking.\n"
        "3. Open **Orders** to see next Sunday's recommended basket, add a special event and watch "
        "the numbers change."
    )
    b1, b2, _ = st.columns([1, 1, 3])
    b1.button("Open the dashboard →", type="primary", on_click=_go_to, args=("Insights",))
    b2.link_button("View the code on GitHub", GITHUB_URL)

    st.subheader("How it's built")
    st.markdown(
        "**Python · pandas · Plotly · Streamlit · SQLite · Docker · GitHub**\n\n"
        "The analysis is done in pandas and visualised with Plotly. The app runs in Docker "
        "and is developed with feature branches and pull requests."
    )

    st.subheader("About the data")
    st.info(
        "The data in this demo is synthetic: 12 weeks of generated orders with per-product "
        "trends and a weekday pattern. The recommendation is a statistical replenishment model "
        "(rate of sale, trend adjustment, safety stock), with an Isolation Forest used only to "
        "remove demand spikes. It is not a trained prediction model, and it has not been "
        "back-tested on real purchases."
    )
