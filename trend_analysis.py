"""Analyse manually exported Google Trends interest observations.

This measures relative search interest only, never sales, units, revenue, or Amazon demand.
"""
from __future__ import annotations
import numpy as np
import pandas as pd

TEMPLATE_COLUMNS = ["keyword", "observed_at", "interest_index", "region", "source_url"]

def trends_template() -> pd.DataFrame:
    return pd.DataFrame(columns=TEMPLATE_COLUMNS)


def is_normalised_trends_frame(frame: pd.DataFrame) -> bool:
    """Return whether a CSV frame has the minimum normalised trend fields.

    Accept the same common aliases as analyse_trends so the app does not
    mistakenly send a normalised CSV through the raw Google Trends parser.
    """
    if frame is None:
        return False
    columns = {
        str(column).strip().lower().replace(" ", "_").replace("-", "_")
        for column in frame.columns
    }
    aliases = {
        "keyword": {"keyword", "search_term", "query", "product"},
        "observed_at": {"observed_at", "date", "week", "month"},
        "interest_index": {"interest_index", "interest", "search_interest", "value"},
    }
    return all(columns & choices for choices in aliases.values())

def analyse_trends(frame: pd.DataFrame) -> pd.DataFrame:
    columns = ["keyword", "region", "observations", "first_observed", "latest_observed",
               "first_interest", "latest_interest", "change_points", "direction",
               "source_url", "review_notes"]
    if frame is None or frame.empty:
        return pd.DataFrame(columns=columns)
    lookup = {str(c).strip().lower().replace(" ", "_").replace("-", "_"): c for c in frame.columns}
    aliases = {
        "keyword": ["keyword", "search_term", "query", "product"],
        "observed_at": ["observed_at", "date", "week", "month"],
        "interest_index": ["interest_index", "interest", "search_interest", "value"],
        "region": ["region", "geo", "country"],
        "source_url": ["source_url", "url", "evidence_url"],
    }
    data = pd.DataFrame(index=frame.index)
    for target, choices in aliases.items():
        source = next((lookup[x] for x in choices if x in lookup), None)
        data[target] = frame[source] if source is not None else ""
    data["keyword"] = data["keyword"].fillna("").astype(str).str.strip()
    data = data[data["keyword"].ne("")].copy()
    if data.empty:
        return pd.DataFrame(columns=columns)
    data["observed_at"] = pd.to_datetime(data["observed_at"], errors="coerce", utc=True)
    data["interest_index"] = pd.to_numeric(data["interest_index"], errors="coerce")
    data["interest_index"] = data["interest_index"].where(
        np.isfinite(data["interest_index"]) & data["interest_index"].between(0, 100), np.nan)
    data["region"] = data["region"].fillna("").astype(str).str.strip()
    data["source_url"] = data["source_url"].fillna("").astype(str).str.strip()
    output = []
    for keyword, group in data.groupby("keyword", sort=True):
        valid = group.dropna(subset=["observed_at", "interest_index"]).sort_values("observed_at")
        valid = valid.groupby("observed_at", as_index=False).agg(
            interest_index=("interest_index", "mean"),
            region=("region", "last"), source_url=("source_url", "last"))
        urls = [u for u in valid["source_url"] if u.startswith(("https://", "http://"))]
        region = next((v for v in valid["region"] if v), "")
        if len(valid) < 2:
            output.append({
                "keyword": keyword, "region": region, "observations": len(valid),
                "first_observed": valid["observed_at"].min() if len(valid) else pd.NaT,
                "latest_observed": valid["observed_at"].max() if len(valid) else pd.NaT,
                "first_interest": valid["interest_index"].iloc[0] if len(valid) else pd.NA,
                "latest_interest": valid["interest_index"].iloc[-1] if len(valid) else pd.NA,
                "change_points": pd.NA, "direction": "Insufficient observations",
                "source_url": urls[-1] if urls else "",
                "review_notes": "At least two valid dated observations are required; search interest is not sales data."})
            continue
        first, latest = float(valid["interest_index"].iloc[0]), float(valid["interest_index"].iloc[-1])
        change = round(latest - first, 1)
        direction = "Rising" if change > 2 else "Falling" if change < -2 else "Broadly stable"
        output.append({
            "keyword": keyword, "region": region, "observations": len(valid),
            "first_observed": valid["observed_at"].iloc[0], "latest_observed": valid["observed_at"].iloc[-1],
            "first_interest": first, "latest_interest": latest, "change_points": change,
            "direction": direction, "source_url": urls[-1] if urls else "",
            "review_notes": "Relative Google search interest only; not Amazon searches, sales volume, or a demand forecast."})
    return pd.DataFrame(output, columns=columns)


