
import pandas as pd


def calculate_product_score(product):
    """
    Score a hypothetical product out of 100.
    All inputs are illustrative, not live market data.
    """

    margin = product["margin"]
    monthly_profit = product["monthly_profit"]
    competition = product["competition"]
    demand = product["demand"]
    risk = product["risk"]

    # Profitability score: 0–30
    profit_score = min(max(margin / 40, 0), 1) * 20
    profit_score += min(max(monthly_profit / 1000, 0), 1) * 10

    # Demand score: 0–25
    demand_score = min(max(demand / 100, 0), 1) * 25

    # Competition score: 0–20
    competition_score = (100 - competition) / 100 * 20

    # Risk score: 0–25
    risk_score = (100 - risk) / 100 * 25

    total = (
        profit_score
        + demand_score
        + competition_score
        + risk_score
    )

    return round(total, 1)


def get_rating(score):
    if score >= 80:
        return "Excellent potential"
    elif score >= 65:
        return "Promising"
    elif score >= 50:
        return "Average"
    else:
        return "High risk / weak potential"


def generate_sample_products():

    products = [
        {
            "product": "Stainless Steel Water Bottle",
            "selling_price": 19.99,
            "product_cost": 5.00,
            "fees": 4.50,
            "monthly_sales": 120,
            "competition": 65,
            "demand": 80,
            "risk": 25,
        },
        {
            "product": "Desk Organiser",
            "selling_price": 24.99,
            "product_cost": 7.00,
            "fees": 5.50,
            "monthly_sales": 85,
            "competition": 35,
            "demand": 70,
            "risk": 20,
        },
        {
            "product": "LED Desk Lamp",
            "selling_price": 29.99,
            "product_cost": 11.00,
            "fees": 6.00,
            "monthly_sales": 60,
            "competition": 75,
            "demand": 65,
            "risk": 45,
        },
        {
            "product": "Cable Management Kit",
            "selling_price": 14.99,
            "product_cost": 3.50,
            "fees": 3.80,
            "monthly_sales": 150,
            "competition": 45,
            "demand": 90,
            "risk": 15,
        },
        {
            "product": "Laptop Stand",
            "selling_price": 27.99,
            "product_cost": 8.00,
            "fees": 5.80,
            "monthly_sales": 95,
            "competition": 55,
            "demand": 75,
            "risk": 30,
        },
    ]

    results = []

    for item in products:
        profit = (
            item["selling_price"]
            - item["product_cost"]
            - item["fees"]
        )

        margin = profit / item["selling_price"] * 100
        monthly_profit = profit * item["monthly_sales"]

        result = {
            **item,
            "profit_per_unit": round(profit, 2),
            "margin": round(margin, 1),
            "monthly_profit": round(monthly_profit, 2),
        }

        result["score"] = calculate_product_score(result)
        result["rating"] = get_rating(result["score"])

        results.append(result)

    return pd.DataFrame(results)

