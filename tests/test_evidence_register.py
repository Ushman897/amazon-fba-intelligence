import unittest
from datetime import datetime, timezone

import pandas as pd

from evidence_register import analyse_evidence, evidence_template, summarise_evidence


class EvidenceRegisterTests(unittest.TestCase):
    def test_template_contains_provenance_fields(self):
        self.assertEqual(
            list(evidence_template().columns),
            ["product", "metric", "value", "unit", "source_type",
             "source_url", "observed_at", "notes"],
        )

    def test_complete_record_is_labelled_for_review_not_verified(self):
        frame = pd.DataFrame([{
            "Product": "Example item",
            "Metric": "Listed price",
            "Value": "19.99",
            "Unit": "GBP",
            "Source Type": "Public listing",
            "Source URL": "https://example.com/item",
            "Observed At": datetime.now(timezone.utc).date().isoformat(),
        }])
        row = analyse_evidence(frame).iloc[0]
        self.assertEqual(row["evidence_status"], "Complete — source still needs independent review")
        self.assertEqual(row["age_days"], 0)

    def test_missing_source_and_date_are_flagged(self):
        frame = pd.DataFrame([{"Product": "Example", "Metric": "Price", "Value": "12"}])
        row = analyse_evidence(frame).iloc[0]
        self.assertIn("Missing source URL", row["evidence_status"])
        self.assertIn("Missing or invalid observation date", row["evidence_status"])

    def test_non_http_source_is_rejected(self):
        frame = pd.DataFrame([{
            "Product": "Example", "Metric": "Price", "Value": "12",
            "Source URL": "javascript:alert(1)",
            "Observed At": "2026-01-01",
        }])
        row = analyse_evidence(frame).iloc[0]
        self.assertIn("Source URL must be HTTP or HTTPS", row["evidence_status"])


    def test_product_summary_counts_records_and_latest_date(self):
        frame = pd.DataFrame([
            {"Product": "Example", "Metric": "Price", "Value": "10",
             "Source URL": "https://example.com/a", "Observed At": "2026-12-28"},
            {"Product": "example", "Metric": "Reviews", "Value": "25",
             "Source URL": "https://example.com/b", "Observed At": "2026-12-29"},
            {"Product": "Example", "Metric": "Rank", "Value": "5"},
        ])
        summary = summarise_evidence(frame).iloc[0]
        self.assertEqual(summary["evidence_records"], 3)
        self.assertEqual(summary["complete_records"], 2)
        self.assertEqual(summary["records_needing_attention"], 1)
        self.assertEqual(summary["distinct_metrics"], 3)
        self.assertEqual(summary["latest_observation"], "2026-12-29")

    def test_freshness_bands_are_classified(self):
        today = datetime.now(timezone.utc).date()
        frame = pd.DataFrame([
            {"Product": "Example", "Metric": "Fresh", "Value": "1",
             "Source URL": "https://example.com/a", "Observed At": today.isoformat()},
            {"Product": "Example", "Metric": "Ageing", "Value": "2",
             "Source URL": "https://example.com/b", "Observed At": (today - pd.Timedelta(days=8)).isoformat()},
            {"Product": "Example", "Metric": "Stale", "Value": "3",
             "Source URL": "https://example.com/c", "Observed At": (today - pd.Timedelta(days=31)).isoformat()},
            {"Product": "Example", "Metric": "Unknown", "Value": "4"},
        ])
        result = analyse_evidence(frame)
        self.assertEqual(
            result["freshness_status"].tolist(),
            ["Fresh (0–7 days)", "Ageing (8–30 days)", "Stale (over 30 days)", "Unknown"],
        )

    def test_summary_counts_freshness_bands(self):
        today = datetime.now(timezone.utc).date()
        frame = pd.DataFrame([
            {"Product": "Example", "Metric": "A", "Value": "1",
             "Source URL": "https://example.com/a", "Observed At": today.isoformat()},
            {"Product": "Example", "Metric": "B", "Value": "2",
             "Source URL": "https://example.com/b", "Observed At": (today - pd.Timedelta(days=10)).isoformat()},
            {"Product": "Example", "Metric": "C", "Value": "3",
             "Source URL": "https://example.com/c", "Observed At": (today - pd.Timedelta(days=40)).isoformat()},
            {"Product": "Example", "Metric": "D", "Value": "4"},
        ])
        summary = summarise_evidence(frame).iloc[0]
        self.assertEqual(summary["fresh_records"], 1)
        self.assertEqual(summary["ageing_records"], 1)
        self.assertEqual(summary["stale_records"], 1)
        self.assertEqual(summary["unknown_age_records"], 1)

    def test_future_date_is_flagged(self):
        future = (datetime.now(timezone.utc).date().replace(year=datetime.now(timezone.utc).year + 1)).isoformat()
        frame = pd.DataFrame([{
            "Product": "Example", "Metric": "Price", "Value": "12",
            "Source URL": "https://example.com",
            "Observed At": future,
        }])
        row = analyse_evidence(frame).iloc[0]
        self.assertIn("Observation date is in the future", row["evidence_status"])


if __name__ == "__main__":
    unittest.main()
