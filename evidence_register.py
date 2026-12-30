"""Evidence register for user-supplied product research observations.

Records are organised and checked for completeness; sources are not fetched,
authenticated, or treated as proof that a claim is true.
"""
from __future__ import annotations

from datetime import datetime, timezone
from urllib.parse import urlparse

import pandas as pd


EVIDENCE_COLUMNS = [
    "product",
    "metric",
    "value",
    "unit",
    "source_type",
    "source_url",
    "observed_at",
    "notes",
]

ALIASES = {
    "product": ["product", "product_name", "name"],
    "metric": ["metric", "measure", "field"],
    "value": ["value", "metric_value", "observation"],
    "unit": ["unit", "units"],
    "source_type": ["source_type", "source", "evidence_type"],
    "source_url": ["source_url", "evidence_url", "url"],
    "observed_at": ["observed_at", "date_observed", "date", "checked_at"],
    "notes": ["notes", "comments", "details"],
}


def evidence_template() -> pd.DataFrame:
    """Return a blank evidence CSV template."""
    return pd.DataFrame(columns=EVIDENCE_COLUMNS)


def _valid_http_url(value: str) -> bool:
    parsed = urlparse(value)
    return parsed.scheme in {"http", "https"} and bool(parsed.netloc)


def analyse_evidence(frame: pd.DataFrame) -> pd.DataFrame:
    """Standardise evidence rows and flag missing or malformed provenance."""
    if frame is None or frame.empty:
        return pd.DataFrame(columns=EVIDENCE_COLUMNS + [
            "observed_date", "age_days", "freshness_status", "evidence_status"
        ])

    lookup = {
        str(column).strip().lower().replace(" ", "_").replace("-", "_"): column
        for column in frame.columns
    }
    result = pd.DataFrame(index=frame.index)

    for target, names in ALIASES.items():
        source = next((lookup[name] for name in names if name in lookup), None)
        result[target] = frame[source] if source is not None else ""

    for column in EVIDENCE_COLUMNS:
        result[column] = result[column].fillna("").astype(str).str.strip()

    result = result[result["product"].ne("") | result["metric"].ne("")].copy()
    if result.empty:
        return pd.DataFrame(columns=EVIDENCE_COLUMNS + [
            "observed_date", "age_days", "evidence_status"
        ])

    statuses = []
    parsed_dates = []
    ages = []
    today = datetime.now(timezone.utc).date()

    for _, row in result.iterrows():
        issues = []
        if not row["product"]:
            issues.append("Missing product")
        if not row["metric"]:
            issues.append("Missing metric")
        if not row["value"]:
            issues.append("Missing value")

        url = row["source_url"]
        if not url:
            issues.append("Missing source URL")
        elif not _valid_http_url(url):
            issues.append("Source URL must be HTTP or HTTPS")

        date_value = pd.to_datetime(row["observed_at"], errors="coerce", utc=True)
        if pd.isna(date_value):
            issues.append("Missing or invalid observation date")
            parsed_dates.append("")
            ages.append(pd.NA)
        else:
            observed_date = date_value.date()
            if observed_date > today:
                issues.append("Observation date is in the future")
            parsed_dates.append(observed_date.isoformat())
            ages.append((today - observed_date).days)

        statuses.append("; ".join(issues) if issues else "Complete — source still needs independent review")

    result["observed_date"] = parsed_dates
    result["age_days"] = ages
    result["freshness_status"] = [
        "Unknown" if pd.isna(age) or age < 0
        else "Fresh (0–7 days)" if age <= 7
        else "Ageing (8–30 days)" if age <= 30
        else "Stale (over 30 days)"
        for age in ages
    ]
    result["evidence_status"] = statuses
    return result.reset_index(drop=True)


def summarise_evidence(frame: pd.DataFrame) -> pd.DataFrame:
    """Summarise evidence coverage per product without treating it as verified."""
    evidence = analyse_evidence(frame)
    columns = [
        "product", "evidence_records", "complete_records",
        "records_needing_attention", "fresh_records", "ageing_records",
        "stale_records", "unknown_age_records", "distinct_metrics", "latest_observation",
    ]
    if evidence.empty:
        return pd.DataFrame(columns=columns)

    evidence["_product_key"] = evidence["product"].str.casefold().str.strip()
    summaries = []
    for _, group in evidence.groupby("_product_key", sort=False):
        valid_dates = pd.to_datetime(group["observed_date"], errors="coerce")
        complete = group["evidence_status"].eq(
            "Complete — source still needs independent review"
        )
        summaries.append({
            "product": group["product"].iloc[0],
            "evidence_records": len(group),
            "complete_records": int(complete.sum()),
            "records_needing_attention": int((~complete).sum()),
            "fresh_records": int(group["freshness_status"].eq("Fresh (0–7 days)").sum()),
            "ageing_records": int(group["freshness_status"].eq("Ageing (8–30 days)").sum()),
            "stale_records": int(group["freshness_status"].eq("Stale (over 30 days)").sum()),
            "unknown_age_records": int(group["freshness_status"].eq("Unknown").sum()),
            "distinct_metrics": int(group.loc[group["metric"].ne(""), "metric"].nunique()),
            "latest_observation": (
                valid_dates.max().date().isoformat() if valid_dates.notna().any() else ""
            ),
        })
    return pd.DataFrame(summaries, columns=columns)
