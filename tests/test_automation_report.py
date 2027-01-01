import unittest

from automation_report import build_report, classify_headers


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

    def test_unreadable_file_needs_attention(self):
        report = build_report([{
            "readable": False, "data_rows": 0, "schema_type": "unreadable",
            "missing_required_columns": [],
        }])
        self.assertEqual(report["status"], "needs_attention")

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
