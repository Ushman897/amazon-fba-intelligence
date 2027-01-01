"""Structured review of supplier-direct fulfilment offers.

Only analyses supplier details supplied by the user. It does not contact
suppliers, verify stock, authenticate terms, or confirm Amazon compliance.
"""
from __future__ import annotations

from datetime import datetime, timezone
import math
from urllib.parse import urlparse

import pandas as pd

COLUMNS = [
    "supplier_name", "product", "product_url", "wholesale_price",
    "shipping_cost", "destination", "estimated_dispatch_days",
    "stock_status", "dropshipping_terms", "blind_shipping_confirmed",
    "returns_policy_url", "observed_at", "source_url",
]

ALIASES = {
    "supplier_name": ["supplier_name", "supplier", "vendor"],
    "product": ["product", "product_name", "item"],
    "product_url": ["product_url", "listing_url"],
    "wholesale_price": ["wholesale_price", "supplier_price", "product_cost"],
    "shipping_cost": ["shipping_cost", "delivery_cost", "postage"],
    "destination": ["destination", "ship_to", "market"],
    "estimated_dispatch_days": ["estimated_dispatch_days", "dispatch_days", "lead_time_days"],
    "stock_status": ["stock_status", "availability", "stock"],
    "dropshipping_terms": ["dropshipping_terms", "dropship_terms", "fulfilment_terms"],
    "blind_shipping_confirmed": ["blind_shipping_confirmed", "neutral_packaging_confirmed"],
    "returns_policy_url": ["returns_policy_url", "return_policy"],
    "observed_at": ["observed_at", "checked_at", "date_observed"],
    "source_url": ["source_url", "evidence_url", "source"],
}


def supplier_template() -> pd.DataFrame:
    """Return a blank supplier-offer CSV template."""
    return pd.DataFrame(columns=COLUMNS)


def _valid_http_url(value: object) -> bool:
    try:
        parsed = urlparse(str(value).strip())
        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            return False
        _ = parsed.port
        return True
    except Exception:
        return False


def analyse_supplier_offers(frame: pd.DataFrame) -> pd.DataFrame:
    """Standardise offers and flag missing or invalid details without guessing."""
    if frame is None or frame.empty:
        return pd.DataFrame(columns=COLUMNS + ["landed_supplier_cost", "evidence_age_days", "evidence_freshness", "review_status", "review_notes"])

    lookup = {str(col).strip().lower().replace(" ", "_").replace("-", "_"): col for col in frame.columns}
    result = pd.DataFrame(index=frame.index)
    for target, aliases in ALIASES.items():
        source = next((lookup[a] for a in aliases if a in lookup), None)
        result[target] = frame[source] if source is not None else ""

    for col in ["supplier_name", "product", "product_url", "destination", "stock_status",
                "dropshipping_terms", "returns_policy_url", "observed_at", "source_url"]:
        result[col] = result[col].fillna("").astype(str).str.strip()

    for col in ["wholesale_price", "shipping_cost", "estimated_dispatch_days"]:
        result[col] = pd.to_numeric(result[col], errors="coerce")

    blind = result["blind_shipping_confirmed"].fillna("").astype(str).str.strip().str.lower()
    result["blind_shipping_confirmed"] = blind.isin({"yes", "true", "1", "confirmed"})

    notes = []
    statuses = []
    ages = []
    freshness_labels = []
    today = pd.Timestamp.now(tz="UTC").normalize()
    for _, row in result.iterrows():
        problems = []
        if not row["supplier_name"]: problems.append("Missing supplier name")
        if not row["product"]: problems.append("Missing product")
        if not _valid_http_url(row["product_url"]): problems.append("Missing or invalid product URL")
        for field, label in [("wholesale_price", "wholesale price"), ("shipping_cost", "shipping cost")]:
            value = row[field]
            if pd.isna(value) or not math.isfinite(float(value)) or value < 0:
                problems.append(f"Missing or invalid {label}")
        if not row["destination"]: problems.append("Missing delivery destination")
        dispatch = row["estimated_dispatch_days"]
        if pd.isna(dispatch) or not math.isfinite(float(dispatch)) or dispatch < 0:
            problems.append("Missing or invalid dispatch estimate")
        stock_text = row["stock_status"].casefold()
        if not stock_text:
            problems.append("Stock status not supplied")
        elif any(term in stock_text for term in (
            "out of stock", "out-of-stock", "outofstock", "sold out",
            "unavailable", "discontinued", "not available", "no stock",
        )):
            problems.append("Supplier reports this item is unavailable")
        elif any(term in stock_text for term in ("unknown", "not checked", "pending", "unconfirmed", "not supplied")):
            problems.append("Stock availability is not confirmed")
        terms_text = row["dropshipping_terms"].casefold()
        if not terms_text:
            problems.append("Dropshipping terms not supplied")
        elif any(term in terms_text for term in (
            "not available", "unavailable", "not offered", "not supported",
            "no dropshipping", "no drop shipping", "does not offer",
            "doesn't offer", "not permitted", "prohibited", "unconfirmed",
            "unknown", "not checked",
        )):
            problems.append("Supplier dropshipping terms are not confirmed as available")
        if not row["blind_shipping_confirmed"]: problems.append("Neutral/blind shipping not confirmed")
        if not _valid_http_url(row["returns_policy_url"]): problems.append("Missing or invalid returns-policy URL")
        if not _valid_http_url(row["source_url"]): problems.append("Missing or invalid source URL")
        age = None
        try:
            observed = pd.to_datetime(row["observed_at"], utc=True, errors="raise")
            age = (today - observed.normalize()).days
            if age < 0:
                problems.append("Observation date is in the future")
            elif age > 30:
                problems.append("Supplier evidence is over 30 days old; refresh before relying on it")
        except Exception:
            problems.append("Missing or invalid observation date")
        ages.append(age if age is not None and age >= 0 else pd.NA)
        freshness_labels.append(
            "Unknown" if age is None or age < 0
            else "Fresh (0–7 days)" if age <= 7
            else "Ageing (8–30 days)" if age <= 30
            else "Stale (over 30 days)"
        )
        notes.append("; ".join(problems) if problems else "Basic fields supplied — independently verify supplier, stock and policy claims")
        statuses.append("Needs review" if problems else "Ready for manual verification")

    result["landed_supplier_cost"] = (
        result["wholesale_price"] + result["shipping_cost"]
    ).where(
        result["wholesale_price"].map(lambda value: pd.notna(value) and math.isfinite(float(value)) and value >= 0)
        & result["shipping_cost"].map(lambda value: pd.notna(value) and math.isfinite(float(value)) and value >= 0)
    )
    result["evidence_age_days"] = ages
    result["evidence_freshness"] = freshness_labels
    result["review_notes"] = notes
    result["review_status"] = statuses
    return result.reset_index(drop=True)


