"""Create a transparent daily health report for supplied research data.

This script deliberately does not scrape Amazon or suppliers, infer demand, or
invent candidate products. It inventories CSV files placed in data/inbox.
"""
from __future__ import annotations

import csv
import json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
INBOX = ROOT / "data" / "inbox"
OUT = ROOT / "reports" / "automation_status.json"


SCHEMAS = {
    "product_discovery": {
        "product", "selling_price", "supplier_cost", "delivery_cost",
        "marketplace_fees", "other_unit_costs", "monthly_sales_estimate",
        "competitor_count", "demand_evidence_type", "source_url", "price_source_url",
        "demand_source_url", "competition_source_url", "observed_at",
    },
    "supplier_offers": {
        "supplier_name", "product", "product_url", "wholesale_price",
        "shipping_cost", "destination", "estimated_dispatch_days",
        "stock_status", "dropshipping_terms", "blind_shipping_confirmed",
        "returns_policy_url", "observed_at", "source_url",
    },
    "search_trends": {"keyword", "observed_at", "interest_index", "region", "source_url"},
}

# Keep the scheduled health check aligned with the aliases accepted by the
# interactive analysis modules. A recognised alias counts as its canonical field.
HEADER_ALIASES = {
    "product_discovery": {
        "product": {"product_name", "name"},
        "selling_price": {"amazon_price", "marketplace_price"},
        "supplier_cost": {"wholesale_price", "product_cost"},
        "delivery_cost": {"shipping_cost", "supplier_delivery"},
        "marketplace_fees": {"amazon_fees", "fees"},
        "other_unit_costs": {"other_costs"},
        "monthly_sales_estimate": {"monthly_units", "monthly_sales"},
        "competitor_count": {"competitors"},
        "demand_evidence_type": {"demand_type", "demand_source_type"},
        "source_url": {"evidence_url", "url"},
        "price_source_url": {"price_evidence_url"},
        "demand_source_url": {"demand_evidence_url"},
        "competition_source_url": {"competition_evidence_url"},
        "observed_at": {"date_observed", "checked_at"},
    },
    "supplier_offers": {
        "supplier_name": {"supplier", "vendor"},
        "product": {"product_name", "item"},
        "product_url": {"listing_url"},
        "wholesale_price": {"supplier_price", "product_cost"},
        "shipping_cost": {"delivery_cost", "postage"},
        "destination": {"ship_to", "market"},
        "estimated_dispatch_days": {"dispatch_days", "lead_time_days"},
        "stock_status": {"availability", "stock"},
        "dropshipping_terms": {"dropship_terms", "fulfilment_terms"},
        "blind_shipping_confirmed": {"neutral_packaging_confirmed"},
        "returns_policy_url": {"return_policy"},
        "observed_at": {"checked_at", "date_observed"},
        "source_url": {"evidence_url", "source"},
    },
    "search_trends": {
        "keyword": {"search_term", "query", "product"},
        "observed_at": {"date", "week", "month"},
        "interest_index": {"interest", "search_interest", "value"},
        "region": {"geo", "country"},
        "source_url": {"url", "evidence_url"},
    },
}


def classify_headers(headers: list[str]) -> dict:
    normalised = {
        str(header).strip().lower().replace(" ", "_").replace("-", "_")
        for header in headers
    }
    classifications = []
    for name, required in SCHEMAS.items():
        aliases = HEADER_ALIASES.get(name, {})
        canonical = set(normalised)
        for field, alternatives in aliases.items():
            if normalised & alternatives:
                canonical.add(field)
        matched = required & canonical
        classifications.append((name, required, matched))
        if required.issubset(canonical):
            return {"schema_type": name, "missing_required_columns": []}
    name, required, matched = max(classifications, key=lambda item: len(item[2]))
    if matched:
        return {"schema_type": name, "missing_required_columns": sorted(required - matched)}
    return {"schema_type": "unrecognised", "missing_required_columns": []}


def _display_path(path: Path) -> str:
    """Return a stable relative path for repository files and test fixtures."""
    try:
        return str(path.resolve().relative_to(ROOT.resolve()))
    except ValueError:
        return path.name


def _is_trends_date_header(row: list[str]) -> bool:
    return bool(row) and str(row[0]).strip().casefold() in {"week", "date", "month", "day"} and len(row) > 1


