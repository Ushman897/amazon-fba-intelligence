"""Evidence-aware unit economics for user-supplied product candidates.

This module calculates arithmetic from supplied assumptions. It does not
estimate demand, validate marketplace sales, or recommend purchases.
"""
from __future__ import annotations

import math
from urllib.parse import urlsplit

import pandas as pd


ALIASES = {
    "product": ["product", "product_name", "name", "title"],
    "selling_price": ["selling_price", "price", "selling price", "selling_price_gbp"],
    "product_cost": ["product_cost", "unit_cost", "supplier_cost", "product cost"],
    "amazon_fees": ["amazon_fees", "estimated_fees", "fees", "amazon fees"],
    "other_unit_costs": ["other_unit_costs", "other_unit_cost", "other costs", "other unit costs", "shipping"],
    "monthly_units": ["monthly_units", "monthly_sales", "units_per_month", "monthly sales"],
    "evidence_url": ["evidence_url", "evidence url", "source_url", "source url", "url", "source"],
}


def analyse_candidates(frame: pd.DataFrame) -> pd.DataFrame:
    """Standardise a candidate CSV and calculate transparent unit economics."""
    if frame is None or frame.empty:
        return pd.DataFrame()

    lookup = {str(column).strip().lower().replace(" ", "_").replace("-", "_"): column for column in frame.columns}
    result = pd.DataFrame(index=frame.index)

    for target, names in ALIASES.items():
        source = next((lookup[name] for name in names if name in lookup), None)
        result[target] = frame[source] if source is not None else ""

    result["product"] = result["product"].fillna("").astype(str).str.strip()
    if not result["product"].ne("").any():
        raise ValueError("The CSV needs a Product or Product Name column.")

    numeric = ["selling_price", "product_cost", "amazon_fees", "other_unit_costs", "monthly_units"]
    non_finite_inputs = pd.DataFrame(index=result.index)
    for column in numeric:
        converted = pd.to_numeric(result[column], errors="coerce")
        non_finite_inputs[column] = converted.map(
            lambda value: pd.notna(value) and not math.isfinite(float(value))
        )
        result[column] = converted.where(converted.map(
            lambda value: pd.isna(value) or math.isfinite(float(value))
        ))

    required_cost_columns = ["selling_price", "product_cost", "amazon_fees", "other_unit_costs"]
    costs_present = result[required_cost_columns].notna().all(axis=1)
    price_valid = result["selling_price"].gt(0)
    costs_non_negative = result[["product_cost", "amazon_fees", "other_unit_costs"]].ge(0).all(axis=1)
    monthly_units_valid = result["monthly_units"].isna() | result["monthly_units"].ge(0)
    result["inputs_complete"] = costs_present & price_valid & costs_non_negative

    validation_notes = []
    for index in result.index:
        notes = []
        if not costs_present.loc[index]:
            notes.append("Missing one or more required cost inputs")
        if costs_present.loc[index] and not price_valid.loc[index]:
            notes.append("Selling price must be greater than zero")
        if costs_present.loc[index] and not costs_non_negative.loc[index]:
            notes.append("Costs cannot be negative")
        if not monthly_units_valid.loc[index]:
            notes.append("Monthly units cannot be negative")
        if non_finite_inputs.loc[index].any():
            notes.append("Numeric inputs must be finite; infinite values are invalid")
        validation_notes.append("; ".join(notes) if notes else "Inputs passed basic checks")
    result["validation_notes"] = validation_notes

    # Missing or invalid inputs must not silently become zero: retain missingness
    # and only calculate profit when every required input passes basic checks.
    result["unit_profit"] = (
        result["selling_price"] - result["product_cost"]
        - result["amazon_fees"] - result["other_unit_costs"]
    ).where(result["inputs_complete"])
    result["margin_percent"] = (
        result["unit_profit"] / result["selling_price"].where(result["selling_price"] > 0) * 100
    )
    # Deterministic stress scenarios, not forecasts. Each scenario changes
    # only the named inputs and is calculated only from valid base economics.
    valid_economics = result["inputs_complete"]
    result["unit_profit_price_down_5pct"] = (
        result["selling_price"] * 0.95 - result["product_cost"]
        - result["amazon_fees"] - result["other_unit_costs"]
    ).where(valid_economics)
    result["unit_profit_supplier_cost_up_10pct"] = (
        result["selling_price"] - result["product_cost"] * 1.10
        - result["amazon_fees"] - result["other_unit_costs"]
    ).where(valid_economics)
    result["unit_profit_combined_downside"] = (
        result["selling_price"] * 0.95 - result["product_cost"] * 1.10
        - result["amazon_fees"] - result["other_unit_costs"]
    ).where(valid_economics)
    result["downside_scenario_status"] = result["unit_profit_combined_downside"].map(
        lambda value: (
            "Not assessed — incomplete or invalid inputs" if pd.isna(value)
            else "Positive in combined stress scenario" if value > 0
            else "Break-even in combined stress scenario" if value == 0
            else "Negative in combined stress scenario"
        )
    )
    result["monthly_profit_estimate"] = (
        result["unit_profit"] * result["monthly_units"]
    ).where(monthly_units_valid)
    result["break_even_selling_price"] = (
        result["product_cost"] + result["amazon_fees"] + result["other_unit_costs"]
    ).where(result["inputs_complete"])
    result["evidence_url"] = result["evidence_url"].fillna("").astype(str).str.strip()

    def classify_evidence_url(value: str) -> str:
        if not value:
            return "No source link supplied"
        try:
            parsed = urlsplit(value)
            if parsed.scheme.lower() not in {"http", "https"} or not parsed.hostname:
                return "Malformed source link — use a full http(s) URL"
            # Accessing port validates malformed port syntax without making a request.
            _ = parsed.port
        except ValueError:
            return "Malformed source link — use a full http(s) URL"
        return "Source link supplied — verify independently"

    result["evidence_status"] = result["evidence_url"].map(classify_evidence_url)

    result = result[result["product"].ne("")].copy()
    return result.reset_index(drop=True)


def candidate_template() -> pd.DataFrame:
    """Return a blank CSV template with the supported input columns."""
    return pd.DataFrame(columns=[
        "Product", "Selling Price", "Product Cost", "Amazon Fees",
        "Other Unit Costs", "Monthly Sales", "Evidence URL",
    ])