def match_supplier_offers_to_candidates(
    candidates: pd.DataFrame,
    offers: pd.DataFrame,
) -> pd.DataFrame:
    """Match candidate and supplier rows by exact normalised product name.

    Returns one row per exact-name candidate/offer pair. This intentionally
    avoids fuzzy matching so similarly named products are not silently merged.
    """
    columns = [
        "product", "selling_price", "marketplace_fees", "other_unit_costs",
        "supplier_name", "product_url", "destination", "wholesale_price", "shipping_cost",
        "landed_supplier_cost", "estimated_dispatch_days", "stock_status",
        "blind_shipping_confirmed", "dropshipping_terms", "returns_policy_url",
        "supplier_source_url", "supplier_evidence_freshness", "estimated_unit_profit",
        "supplier_review_status", "supplier_review_notes",
    ]
    if candidates is None or candidates.empty or offers is None or offers.empty:
        return pd.DataFrame(columns=columns)

    candidate_lookup = {str(c).strip().lower(): c for c in candidates.columns}
    offer_lookup = {str(c).strip().lower(): c for c in offers.columns}
    product_col = next(
        (candidate_lookup[n] for n in ("product", "product_name", "name") if n in candidate_lookup),
        None,
    )
    offer_product_col = next(
        (offer_lookup[n] for n in ("product", "product_name", "item") if n in offer_lookup),
        None,
    )
    if product_col is None or offer_product_col is None:
        raise ValueError("Both files need a Product or Product Name column.")

    candidate_rows = candidates.copy()
    offer_rows = analyse_supplier_offers(offers)
    candidate_rows["_match_key"] = (
        candidate_rows[product_col].fillna("").astype(str).str.casefold().str.strip()
    )
    offer_rows["_match_key"] = (
        offer_rows["product"].fillna("").astype(str).str.casefold().str.strip()
    )
    candidate_rows = candidate_rows[candidate_rows["_match_key"].ne("")]
    offer_rows = offer_rows[offer_rows["_match_key"].ne("")]
    if candidate_rows.empty or offer_rows.empty:
        return pd.DataFrame(columns=columns)

    pairs = candidate_rows.merge(offer_rows, on="_match_key", how="inner", suffixes=("_candidate", "_supplier"))
    if pairs.empty:
        return pd.DataFrame(columns=columns)

    def candidate_number(name: str) -> pd.Series:
        source = next(
            (candidate_lookup[n] for n in {
                "selling_price": ["selling_price", "price", "selling price"],
                "marketplace_fees": ["marketplace_fees", "marketplace fees", "amazon_fees", "fees"],
                "other_unit_costs": ["other_unit_costs", "other unit costs", "other_costs", "other costs"],
            }[name] if n in candidate_lookup),
            None,
        )
        return pd.to_numeric(pairs[source], errors="coerce") if source is not None else pd.Series(pd.NA, index=pairs.index, dtype="Float64")

    result = pd.DataFrame(index=pairs.index)
    candidate_product_column = product_col if product_col in pairs.columns else f"{product_col}_candidate"
    result["product"] = pairs[candidate_product_column].astype(str)
    result["selling_price"] = candidate_number("selling_price")
    result["marketplace_fees"] = candidate_number("marketplace_fees")
    result["other_unit_costs"] = candidate_number("other_unit_costs")
    result["supplier_name"] = pairs["supplier_name"]
    result["product_url"] = pairs["product_url"]
    result["destination"] = pairs["destination"]
    result["wholesale_price"] = pairs["wholesale_price"]
    result["shipping_cost"] = pairs["shipping_cost"]
    result["landed_supplier_cost"] = pairs["landed_supplier_cost"]
    result["estimated_dispatch_days"] = pairs["estimated_dispatch_days"]
    result["stock_status"] = pairs["stock_status"]
    result["blind_shipping_confirmed"] = pairs["blind_shipping_confirmed"]
    result["dropshipping_terms"] = pairs["dropshipping_terms"]
    result["returns_policy_url"] = pairs["returns_policy_url"]
    result["supplier_source_url"] = pairs["source_url"]
    result["supplier_evidence_freshness"] = pairs["evidence_freshness"]
    result["supplier_review_status"] = pairs["review_status"]
    result["supplier_review_notes"] = pairs["review_notes"]

    finite = {
        column: result[column].map(
            lambda value: pd.notna(value) and math.isfinite(float(value))
        )
        for column in ["selling_price", "marketplace_fees", "other_unit_costs", "landed_supplier_cost"]
    }
    valid = (
        finite["selling_price"]
        & result["selling_price"].gt(0)
        & finite["marketplace_fees"]
        & result["marketplace_fees"].ge(0)
        & finite["other_unit_costs"]
        & result["other_unit_costs"].ge(0)
        & finite["landed_supplier_cost"]
        & result["supplier_review_status"].eq("Ready for manual verification")
    )
    result["estimated_unit_profit"] = (
        result["selling_price"] - result["landed_supplier_cost"]
        - result["marketplace_fees"] - result["other_unit_costs"]
    ).where(valid)
    return result[columns].reset_index(drop=True)


