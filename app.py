
import streamlit as st
import pandas as pd
import plotly.express as px

from research_engine import generate_sample_products

st.set_page_config(
    page_title="Amazon FBA Intelligence",
    page_icon="📦",
    layout="wide"
)

# -----------------------------
# DATA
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
# RESEARCH DATA
# -----------------------------

research = generate_sample_products()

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

    c1, c2, c3, c4 = st.columns(4)

    c1.metric("Monthly Revenue", f"£{total_revenue:,.2f}")
    c2.metric("Monthly Profit", f"£{total_profit:,.2f}")
    c3.metric("Estimated Units", f"{total_units:,}")
    c4.metric("Average Margin", f"{average_margin:.1f}%")

    st.divider()

    st.subheader("Monthly profit by product")

    chart = px.bar(
        products,
        x="Product",
        y="Monthly Profit (£)",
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

    st.title("Product Research Engine")

    st.caption(
        "Automatically evaluates hypothetical product opportunities."
    )

    st.info(
        "All figures are fictional demonstration data, "
        "not verified Amazon market information."
    )

    ranked = research.sort_values(
        "score",
        ascending=False
    ).reset_index(drop=True)

    st.subheader("Opportunity rankings")

    for _, product in ranked.iterrows():

        with st.container(border=True):

            st.markdown(f"### {product['product']}")

            col1, col2, col3, col4 = st.columns(4)

            col1.metric("Opportunity score", f"{product['score']}/100")
            col2.metric("Unit profit", f"£{product['profit_per_unit']:.2f}")
            col3.metric("Margin", f"{product['margin']:.1f}%")
            col4.metric("Monthly profit", f"£{product['monthly_profit']:,.2f}")

            st.progress(int(product["score"]))

            st.write(f"**Assessment:** {product['rating']}")

            st.write(
                f"Competition: {product['competition']}/100 | "
                f"Demand indicator: {product['demand']}/100 | "
                f"Risk: {product['risk']}/100"
            )

    st.divider()

    st.subheader("Full research comparison")

    display = ranked[
        [
            "product",
            "selling_price",
            "profit_per_unit",
            "margin",
            "monthly_sales",
            "monthly_profit",
            "competition",
            "demand",
            "risk",
            "score",
            "rating"
        ]
    ].copy()

    display.columns = [
        "Product",
        "Selling Price (£)",
        "Unit Profit (£)",
        "Margin (%)",
        "Monthly Sales",
        "Monthly Profit (£)",
        "Competition",
        "Demand",
        "Risk",
        "Score",
        "Assessment"
    ]

    st.dataframe(
        display,
        use_container_width=True,
        hide_index=True
    )

    st.subheader("Opportunity score comparison")

    chart = px.bar(
        ranked,
        x="product",
        y="score",
        text="score",
        title="Hypothetical product scores",
        range_y=[0, 100]
    )

    st.plotly_chart(chart, use_container_width=True)

# -----------------------------
# PROFIT CALCULATOR
# -----------------------------

elif page == "Profit Calculator":

    st.title("Profit Calculator")

    c1, c2 = st.columns(2)

    with c1:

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

    with c2:

        fees = st.number_input(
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

    profit = selling_price - product_cost - fees
    margin = profit / selling_price * 100
    monthly_profit = profit * monthly_sales

    st.divider()

    c1, c2, c3 = st.columns(3)

    c1.metric("Unit profit", f"£{profit:,.2f}")
    c2.metric("Margin", f"{margin:.1f}%")
    c3.metric("Monthly profit", f"£{monthly_profit:,.2f}")

    if profit < 0:
        st.error("This hypothetical product makes a loss.")
    elif profit == 0:
        st.warning("This product breaks even.")
    else:
        st.success("Positive estimated unit profit.")

    st.caption(
        "Simplified estimates. Other expenses, taxes, returns "
        "and actual fulfilment fees are excluded."
    )

# -----------------------------
# INVENTORY SIMULATOR
# -----------------------------

elif page == "Inventory Simulator":

    st.title("Inventory Simulator")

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
            st.warning("Simulated stock alert.")
        elif days_remaining < 30:
            st.info("Monitor simulated inventory.")
        else:
            st.success("Simulated stock level looks sufficient.")

    else:
        st.info("Enter a daily sales estimate above zero.")

st.divider()

st.caption(
    "Amazon FBA Intelligence | Product Research Engine | "
    "Educational simulation"
)
