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


def inspect_csv(path: Path) -> dict:
    try:
        with path.open("r", encoding="utf-8-sig", newline="") as handle:
            reader = csv.reader(handle)
            headers = next(reader, [])
            rows = sum(1 for _ in reader)
        return {
            "file": str(path.relative_to(ROOT)),
            "headers": headers,
            "data_rows": rows,
            "readable": True,
            "note": "File inventoried only; source claims are not independently verified.",
        }
    except (OSError, UnicodeError, csv.Error) as exc:
        return {
            "file": str(path.relative_to(ROOT)),
            "readable": False,
            "error": str(exc),
        }


def main() -> None:
    files = sorted(INBOX.glob("*.csv")) if INBOX.exists() else []
    inspected = [inspect_csv(path) for path in files]
    readable = sum(1 for item in inspected if item.get("readable"))
    rows = sum(item.get("data_rows", 0) for item in inspected)
    status = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "status": "ready_for_review" if readable else "waiting_for_research_data",
        "scope": "Scheduled inventory and basic readability check of user-supplied CSV files.",
        "data_directory": "data/inbox",
        "csv_files_found": len(files),
        "readable_csv_files": readable,
        "total_data_rows": rows,
        "files": inspected,
        "limitations": [
            "No live Amazon demand, sales, rank, price or competition feed is connected.",
            "No supplier stock, price, delivery, returns or policy terms are verified.",
            "Search interest is not proof of Amazon demand or sales.",
            "This report does not create listings, place orders, change prices or contact customers.",
        ],
        "next_step": (
            "Add properly sourced CSV observations to data/inbox for inventory checks."
            if readable
            else "Add sourced research CSV files to data/inbox; no opportunity is inferred when data is absent."
        ),
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(status, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(status, indent=2))


if __name__ == "__main__":
    main()