def add_supplier_comparison_context(matched: pd.DataFrame) -> pd.DataFrame:
    """Add cost context within each exact-matched product, without ranking suppliers.

    Only offers that passed basic completeness checks are compared. The labels
    describe supplied landed costs, not supplier quality or a recommendation.
    """
    result = matched.copy()
    if result.empty:
        result["matched_supplier_count"] = pd.Series(dtype="int64")
        result["ready_supplier_count"] = pd.Series(dtype="int64")
        result["landed_cost_comparison"] = pd.Series(dtype="object")
        result["difference_from_lowest_ready_cost"] = pd.Series(dtype="Float64")
        return result

    ready = result["supplier_review_status"].eq("Ready for manual verification")
    valid_cost = result["landed_supplier_cost"].map(
        lambda value: pd.notna(value) and math.isfinite(float(value)) and value >= 0
    )
    comparable = ready & valid_cost
    result["matched_supplier_count"] = result.groupby("product")["supplier_name"].transform("size")
    result["ready_supplier_count"] = comparable.groupby(result["product"]).transform("sum").astype(int)
    result["difference_from_lowest_ready_cost"] = pd.Series(pd.NA, index=result.index, dtype="Float64")
    result["landed_cost_comparison"] = "Not comparable — offer needs review"

    for product, indexes in result.groupby("product").groups.items():
        eligible = [idx for idx in indexes if bool(comparable.loc[idx])]
        if not eligible:
            continue
        lowest = float(result.loc[eligible, "landed_supplier_cost"].min())
        for idx in eligible:
            difference = float(result.loc[idx, "landed_supplier_cost"]) - lowest
            result.loc[idx, "difference_from_lowest_ready_cost"] = difference
            if math.isclose(difference, 0.0, rel_tol=1e-9, abs_tol=1e-9):
                result.loc[idx, "landed_cost_comparison"] = "Lowest supplied landed cost (not a recommendation)"
            else:
                result.loc[idx, "landed_cost_comparison"] = "Higher supplied landed cost"
    return result


def summarise_supplier_readiness(offers: pd.DataFrame) -> dict:
    """Summarise completeness and recurring review issues in analysed offers."""
    if offers is None or offers.empty:
        return {
            "total_offers": 0,
            "ready_offers": 0,
            "needs_review": 0,
            "freshness_counts": {},
            "issue_counts": {},
        }
    statuses = offers["review_status"].fillna("")
    freshness = offers["evidence_freshness"].fillna("Unknown").value_counts().to_dict()
    issue_counts: dict[str, int] = {}
    for notes in offers["review_notes"].fillna("").astype(str):
        for issue in notes.split("; "):
            if issue and not issue.startswith("Basic fields supplied"):
                issue_counts[issue] = issue_counts.get(issue, 0) + 1
    return {
        "total_offers": int(len(offers)),
        "ready_offers": int(statuses.eq("Ready for manual verification").sum()),
        "needs_review": int(statuses.eq("Needs review").sum()),
        "freshness_counts": freshness,
        "issue_counts": dict(sorted(issue_counts.items(), key=lambda item: (-item[1], item[0]))),
    }