def parse_google_trends_export(frame: pd.DataFrame, source_url: str = "https://trends.google.com/trends/") -> pd.DataFrame:
    """Convert a raw Google Trends CSV (read with header=None) into long-form observations.

    Google Trends exports commonly contain a metadata row, then a header such as
    'Week,search term' or 'Date,term A,term B'. The parser locates that header
    rather than assuming a fixed number of metadata rows.
    """
    if frame is None or frame.empty:
        return trends_template()

    raw = frame.copy().fillna("")
    header_index = None
    for index, row in raw.iterrows():
        first = str(row.iloc[0]).strip().casefold()
        if first in {"week", "date", "month", "day"} and len(row) > 1:
            header_index = index
            break
    if header_index is None:
        raise ValueError(
            "Could not find a Google Trends date header. Export the Interest over time CSV "
            "and upload the original file without editing it."
        )

    headers = [str(value).strip() for value in raw.iloc[header_index].tolist()]
    if len(headers) < 2 or not headers[0]:
        raise ValueError("The Google Trends CSV does not contain any search-term columns.")

    body = raw.iloc[header_index + 1:].copy()
    body.columns = headers
    date_column = headers[0]
    terms = [term for term in headers[1:] if term]
    if not terms:
        raise ValueError("No search terms were found in the Google Trends CSV.")

    records = []
    for _, row in body.iterrows():
        observed_at = str(row.get(date_column, "")).strip()
        if not observed_at:
            continue
        for term in terms:
            raw_value = str(row.get(term, "")).strip()
            if not raw_value or raw_value.casefold() in {"<1", "not enough data"}:
                continue
            records.append({
                "keyword": term,
                "observed_at": observed_at,
                "interest_index": raw_value,
                "region": "Worldwide / export setting",
                "source_url": source_url,
            })

    if not records:
        raise ValueError("The Google Trends CSV contained no usable dated interest values.")
    result = pd.DataFrame(records, columns=TEMPLATE_COLUMNS)
    result["interest_index"] = pd.to_numeric(result["interest_index"], errors="coerce")
    result = result.dropna(subset=["interest_index"])
    if result.empty:
        raise ValueError("The Google Trends CSV contained no numeric interest values.")
    return result


def attach_trend_signals(candidates: pd.DataFrame, trend_summary: pd.DataFrame) -> pd.DataFrame:
    """Attach trend summaries by exact normalised keyword; never changes candidate scores."""
    output = candidates.copy()
    added = {
        "trend_direction": "No exact keyword match",
        "trend_change_points": pd.NA,
        "trend_latest_interest": pd.NA,
        "trend_observations": pd.NA,
        "trend_region": "",
        "trend_review_notes": "No matching search-interest keyword supplied.",
    }
    for column, default in added.items():
        output[column] = default
    if output.empty or trend_summary is None or trend_summary.empty:
        return output

    def normalise(value: object) -> str:
        return "".join(character for character in str(value).casefold() if character.isalnum())

    # A dedicated trend_keyword is preferred; product name is a fallback.
    keys = output["trend_keyword"] if "trend_keyword" in output.columns else output.get("product", pd.Series("", index=output.index))
    lookup = {}
    for _, row in trend_summary.iterrows():
        key = normalise(row.get("keyword", ""))
        if key and key not in lookup:
            lookup[key] = row

    for index, value in keys.items():
        summary = lookup.get(normalise(value))
        if summary is None:
            continue
        output.at[index, "trend_direction"] = summary.get("direction", "Unknown")
        output.at[index, "trend_change_points"] = summary.get("change_points", pd.NA)
        output.at[index, "trend_latest_interest"] = summary.get("latest_interest", pd.NA)
        output.at[index, "trend_observations"] = summary.get("observations", pd.NA)
        output.at[index, "trend_region"] = summary.get("region", "")
        output.at[index, "trend_review_notes"] = (
            "Google search-interest context only; not Amazon demand or sales evidence. "
            "Trend signals do not alter the product triage score."
        )
    return output
