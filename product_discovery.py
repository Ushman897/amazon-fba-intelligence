"""Evidence-led product candidate triage from user-supplied observations.

Scores are transparent prioritisation heuristics, not demand forecasts or
proof of product viability. No marketplace or supplier data is fetched.
"""
from __future__ import annotations

from urllib.parse import urlparse
import numpy as np
import pandas as pd

COLUMNS = [
    "product", "trend_keyword", "demand_evidence_type", "selling_price", "supplier_cost", "delivery_cost",
    "marketplace_fees", "other_unit_costs", "monthly_sales_estimate",
    "competitor_count", "source_url", "price_source_url", "demand_source_url", "competition_source_url", "observed_at", "notes",
]


def discovery_template() -> pd.DataFrame:
    return pd.DataFrame(columns=COLUMNS)


def _valid_url(value: object) -> bool:
    try:
        parsed = urlparse(str(value).strip())
        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            return False
        # Accessing .port also validates malformed and out-of-range port values.
        _ = parsed.port
        return True
    except Exception:
        return False


def analyse_discovery(frame: pd.DataFrame) -> pd.DataFrame:
    """Calculate economics and evidence completeness without inventing inputs."""
    output_columns = COLUMNS + [
        "estimated_unit_profit", "estimated_margin_percent",
        "evidence_age_days", "evidence_freshness", "duplicate_candidate", "evidence_complete", "triage_score",
        "triage_band", "profit_points", "freshness_points", "demand_points", "competition_points",
        "review_status", "valid_signal_source_count", "distinct_signal_source_count", "signal_source_host_count", "signal_source_coverage", "review_notes",
    ]
    if frame is None or frame.empty:
        return pd.DataFrame(columns=output_columns)

    lookup = {str(c).strip().lower().replace(" ", "_").replace("-", "_"): c for c in frame.columns}
    result = pd.DataFrame(index=frame.index)
    aliases = {
        "product": ["product", "product_name", "name"],
        "trend_keyword": ["trend_keyword", "search_keyword", "trend_term"],
        "demand_evidence_type": ["demand_evidence_type", "demand_type", "demand_source_type"],
        "selling_price": ["selling_price", "amazon_price", "marketplace_price"],
        "supplier_cost": ["supplier_cost", "wholesale_price", "product_cost"],
        "delivery_cost": ["delivery_cost", "shipping_cost", "supplier_delivery"],
        "marketplace_fees": ["marketplace_fees", "amazon_fees", "fees"],
        "other_unit_costs": ["other_unit_costs", "other_costs"],
        "monthly_sales_estimate": ["monthly_sales_estimate", "monthly_units", "monthly_sales"],
        "competitor_count": ["competitor_count", "competitors"],
        "source_url": ["source_url", "evidence_url", "url"],
        "price_source_url": ["price_source_url", "price_evidence_url"],
        "demand_source_url": ["demand_source_url", "demand_evidence_url"],
        "competition_source_url": ["competition_source_url", "competition_evidence_url"],
        "observed_at": ["observed_at", "date_observed", "checked_at"],
        "notes": ["notes", "comments"],
    }
    for target, names in aliases.items():
        source = next((lookup[n] for n in names if n in lookup), None)
        result[target] = frame[source] if source is not None else ""

    demand_aliases = {
        "marketplace sales data": "Marketplace sales data (unverified)",
        "marketplace sales data (unverified)": "Marketplace sales data (unverified)",
        "amazon sales data": "Marketplace sales data (unverified)",
        "third-party sales estimate": "Third-party sales estimate",
        "third party sales estimate": "Third-party sales estimate",
        "marketplace rank proxy": "Marketplace rank proxy",
        "best sellers rank": "Marketplace rank proxy",
        "bsr": "Marketplace rank proxy",
        "search interest": "Search interest",
        "google trends": "Search interest",
        "supplier claim": "Supplier claim",
        "other / unknown": "Other / unknown",
        "unknown": "Other / unknown",
        "": "Other / unknown",
    }
    raw_demand_type = result["demand_evidence_type"].fillna("").astype(str).str.strip()
    result["demand_evidence_type"] = raw_demand_type.map(
        lambda value: demand_aliases.get(value.casefold(), "Other / unknown")
    )
    result["product"] = result["product"].fillna("").astype(str).str.strip()
    result = result[result["product"].ne("")].copy()
    if result.empty:
        return pd.DataFrame(columns=output_columns)

    numeric = ["selling_price", "supplier_cost", "delivery_cost",
               "marketplace_fees", "other_unit_costs",
               "monthly_sales_estimate", "competitor_count"]
    for col in numeric:
        result[col] = pd.to_numeric(result[col], errors="coerce")
        # Infinite values are not valid observations and can distort scoring.
        result[col] = result[col].where(np.isfinite(result[col]), np.nan)

    for url_col in ["source_url", "price_source_url", "demand_source_url", "competition_source_url"]:
        result[url_col] = result[url_col].fillna("").astype(str).str.strip()
    result["observed_at"] = result["observed_at"].fillna("").astype(str).str.strip()
    result["notes"] = result["notes"].fillna("").astype(str).str.strip()

    duplicate_key = result["product"].astype(str).str.casefold().str.replace(r"\s+", " ", regex=True).str.strip()
    duplicate_flags = duplicate_key.duplicated(keep=False)

    profits, margins, ages, freshness, duplicates, complete_flags, scores, bands, all_notes = [], [], [], [], [], [], [], [], []
    source_counts, distinct_source_counts, source_host_counts, source_coverage, review_statuses = [], [], [], [], []
    profit_scores, freshness_scores, demand_scores, competition_scores = [], [], [], []
    today = pd.Timestamp.now(tz="UTC").normalize()
    for position, (_, row) in enumerate(result.iterrows()):
        issues = []
        is_duplicate = bool(duplicate_flags.iloc[position])
        if is_duplicate:
            issues.append("Duplicate product name in this import; consolidate or distinguish variants before scoring")
        required = ["selling_price", "supplier_cost", "delivery_cost",
                    "marketplace_fees", "other_unit_costs"]
        for col in required:
            if pd.isna(row[col]):
                issues.append(f"Missing {col.replace('_', ' ')}")
            elif row[col] < 0:
                issues.append(f"Negative {col.replace('_', ' ')}")
        if pd.notna(row["selling_price"]) and row["selling_price"] <= 0:
            issues.append("Selling price must be greater than zero")
        if not _valid_url(row["source_url"]):
            issues.append("Missing or invalid general evidence URL")
        signal_sources = [
            ("price", "price_source_url"),
            ("demand", "demand_source_url"),
            ("competition", "competition_source_url"),
        ]
        valid_signal_urls = [row[url_col] for _, url_col in signal_sources if _valid_url(row[url_col])]
        valid_signal_count = len(valid_signal_urls)
        # Compare normalised URL strings so trivial host-case/trailing-slash variants
        # cannot masquerade as independent evidence. URL distinctness is not trust.
        normalised_signal_urls = []
        for value in valid_signal_urls:
            parsed = urlparse(value)
            normalised_signal_urls.append((parsed.scheme.lower(), (parsed.hostname or "").lower(), parsed.port, (parsed.path or "/").rstrip("/") or "/", parsed.query, parsed.fragment))
        distinct_signal_count = len(set(normalised_signal_urls))
        signal_hosts = {(urlparse(value).hostname or "").lower() for value in valid_signal_urls}
        distinct_signal_host_count = len(signal_hosts)
        if valid_signal_count == 3 and distinct_signal_count < 3:
            issues.append("Price, demand and competition evidence URLs must be distinct")
        for label, url_col in signal_sources:
            if not _valid_url(row[url_col]):
                issues.append(f"Missing or invalid {label} evidence URL")
        date = pd.to_datetime(row["observed_at"], utc=True, errors="coerce")
        age = (today - date.normalize()).days if not pd.isna(date) else None
        if age is None:
            issues.append("Missing or invalid observation date")
        elif age < 0:
            issues.append("Observation date is in the future")
        if row["demand_evidence_type"] == "Other / unknown":
            issues.append("Demand evidence type is unknown; identify whether the estimate is sales data, a proxy or an unverified claim")
        if pd.isna(row["monthly_sales_estimate"]) or row["monthly_sales_estimate"] < 0:
            issues.append("Missing or invalid monthly demand estimate")
        elif not float(row["monthly_sales_estimate"]).is_integer():
            issues.append("Monthly demand estimate must be a whole number of units")
        if pd.isna(row["competitor_count"]) or row["competitor_count"] < 0:
            issues.append("Missing or invalid competitor count")
        elif not float(row["competitor_count"]).is_integer():
            issues.append("Competitor count must be a whole number")

        valid_costs = all(pd.notna(row[c]) and row[c] >= 0 for c in required)
        valid_price = pd.notna(row["selling_price"]) and row["selling_price"] > 0
        profit = (row["selling_price"] - sum(row[c] for c in required[1:])) if valid_costs and valid_price else None
        margin = (profit / row["selling_price"] * 100) if profit is not None else None

        freshness_label = "Unknown" if age is None or age < 0 else "Fresh (0–7 days)" if age <= 7 else "Ageing (8–30 days)" if age <= 30 else "Stale (over 30 days)"
        if age is not None and age > 30:
            issues.append("Evidence is over 30 days old; refresh before relying on it")
        complete = not issues
        if complete:
            review_status = "Ready for manual verification"
        elif is_duplicate:
            review_status = "Blocked - duplicate product name"
        elif age is not None and age > 30:
            review_status = "Blocked - refresh stale evidence"
        elif any("evidence URL" in issue or "general evidence URL" in issue for issue in issues):
            review_status = "Blocked - complete source links"
        elif any("selling price" in issue or "cost" in issue for issue in issues):
            review_status = "Blocked - fix price or cost inputs"
        else:
            review_status = "Blocked - complete or correct research inputs"
        # Conservative, explainable triage: profit (max 40), freshness (max 25),
        # observed demand (max 20), and competition (max 15). No sales claim is inferred.
        score = None
        band = "Insufficient evidence"
        profit_points = freshness_points = demand_points = competition_points = None
        if complete:
            profit_points = round(max(0, min(40, (margin or 0) * 0.8)), 1)
            freshness_points = round(max(0, 25 - age * 0.5), 1)
            if row["demand_evidence_type"] in {"Marketplace sales data (unverified)", "Third-party sales estimate"}:
                demand_points = round(max(0, min(20, row["monthly_sales_estimate"] / 10)), 1)
            else:
                # Search interest, rank proxies and supplier claims are not sales
                # observations, so they cannot contribute demand points.
                demand_points = 0.0
            competition_points = round(max(0, 15 - row["competitor_count"] * 0.3), 1)
            score = round(profit_points + freshness_points + demand_points + competition_points, 1)
            band = "Review further" if score >= 60 else "Weak / investigate"
            if profit is not None and profit <= 0:
                band = "Unprofitable on supplied inputs"
        profits.append(round(profit, 2) if profit is not None else pd.NA)
        margins.append(round(margin, 1) if margin is not None else pd.NA)
        ages.append(age if age is not None else pd.NA)
        freshness.append(freshness_label)
        duplicates.append(is_duplicate)
        complete_flags.append(complete)
        scores.append(score if score is not None else pd.NA)
        bands.append(band)
        notes_text = "; ".join(issues) if issues else "Inputs complete; independently verify every source and estimate"
        if row["demand_evidence_type"] in {"Marketplace rank proxy", "Search interest", "Supplier claim"}:
            notes_text += "; this demand source is a proxy or claim, not sales evidence, so it receives 0 demand points"
        elif row["demand_evidence_type"] in {"Marketplace sales data (unverified)", "Third-party sales estimate"}:
            notes_text += "; demand points use an unverified supplied sales estimate and are not verified marketplace sales"
        if valid_signal_count == 3 and distinct_signal_host_count < 3:
            notes_text += "; all signal links share a host, so independent corroboration is not established"
        all_notes.append(notes_text)
        source_counts.append(valid_signal_count)
        distinct_source_counts.append(distinct_signal_count)
        source_host_counts.append(distinct_signal_host_count)
        source_coverage.append(f"{valid_signal_count}/3 signal sources have valid URL formats")
        review_statuses.append(review_status)
        profit_scores.append(profit_points if profit_points is not None else pd.NA)
        freshness_scores.append(freshness_points if freshness_points is not None else pd.NA)
        demand_scores.append(demand_points if demand_points is not None else pd.NA)
        competition_scores.append(competition_points if competition_points is not None else pd.NA)

    result["estimated_unit_profit"] = profits
    result["estimated_margin_percent"] = margins
    result["evidence_age_days"] = ages
    result["evidence_freshness"] = freshness
    result["duplicate_candidate"] = duplicates
    result["evidence_complete"] = complete_flags
    result["triage_score"] = scores
    result["triage_band"] = bands
    result["profit_points"] = profit_scores
    result["freshness_points"] = freshness_scores
    result["demand_points"] = demand_scores
    result["competition_points"] = competition_scores
    result["review_status"] = review_statuses
    result["demand_evidence_type"] = result["demand_evidence_type"]
    result["valid_signal_source_count"] = source_counts
    result["distinct_signal_source_count"] = distinct_source_counts
    result["signal_source_host_count"] = source_host_counts
    result["signal_source_coverage"] = source_coverage
    result["review_notes"] = all_notes
    return result[output_columns].reset_index(drop=True)

