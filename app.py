
import streamlit as st
import pandas as pd
import plotly.express as px

st.set_page_config(
    page_title="Amazon FBA Intelligence",
    page_icon="📦",
    layout="wide"
)

# -----------------------------
# SAMPLE DATA
# -----------------------------

if "products" not in st.session_state:
    st.session_state.products = pd.DataFrame([
        {
            "Product": "Stainless Steel Water Bottle",
            "Selling Price (£)": 19.99,
            "Product Cost (£)": 5.00,
            "Estimated Fees (£)": 4.50,
            "Estimated Monthly Sales": 120
        },
        {
            "Product": "Desk Organiser",
            "Selling Price (£)": 24.99,
            "Product Cost (£)": 7.00,
            "Estimated Fees (£)": 5.50,
            "Estimated Monthly Sales": 85
        },
        {
            "Product": "LED Desk Lamp",
            "Selling Price (£)": 29.99,
            "Product Cost (£)": 11.00,
            "Estimated Fees (£)": 6.00,
            "Estimated Monthly Sales": 60
        }
    ])

products = st.session_state.products.copy()

# -----------------------------
# CALCULATIONS
# -----------------------------

products["Profit Per Unit (£)"] = (
    products["Selling Price (£)"]
    - products["Product Cost (£)"]
    - products["Estimated Fees (£)"]
)

products["Monthly Revenue (£)"] = (
    products["Selling Price (£)"]
    * products["Estimated Monthly Sales"]
)

products["Monthly Profit (£)"] = (
    products["Profit Per Unit (£)"]
    * products["Estimated Monthly Sales"]
)

products["Margin (%)"] = (
    products["Profit Per Unit (£)"]
    / products["Selling Price (£)"]
    * 100
)

# -----------------------------
# SIDEBAR
# -----------------------------

st.sidebar.title("FBA Intelligence")
page = st.sidebar.radio(
    "Navigation",
    [
        "Dashboard",
        "Product Research",
        "Profit Calculator",
        "Inventory Simulator"
    ]
)

st.sidebar.caption("Educational simulation — not live Amazon data.")

# -----------------------------
# DASHBOARD
# -----------------------------

if page == "Dashboard":

    st.title("Business Dashboard")
    st.caption("Your simulated FBA business at a glance.")

    total_revenue = products["Monthly Revenue (£)"].sum()
    total_profit = products["Monthly Profit (£)"].sum()
    total_units = products["Estimated Monthly Sales"].sum()
    average_margin = products["Margin (%)"].mean()

    col1, col2, col3, col4 = st.columns(4)

    col1.metric("Monthly Revenue", f"£{total_revenue:,.2f}")
    col2.metric("Monthly Profit", f"£{total_profit:,.2f}")
    col3.metric("Estimated Units", f"{total_units:,}")
    col4.metric("Average Margin", f"{average_margin:.1f}%")

    st.divider()

    st.subheader("Monthly profit by product")

    chart = px.bar(
        products,
        x="Product",
        y="Monthly Profit (£)",
        title="Estimated Monthly Profit",
        text_auto=".2f"
    )

    st.plotly_chart(chart, use_container_width=True)

    st.subheader("Product overview")

    st.dataframe(
        products,
        use_container_width=True,
        hide_index=True
    )

# -----------------------------
# PRODUCT RESEARCH
# -----------------------------

elif page == "Product Research":

    st.title("Product Research")
    st.caption("Compare hypothetical product opportunities.")

    st.info(
        "These are fictional examples. No live market demand "
        "or Amazon sales data is being retrieved."
    )

    st.dataframe(
        products.sort_values(
            "Monthly Profit (£)",
            ascending=False
        ),
        use_container_width=True,
        hide_index=True
    )

    st.subheader("Highest estimated profit")

    best_product = products.loc[
        products["Monthly Profit (£)"].idxmax()
    ]

    st.success(
        f"{best_product['Product']} — "
        f"£{best_product['Monthly Profit (£)']:,.2f} "
        "estimated monthly profit."
    )

# -----------------------------
# PROFIT CALCULATOR
# -----------------------------

elif page == "Profit Calculator":

    st.title("Profit Calculator")
    st.caption("Test different hypothetical product economics.")

    col1, col2 = st.columns(2)

    with col1:
        selling_price = st.number_input(
            "Selling price (£)",
            min_value=0.01,
            value=24.99,
            step=0.50
        )

        product_cost = st.number_input(
            "Product cost (£)",
            min_value=0.0,
            value=7.00,
            step=0.50
        )

    with col2:
        estimated_fees = st.number_input(
            "Estimated fees (£)",
            min_value=0.0,
            value=5.50,
            step=0.50
        )

        monthly_sales = st.number_input(
            "Estimated monthly sales",
            min_value=0,
            value=100,
            step=10
        )

    profit = selling_price - product_cost - estimated_fees

    margin = (profit / selling_price) * 100

    monthly_profit = profit * monthly_sales

    st.divider()

    c1, c2, c3 = st.columns(3)

    c1.metric("Profit per unit", f"£{profit:,.2f}")
    c2.metric("Profit margin", f"{margin:.1f}%")
    c3.metric("Monthly profit", f"£{monthly_profit:,.2f}")

    if profit < 0:
        st.error("This hypothetical product makes a loss per unit.")
    elif profit == 0:
        st.warning("This product breaks even before other expenses.")
    else:
        st.success("This product has positive estimated unit profit.")

    st.caption(
        "Simplified estimates only. Other expenses, taxes, "
        "returns and actual fulfilment fees are not included."
    )

# -----------------------------
# INVENTORY SIMULATOR
# -----------------------------

elif page == "Inventory Simulator":

    st.title("Inventory Simulator")
    st.caption("Experiment with hypothetical stock levels.")

    product_name = st.selectbox(
        "Select product",
        products["Product"].tolist()
    )

    stock = st.number_input(
        "Current stock",
        min_value=0,
        value=100,
        step=10
    )

    daily_sales = st.number_input(
        "Estimated daily sales",
        min_value=0.0,
        value=4.0,
        step=0.5
    )

    if daily_sales > 0:
        days_remaining = stock / daily_sales

        st.metric(
            "Estimated days of stock remaining",
            f"{days_remaining:.1f} days"
        )

        if days_remaining < 7:
            st.warning("Simulated stock alert: less than 7 days remaining.")
        elif days_remaining < 30:
            st.info("Simulated stock notice: monitor inventory.")
        else:
            st.success("Simulated stock level looks sufficient.")

    else:
        st.info("Enter a daily sales estimate above zero.")

st.divider()

st.caption(
    "Amazon FBA Intelligence | Phase 1 | "
    "Educational business simulator"
)
