"""CSV import helpers for user-supplied product catalogue data.

This module deliberately does not scrape marketplaces or treat catalogue
records as evidence of demand, sales, supplier availability or compliance.
"""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

STANDARD_COLUMNS = [
    "product_name", "brand", "barcode", "categories", "quantity",
    "source", "source_url", "retrieved_at", "data_quality",
]


def _now_utc() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def import_products_csv(file_or_path: Any) -> pd.DataFrame:
    """Import a user-provided CSV and map common product column names."""
    if isinstance(file_or_path, (str, Path)):
        frame = pd.read_csv(file_or_path)
    else:
        frame = pd.read_csv(file_or_path)

    aliases = {
        "product_name": ["product_name", "product", "name", "title"],
        "brand": ["brand", "brands"],
        "barcode": ["barcode", "ean", "upc", "gtin", "code"],
        "categories": ["categories", "category"],
        "quantity": ["quantity", "size"],
    }
    lower_to_original = {
        str(column).strip().lower().replace(" ", "_"): column
        for column in frame.columns
    }
    output = pd.DataFrame(index=frame.index)

    for standard_name, possible_names in aliases.items():
        selected = next(
            (lower_to_original[name] for name in possible_names if name in lower_to_original),
            None,
        )
        output[standard_name] = (
            frame[selected].fillna("").astype(str)
            if selected is not None else ""
        )

    output["source"] = "User-provided CSV"
    output["source_url"] = ""
    output["retrieved_at"] = _now_utc()
    output["data_quality"] = "User-provided; not independently verified"

    output = output[STANDARD_COLUMNS]
    output = output[output["product_name"].astype(str).str.strip() != ""]
    return output.reset_index(drop=True)


def combine_product_data(*frames: pd.DataFrame) -> pd.DataFrame:
    """Combine standardised source frames without inventing missing fields."""
    usable = [
        frame.reindex(columns=STANDARD_COLUMNS)
        for frame in frames
        if frame is not None and not frame.empty
    ]
    if not usable:
        return pd.DataFrame(columns=STANDARD_COLUMNS)
    return pd.concat(usable, ignore_index=True).drop_duplicates(
        subset=["product_name", "barcode", "source"],
        keep="last",
    )
