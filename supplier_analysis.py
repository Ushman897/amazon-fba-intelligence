"""Structured review of supplier-direct fulfilment offers.

Only analyses supplier details supplied by the user. It does not contact
suppliers, verify stock, authenticate terms, or confirm Amazon compliance.
"""
from __future__ import annotations

from datetime import datetime, timezone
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
        return parsed.scheme in {"http", "https"} and bool(parsed.netloc)
    except Exception:
        return False


def analyse_supplier_offers(frame: pd.DataFrame) -> pd.DataFrame:
    """Standardise offers and flag missing or invalid details without guessing."""
    if frame is None or frame.empty:
        return pd.DataFrame(columns=COLUMNS + ["landed_supplier_cost", "review_status", "review_notes"])

    lookup = {str(col).strip().lower(): col for col in frame.columns}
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
    for _, row in result.iterrows():
        problems = []
        if not row["supplier_name"]: problems.append("Missing supplier name")
        if not row["product"]: problems.append("Missing product")
        if not _valid_http_url(row["product_url"]): problems.append("Missing or invalid product URL")
        if pd.isna(row["wholesale_price"]) or row["wholesale_price"] < 0: problems.append("Missing or invalid wholesale price")
        if pd.isna(row["shipping_cost"]) or row["shipping_cost"] < 0: problems.append("Missing or invalid shipping cost")
        if not row["destination"]: problems.append("Missing delivery destination")
        if pd.isna(row["estimated_dispatch_days"]) or row["estimated_dispatch_days"] < 0: problems.append("Missing or invalid dispatch estimate")
        if not row["stock_status"]: problems.append("Stock status not supplied")
        if not row["dropshipping_terms"]: problems.append("Dropshipping terms not supplied")
        if not row["blind_shipping_confirmed"]: problems.append("Neutral/blind shipping not confirmed")
        if not _valid_http_url(row["returns_policy_url"]): problems.append("Missing or invalid returns-policy URL")
        if not _valid_http_url(row["source_url"]): problems.append("Missing or invalid source URL")
        try:
            observed = pd.to_datetime(row["observed_at"], utc=True, errors="raise")
            if observed > pd.Timestamp.now(tz="UTC"): problems.append("Observation date is in the future")
        except Exception:
            problems.append("Missing or invalid observation date")
        notes.append("; ".join(problems) if problems else "Basic fields supplied — supplier and policy checks still required")
        statuses.append("Needs review" if problems else "Ready for manual verification")

    result["landed_supplier_cost"] = result["wholesale_price"] + result["shipping_cost"]
    result["review_notes"] = notes
    result["review_status"] = statuses
    return result.reset_index(drop=True)