def inspect_csv(path: Path) -> dict:
    try:
        with path.open("r", encoding="utf-8-sig", newline="") as handle:
            reader = csv.reader(handle, strict=True)
            all_rows = list(reader)

        # Google Trends' original export may contain a metadata line before
        # its actual Week/Date,term header. Recognise that native format so
        # the scheduled report agrees with the interactive import parser.
        trends_header_index = next(
            (index for index, row in enumerate(all_rows) if _is_trends_date_header(row)),
            None,
        )
        raw_trends_export = trends_header_index is not None and trends_header_index > 0
        if raw_trends_export:
            headers = all_rows[trends_header_index]
            data_rows = all_rows[trends_header_index + 1:]
            rows = sum(1 for row in data_rows if any(str(cell).strip() for cell in row))
            blank_rows = sum(1 for row in data_rows if not any(str(cell).strip() for cell in row))
            malformed_rows = sum(1 for row in data_rows if any(str(cell).strip() for cell in row) and len(row) != len(headers))
            schema = {"schema_type": "search_trends", "missing_required_columns": []}
            schema_format = "google_trends_raw_export"
        else:
            headers = all_rows[0] if all_rows else []
            data_rows = all_rows[1:] if all_rows else []
            rows = sum(1 for row in data_rows if any(str(cell).strip() for cell in row))
            blank_rows = sum(1 for row in data_rows if not any(str(cell).strip() for cell in row))
            malformed_rows = sum(1 for row in data_rows if any(str(cell).strip() for cell in row) and len(row) != len(headers))
            schema = classify_headers(headers)
            schema_format = "standard_csv"

        warnings = []
        normalised_headers = [
            str(header).strip().lower().replace(" ", "_").replace("-", "_")
            for header in headers
        ]
        duplicate_headers = sorted({
            header for header in normalised_headers
            if normalised_headers.count(header) > 1
        })
        canonical_header_conflicts = []
        schema_name = schema.get("schema_type")
        if schema_name in HEADER_ALIASES and not raw_trends_export:
            for canonical, alternatives in HEADER_ALIASES[schema_name].items():
                accepted = {canonical, *alternatives}
                present = [header for header in normalised_headers if header in accepted]
                if len(present) > 1:
                    canonical_header_conflicts.append({
                        "field": canonical,
                        "headers": present,
                    })
        if duplicate_headers:
            warnings.append(
                "Duplicate header(s) after normalisation: " + ", ".join(duplicate_headers)
            )
        for conflict in canonical_header_conflicts:
            warnings.append(
                "Multiple columns map to " + conflict["field"] + ": "
                + ", ".join(conflict["headers"])
            )
        if raw_trends_export:
            warnings.append("Recognised original Google Trends export; search interest is not Amazon sales or demand")
        if not headers:
            warnings.append("CSV has no header row")
        if rows == 0:
            warnings.append("CSV contains no data rows")
        if blank_rows:
            warnings.append(f"CSV contains {blank_rows} blank row(s), ignored in the data-row count")
        if malformed_rows:
            warnings.append(f"{malformed_rows} data row(s) have a different number of fields from the header")
        if schema["missing_required_columns"]:
            warnings.append("Missing expected columns: " + ", ".join(schema["missing_required_columns"]))
        if schema["schema_type"] == "unrecognised":
            warnings.append("Header does not match a known research template")
        return {
            "file": _display_path(path),
            "headers": headers,
            "schema_format": schema_format,
            "metadata_rows_before_header": trends_header_index if raw_trends_export else 0,
            "data_rows": rows,
            "blank_rows": blank_rows,
            "malformed_rows": malformed_rows,
            "duplicate_headers": duplicate_headers,
            "canonical_header_conflicts": canonical_header_conflicts,
            "readable": True,
            **schema,
            "warnings": warnings,
            "note": "File structure checked only; source claims are not independently verified.",
        }
    except (OSError, UnicodeError, csv.Error) as exc:
        return {
            "file": _display_path(path),
            "readable": False,
            "schema_type": "unreadable",
            "warnings": ["File could not be parsed"],
            "error": str(exc),
        }


def build_report(inspected: list[dict]) -> dict:
    """Summarise inspected files without treating mere readability as usability."""
    readable = sum(1 for item in inspected if item.get("readable"))
    rows = sum(item.get("data_rows", 0) for item in inspected)
    usable = sum(
        1 for item in inspected
        if item.get("readable")
        and item.get("data_rows", 0) > 0
        and item.get("schema_type") in SCHEMAS
        and not item.get("missing_required_columns")
        and item.get("malformed_rows", 0) == 0
        and not item.get("duplicate_headers")
        and not item.get("canonical_header_conflicts")
    )
    if usable:
        status_label = "ready_for_review"
    elif inspected:
        status_label = "needs_attention"
    else:
        status_label = "waiting_for_research_data"
    return {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "status": status_label,
        "scope": "Scheduled inventory and basic readability check of user-supplied CSV files.",
        "data_directory": "data/inbox",
        "csv_files_found": len(inspected),
        "readable_csv_files": readable,
        "structurally_usable_csv_files": usable,
        "total_data_rows": rows,
        "files": inspected,
        "limitations": [
            "No live Amazon demand, sales, rank, price or competition feed is connected.",
            "No supplier stock, price, delivery, returns or policy terms are verified.",
            "Search interest is not proof of Amazon demand or sales.",
            "This report does not create listings, place orders, change prices or contact customers.",
        ],
        "next_step": (
            "Review warnings and independently verify the evidence in structurally usable files."
            if usable
            else "Add non-empty CSV files matching a research template; no opportunity is inferred from absent or unrecognised data."
        ),
    }


def main() -> None:
    files = sorted(INBOX.glob("*.csv")) if INBOX.exists() else []
    inspected = [inspect_csv(path) for path in files]
    status = build_report(inspected)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(status, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(status, indent=2))


if __name__ == "__main__":
    main()
