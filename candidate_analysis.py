"""Evidence-aware unit economics for user-supplied product candidates.

This module calculates arithmetic from supplied assumptions. It does not
estimate demand, validate marketplace sales, or recommend purchases.
"""
from __future__ import annotations

import pandas as pd


ALIASES = {
    "product": ["product", "product_name", "name", "title"],
    "selling_price": ["selling_price", "price", "selling price", "selling_price_gbp"],
    "product_cost": ["product_cost", "unit_cost", "supplier_cost", "product cost"],
    "amazon_fees": ["amazon_fees", "estimated_fees", "fees", "amazon fees"],
    "other_unit_costs": ["other_unit_costs", "other_unit_cost", "other costs", "other unit costs", "shipping"],
    "monthly_units": ["monthly_units", "monthly_sales", "units_per_month", "monthly sales"],
    "evidence_url": ["evidence_url", "source_url", "url", "source"],
}


def analyse_candidates(frame: pd.DataFrame) -> pd.DataFrame:
    """Standardise a candidate CSV and calculate transparent unit economics."""
    if frame is None or frame.empty:
        return pd.DataFrame()

    lookup = {str(column).strip().lower(): column for column in frame.columns}
    result = pd.DataFrame(index=frame.index)

    for target, names in ALIASES.items():
        source = next((lookup[name] for name in names if name in lookup), None)
        result[target] = frame[source] if source is not None else ""

    result["product"] = result["product"].fillna("").astype(str).str.strip()
    if not result["product"].ne("").any():
        raise ValueError("The CSV needs a Product or Product Name column.")

    numeric = ["selling_price", "product_cost", "amazon_fees", "other_unit_costs", "monthly_units"]
    for column in numeric:
        result[column] = pd.to_numeric(result[column], errors="coerce")

    required_cost_columns = ["selling_price", "product_cost", "amazon_fees", "other_unit_costs"]
    result["inputs_complete"] = result[required_cost_columns].notna().all(axis=1)

    # Missing fees/costs must not silently become zero: retain missingness in
    # the calculations and only calculate profit when every required input exists.
    result["unit_profit"] = (
        result["selling_price"] - result["product_cost"]
        - result["amazon_fees"] - result["other_unit_costs"]
    ).where(result["inputs_complete"])
    result["margin_percent"] = (
        result["unit_profit"] / result["selling_price"].where(result["selling_price"] > 0) * 100
    )
    result["monthly_profit_estimate"] = result["unit_profit"] * result["monthly_units"]
    result["break_even_selling_price"] = (
        result["product_cost"] + result["amazon_fees"] + result["other_unit_costs"]
    ).where(result["inputs_complete"])
    result["evidence_url"] = result["evidence_url"].fillna("").astype(str).str.strip()
    result["evidence_status"] = result["evidence_url"].map(
        lambda value: "Source supplied — verify independently" if value else "No source link supplied"
    )

    result = result[result["product"].ne("")].copy()
    return result.reset_index(drop=True)


def candidate_template() -> pd.DataFrame:
    """Return a blank CSV template with the supported input columns."""
    return pd.DataFrame(columns=[
        "Product", "Selling Price", "Product Cost", "Amazon Fees",
        "Other Unit Costs", "Monthly Sales", "Evidence URL",
    ])
