import unittest

import pandas as pd

from supplier_analysis import analyse_supplier_offers, supplier_template


class SupplierAnalysisTests(unittest.TestCase):
    def test_template_has_expected_columns(self):
        self.assertIn("supplier_name", supplier_template().columns)
        self.assertIn("blind_shipping_confirmed", supplier_template().columns)

    def test_complete_offer_is_flagged_for_manual_verification(self):
        frame = pd.DataFrame([{
            "supplier": "Example Supplier",
            "product": "Desk organiser",
            "product_url": "https://supplier.example/product/1",
            "wholesale_price": 8.50,
            "shipping_cost": 2.00,
            "destination": "United Kingdom",
            "dispatch_days": 3,
            "stock_status": "In stock (supplier stated)",
            "dropshipping_terms": "Supplier states direct fulfilment available",
            "blind_shipping_confirmed": "yes",
            "returns_policy_url": "https://supplier.example/returns",
            "observed_at": "2026-12-29",
            "source_url": "https://supplier.example/product/1",
        }])
        result = analyse_supplier_offers(frame)
        self.assertEqual(result.loc[0, "landed_supplier_cost"], 10.50)
        self.assertEqual(result.loc[0, "review_status"], "Ready for manual verification")
        self.assertIn("does not verify", result.loc[0, "review_notes"].lower()) is False

    def test_missing_details_are_flagged(self):
        result = analyse_supplier_offers(pd.DataFrame([{"product": "Unknown item"}]))
        self.assertEqual(result.loc[0, "review_status"], "Needs review")
        self.assertIn("Missing supplier name", result.loc[0, "review_notes"])
        self.assertIn("Missing or invalid wholesale price", result.loc[0, "review_notes"])

    def test_negative_cost_is_flagged(self):
        frame = pd.DataFrame([{
            "supplier_name": "Supplier",
            "product": "Item",
            "product_url": "https://supplier.example/item",
            "wholesale_price": -2,
            "shipping_cost": 0,
            "destination": "UK",
            "estimated_dispatch_days": 2,
            "stock_status": "Unknown",
            "dropshipping_terms": "Unconfirmed",
            "blind_shipping_confirmed": "no",
            "returns_policy_url": "https://supplier.example/returns",
            "observed_at": "2026-12-29",
            "source_url": "https://supplier.example/item",
        }])
        result = analyse_supplier_offers(frame)
        self.assertEqual(result.loc[0, "review_status"], "Needs review")
        self.assertIn("Missing or invalid wholesale price", result.loc[0, "review_notes"])


if __name__ == "__main__":
    unittest.main()
