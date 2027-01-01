import tempfile
import unittest
from pathlib import Path

from automation_report import build_report, classify_headers, inspect_csv


class AutomationReportTests(unittest.TestCase):
    def test_recognises_product_discovery_template(self):
        result = classify_headers([
            "product", "selling_price", "supplier_cost", "delivery_cost",
            "marketplace_fees", "other_unit_costs", "monthly_sales_estimate",
            "competitor_count", "demand_evidence_type", "source_url", "price_source_url",
            "demand_source_url", "competition_source_url", "observed_at",
        ])
        self.assertEqual(result["schema_type"], "product_discovery")
        self.assertEqual(result["missing_required_columns"], [])


    def test_product_template_without_demand_type_is_incomplete(self):
        result = classify_headers([
            "product", "selling_price", "supplier_cost", "delivery_cost",
            "marketplace_fees", "other_unit_costs", "monthly_sales_estimate",
            "competitor_count", "source_url", "price_source_url",
            "demand_source_url", "competition_source_url", "observed_at",
        ])
        self.assertEqual(result["schema_type"], "product_discovery")
        self.assertEqual(result["missing_required_columns"], ["demand_evidence_type"])

    def test_flags_incomplete_supplier_template(self):
        result = classify_headers([
            "supplier_name", "product", "product_url", "wholesale_price",
            "destination", "estimated_dispatch_days", "stock_status",
            "dropshipping_terms", "blind_shipping_confirmed", "returns_policy_url",
            "observed_at", "source_url",
        ])
        self.assertEqual(result["schema_type"], "supplier_offers")
        self.assertEqual(result["missing_required_columns"], ["shipping_cost"])

    def test_classifies_hyphenated_alias_headers(self):
        result = classify_headers([
            "product-name", "amazon-price", "product-cost", "shipping-cost",
            "amazon-fees", "other-costs", "monthly-units", "competitors",
            "demand-type", "evidence-url", "price-evidence-url",
            "demand-evidence-url", "competition-evidence-url", "date-observed",
        ])
        self.assertEqual(result["schema_type"], "product_discovery")
        self.assertEqual(result["missing_required_columns"], [])

    def test_recognises_product_discovery_alias_headers(self):
        result = classify_headers([
            "product_name", "amazon_price", "product_cost", "shipping_cost",
            "amazon_fees", "other_costs", "monthly_units", "competitors",
            "demand_type", "evidence_url", "price_evidence_url",
            "demand_evidence_url", "competition_evidence_url", "date_observed",
        ])
        self.assertEqual(result["schema_type"], "product_discovery")
        self.assertEqual(result["missing_required_columns"], [])

    def test_recognises_supplier_alias_headers(self):
        result = classify_headers([
            "vendor", "item", "listing_url", "supplier_price", "postage",
            "ship_to", "lead_time_days", "availability", "fulfilment_terms",
            "neutral_packaging_confirmed", "return_policy", "checked_at", "source",
        ])
        self.assertEqual(result["schema_type"], "supplier_offers")
        self.assertEqual(result["missing_required_columns"], [])

    def test_recognises_search_trend_alias_headers(self):
        result = classify_headers([
            "search_term", "date", "interest", "geo", "evidence_url",
        ])
        self.assertEqual(result["schema_type"], "search_trends")
        self.assertEqual(result["missing_required_columns"], [])

    def test_unrecognised_headers_are_not_usable(self):
        result = classify_headers(["random", "columns"])
        self.assertEqual(result["schema_type"], "unrecognised")

    def test_readable_but_unrecognised_file_needs_attention(self):
        report = build_report([{
            "readable": True, "data_rows": 4, "schema_type": "unrecognised",
            "missing_required_columns": [],
        }])
        self.assertEqual(report["status"], "needs_attention")
        self.assertEqual(report["structurally_usable_csv_files"], 0)

    def test_empty_valid_template_is_not_ready_for_review(self):
        report = build_report([{
            "readable": True, "data_rows": 0, "schema_type": "product_discovery",
            "missing_required_columns": [],
        }])
        self.assertEqual(report["status"], "needs_attention")

    def test_conflicting_alias_columns_prevent_file_from_being_usable(self):
        report = build_report([{
            "readable": True, "data_rows": 2, "malformed_rows": 0,
            "canonical_header_conflicts": [
                {"field": "selling_price", "headers": ["selling_price", "amazon_price"]}
            ],
            "schema_type": "product_discovery", "missing_required_columns": [],
        }])
        self.assertEqual(report["status"], "needs_attention")
        self.assertEqual(report["structurally_usable_csv_files"], 0)

    def test_inspect_csv_flags_two_aliases_for_same_field(self):
        headers = [
            "product", "selling_price", "amazon_price", "supplier_cost",
            "delivery_cost", "marketplace_fees", "other_unit_costs",
            "monthly_sales_estimate", "competitor_count", "demand_evidence_type",
            "source_url", "price_source_url", "demand_source_url",
            "competition_source_url", "observed_at",
        ]
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "conflicting_aliases.csv"
            path.write_text(",".join(headers) + "\n" + ",".join(["x"] * len(headers)) + "\n", encoding="utf-8")
            result = inspect_csv(path)
        self.assertEqual(
            result["canonical_header_conflicts"],
            [{"field": "selling_price", "headers": ["selling_price", "amazon_price"]}],
        )
        self.assertTrue(any("Multiple columns map to selling_price" in warning for warning in result["warnings"]))

    def test_duplicate_normalised_headers_prevent_file_from_being_usable(self):
        report = build_report([{
            "readable": True, "data_rows": 3, "malformed_rows": 0,
            "duplicate_headers": ["selling_price"],
            "schema_type": "product_discovery", "missing_required_columns": [],
        }])
        self.assertEqual(report["status"], "needs_attention")
        self.assertEqual(report["structurally_usable_csv_files"], 0)

    def test_inspect_csv_flags_duplicate_headers_after_normalisation(self):
        headers = [
            "product", "selling_price", "Selling Price", "supplier_cost",
            "delivery_cost", "marketplace_fees", "other_unit_costs",
            "monthly_sales_estimate", "competitor_count", "demand_evidence_type",
            "source_url", "price_source_url", "demand_source_url",
            "competition_source_url", "observed_at",
        ]
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "duplicate_headers.csv"
            path.write_text(",".join(headers) + "\n" + ",".join(["x"] * len(headers)) + "\n", encoding="utf-8")
            result = inspect_csv(path)
        self.assertEqual(result["duplicate_headers"], ["selling_price"])
        self.assertTrue(any("Duplicate header" in warning for warning in result["warnings"]))

    def test_malformed_rows_prevent_file_from_being_usable(self):
        report = build_report([{
            "readable": True, "data_rows": 3, "malformed_rows": 1,
            "schema_type": "product_discovery", "missing_required_columns": [],
        }])
        self.assertEqual(report["status"], "needs_attention")
        self.assertEqual(report["structurally_usable_csv_files"], 0)

    def test_unreadable_file_needs_attention(self):
        report = build_report([{
            "readable": False, "data_rows": 0, "schema_type": "unreadable",
            "missing_required_columns": [],
        }])
        self.assertEqual(report["status"], "needs_attention")


    def test_inspect_csv_ignores_blank_rows_and_flags_wrong_width(self):
        headers = [
            "product", "selling_price", "supplier_cost", "delivery_cost",
            "marketplace_fees", "other_unit_costs", "monthly_sales_estimate",
            "competitor_count", "demand_evidence_type", "source_url", "price_source_url",
            "demand_source_url", "competition_source_url", "observed_at",
        ]
        valid_row = ["Widget", "10", "3", "1", "2", "0", "50", "4",
                     "Third-party sales estimate", "https://a.example",
                     "https://b.example", "https://c.example", "https://d.example", "2027-01-01"]
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "research.csv"
            path.write_text(
                ",".join(headers) + "\n" + ",".join(valid_row) + "\n\nshort,row\n",
                encoding="utf-8",
            )
            result = inspect_csv(path)
        self.assertTrue(result["readable"])
        self.assertEqual(result["data_rows"], 2)
        self.assertEqual(result["blank_rows"], 1)
        self.assertEqual(result["malformed_rows"], 1)
        self.assertTrue(any("different number of fields" in warning for warning in result["warnings"]))

    def test_inspect_csv_recognises_raw_google_trends_export_with_metadata(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "trends.csv"
            path.write_text(
                "Category: All categories\n"
                "Week,desk organiser,storage basket\n"
                "2026-12-06,45,20\n"
                "2026-12-13,52,24\n",
                encoding="utf-8",
            )
            result = inspect_csv(path)
        self.assertTrue(result["readable"])
        self.assertEqual(result["schema_type"], "search_trends")
        self.assertEqual(result["schema_format"], "google_trends_raw_export")
        self.assertEqual(result["metadata_rows_before_header"], 1)
        self.assertEqual(result["data_rows"], 2)
        self.assertEqual(result["malformed_rows"], 0)

    def test_inspect_csv_recognises_raw_google_trends_export_without_metadata(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "trends.csv"
            path.write_text(
                "Week,desk organiser\n"
                "2026-12-06,45\n"
                "2026-12-13,52\n",
                encoding="utf-8",
            )
            result = inspect_csv(path)
        self.assertEqual(result["schema_type"], "search_trends")
        self.assertEqual(result["schema_format"], "google_trends_raw_export")
        self.assertEqual(result["metadata_rows_before_header"], 0)
        self.assertEqual(result["data_rows"], 2)

    def test_inspect_csv_reports_strict_csv_parse_error(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "broken.csv"
            path.write_text('a,b\n"unfinished,value\n', encoding="utf-8")
            result = inspect_csv(path)
        self.assertFalse(result["readable"])
        self.assertEqual(result["schema_type"], "unreadable")

    def test_no_files_waits_for_research_data(self):
        report = build_report([])
        self.assertEqual(report["status"], "waiting_for_research_data")

    def test_valid_nonempty_template_is_ready_for_review(self):
        report = build_report([{
            "readable": True, "data_rows": 3, "schema_type": "product_discovery",
            "missing_required_columns": [],
        }])
        self.assertEqual(report["status"], "ready_for_review")
        self.assertEqual(report["structurally_usable_csv_files"], 1)


if __name__ == "__main__":
    unittest.main()