def summarise_product_discovery(candidates: pd.DataFrame) -> dict:
    """Summarise evidence quality and blockers without ranking products."""
    if candidates is None or candidates.empty:
        return {
            "total_candidates": 0,
            "assessable_candidates": 0,
            "blocked_candidates": 0,
            "freshness_counts": {},
            "source_coverage_counts": {},
            "source_host_counts": {},
            "demand_evidence_counts": {},
            "issue_counts": {},
        }

    complete = candidates.get("evidence_complete", pd.Series(False, index=candidates.index)).fillna(False).astype(bool)
    freshness = candidates.get("evidence_freshness", pd.Series("Unknown", index=candidates.index)).fillna("Unknown")
    coverage = candidates.get("valid_signal_source_count", pd.Series(0, index=candidates.index)).fillna(0)
    demand_types = candidates.get("demand_evidence_type", pd.Series("Other / unknown", index=candidates.index)).fillna("Other / unknown")
    host_counts = candidates.get("signal_source_host_count", pd.Series(0, index=candidates.index)).fillna(0)
    issue_counts = {}
    notes = candidates.get("review_notes", pd.Series("", index=candidates.index)).fillna("").astype(str)
    for note in notes[~complete]:
        for issue in note.split("; "):
            issue = issue.strip()
            if issue:
                issue_counts[issue] = issue_counts.get(issue, 0) + 1

    return {
        "total_candidates": int(len(candidates)),
        "assessable_candidates": int(complete.sum()),
        "blocked_candidates": int((~complete).sum()),
        "freshness_counts": {str(k): int(v) for k, v in freshness.value_counts(dropna=False).items()},
        "source_coverage_counts": {
            f"{int(k)}/3 valid signal URLs": int(v)
            for k, v in coverage.value_counts(dropna=False).sort_index().items()
        },
        "source_host_counts": {str(int(k)) + " distinct hosts": int(v) for k, v in host_counts.value_counts(dropna=False).sort_index().items()},
        "demand_evidence_counts": {str(k): int(v) for k, v in demand_types.value_counts(dropna=False).items()},
        "issue_counts": dict(sorted(issue_counts.items(), key=lambda item: (-item[1], item[0]))),
    }
