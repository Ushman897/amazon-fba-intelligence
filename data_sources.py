"""Permitted product-data imports for Amazon Dropshipping Intelligence.

Open Food Facts is a food-product catalogue, not an Amazon sales database.
Its records do not establish selling price, sales volume, demand, or FBA fees.
"""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd
import requests

OFF_SEARCH_URL = "https://world.openfoodfacts.org/cgi/search.pl"
OFF_PRODUCT_URL = "https://world.openfoodfacts.org/api/v2/product/{barcode}.json"
OFF_SOURCE_NAME = "Open Food Facts"
USER_AGENT = "AmazonFBAIntelligence/0.1 (educational product research project)"

STANDARD_COLUMNS = [
    "product_name",
    "brand",
    "barcode",
    "categories",
    "quantity",
    "source",
    "source_url",
    "retrieved_at",
    "data_quality",
]


def _now_utc() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _clean_text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, list):
        return ", ".join(str(item) for item in value if item)
    return str(value).strip()


def _normalise_off_product(product: dict[str, Any]) -> dict[str, str]:
    barcode = _clean_text(product.get("code"))
    name = _clean_text(
        product.get("product_name")
        or product.get("product_name_en")
        or product.get("generic_name")
    )
    brand = _clean_text(product.get("brands"))
    categories = _clean_text(product.get("categories"))
    quantity = _clean_text(product.get("quantity"))

    return {
        "product_name": name,
        "brand": brand,
        "barcode": barcode,
        "categories": categories,
        "quantity": quantity,
        "source": OFF_SOURCE_NAME,
        "source_url": (
            f"https://world.openfoodfacts.org/product/{barcode}"
            if barcode else "https://world.openfoodfacts.org/"
        ),
        "retrieved_at": _now_utc(),
        "data_quality": "Source record; not independently verified",
    }


def search_open_food_facts(search_term: str, page_size: int = 20) -> pd.DataFrame:
    """Search the Open Food Facts catalogue for food products.

    Uses its keyword-search endpoint. Keep requests modest and cache results
    in the calling application rather than repeatedly querying the service.
    """
    term = search_term.strip()
    if not term:
        raise ValueError("Enter a product search term.")

    page_size = max(1, min(int(page_size), 50))
    params = {
        "search_terms": term,
        "search_simple": 1,
        "action": "process",
        "json": 1,
        "page_size": page_size,
        "fields": "code,product_name,product_name_en,generic_name,brands,categories,quantity",
    }
    headers = {"User-Agent": USER_AGENT}

    response = requests.get(
        OFF_SEARCH_URL,
        params=params,
        headers=headers,
        timeout=20,
    )
    response.raise_for_status()
    payload = response.json()

    products = payload.get("products", [])
    rows = [
        _normalise_off_product(item)
        for item in products
        if isinstance(item, dict)
        and _clean_text(item.get("product_name") or item.get("product_name_en"))
    ]

    return pd.DataFrame(rows, columns=STANDARD_COLUMNS)


def get_open_food_facts_product(barcode: str) -> dict[str, str] | None:
    """Look up one Open Food Facts product by barcode."""
    clean_barcode = "".join(ch for ch in str(barcode) if ch.isdigit())
    if not clean_barcode:
        raise ValueError("Enter a valid numeric barcode.")

    url = OFF_PRODUCT_URL.format(barcode=clean_barcode)
    response = requests.get(
        url,
        headers={"User-Agent": USER_AGENT},
        params={
            "fields": "code,product_name,product_name_en,generic_name,brands,categories,quantity"
        },
        timeout=20,
    )
    response.raise_for_status()
    payload = response.json()

    if payload.get("status") != 1 or not isinstance(payload.get("product"), dict):
        return None

    return _normalise_off_product(payload["product"])


def import_products_csv(file_or_path: Any) -> pd.DataFrame:
    """Import a user-provided CSV and map common column names.

    This function does not assume imported prices or sales estimates are
    independently verified. Imported rows are labelled as user-provided.
    """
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

    lower_to_original = {str(column).strip().lower(): column for column in frame.columns}
    output = pd.DataFrame()

    for standard_name, possible_names in aliases.items():
        selected = next(
            (lower_to_original[name] for name in possible_names if name in lower_to_original),
            None,
        )
        output[standard_name] = (
            frame[selected].fillna("").astype(str)
            if selected is not None
            else ""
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
