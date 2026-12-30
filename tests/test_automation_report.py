import unittest

from automation_report import classify_headers


class AutomationReportTests(unittest.TestCase):
    def test_recognises_product_discovery_template(self):
        result = classify_headers(["product", "selling_price", "supplier_cost", "observed_at"])
        self.assertEqual(result["schema_type"], "product_discovery")
        self.assertEqual(result["missing_required_columns"], [])

    def test_flags_incomplete_supplier_template(self):
        result = classify_headers(["supplier_name", "product", "wholesale_price"])
        self.assertEqual(result["schema_type"], "supplier_offers")
        self.assertEqual(result["missing_required_columns"], ["shipping_cost"])

    def test_unrecognised_headers_are_not_usable(self):
        result = classify_headers(["random", "columns"])
        self.assertEqual(result["schema_type"], "unrecognised")


if __name__ == "__main__":
    unittest.main()
