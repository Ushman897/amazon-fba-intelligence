import unittest

import pandas as pd

from supplier_analysis import add_supplier_comparison_context, analyse_supplier_offers, match_supplier_offers_to_candidates, supplier_template, summarise_supplier_readiness


class SupplierAnalysisTests(unittest.TestCase):
    def test_template_has_expected_columns(self):
        self.assertIn("supplier_name", supplier_template().columns)
        self.assertIn("blind_shipping_confirmed", supplier_template().columns)

    def test_spaced_and_hyphenated_headers_are_normalised(self):
        frame = pd.DataFrame([{
            "supplier-name": "Example Supplier", "product-name": "Desk organiser",
            "product-url": "https://supplier.example/product/1", "wholesale-price": 8,
            "shipping-cost": 2, "destination": "UK", "dispatch-days": 3,
            "stock-status": "In stock", "dropshipping-terms": "Direct fulfilment stated",
            "blind-shipping-confirmed": "yes", "returns-policy-url": "https://supplier.example/returns",
            "observed-at": "2026-12-31", "source-url": "https://supplier.example/item",
        }])
        result = analyse_supplier_offers(frame).iloc[0]
        self.assertEqual(result["supplier_name"], "Example Supplier")
        self.assertEqual(result["review_status"], "Ready for manual verification")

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

    def test_infinite_supplier_cost_is_rejected(self):
        frame = pd.DataFrame([{
            "supplier_name": "Supplier",
            "product": "Item",
            "product_url": "https://supplier.example/item",
            "wholesale_price": float("inf"),
            "shipping_cost": 2,
            "destination": "UK",
            "estimated_dispatch_days": 2,
            "stock_status": "In stock",
            "dropshipping_terms": "Direct fulfilment stated",
            "blind_shipping_confirmed": "yes",
            "returns_policy_url": "https://supplier.example/returns",
            "observed_at": "2026-12-30",
            "source_url": "https://supplier.example/item",
        }])
        result = analyse_supplier_offers(frame)
        self.assertEqual(result.loc[0, "review_status"], "Needs review")
        self.assertIn("Missing or invalid wholesale price", result.loc[0, "review_notes"])
        self.assertTrue(pd.isna(result.loc[0, "landed_supplier_cost"]))

    def test_stale_supplier_evidence_is_flagged(self):
        frame = pd.DataFrame([{
            "supplier_name": "Supplier",
            "product": "Item",
            "product_url": "https://supplier.example/item",
            "wholesale_price": 5,
            "shipping_cost": 2,
            "destination": "UK",
            "estimated_dispatch_days": 2,
            "stock_status": "In stock",
            "dropshipping_terms": "Direct fulfilment stated",
            "blind_shipping_confirmed": "yes",
            "returns_policy_url": "https://supplier.example/returns",
            "observed_at": "2026-10-01",
            "source_url": "https://supplier.example/item",
        }])
        result = analyse_supplier_offers(frame)
        self.assertEqual(result.loc[0, "evidence_freshness"], "Stale (over 30 days)")
        self.assertEqual(result.loc[0, "review_status"], "Needs review")
        self.assertIn("over 30 days old", result.loc[0, "review_notes"])

    def test_stock_status_variants_are_flagged_as_unavailable(self):
        for status in ("out-of-stock", "Sold out", "not available", "No stock"):
            with self.subTest(status=status):
                frame = pd.DataFrame([{
                    "supplier_name": "Supplier",
                    "product": "Item",
                    "product_url": "https://supplier.example/item",
                    "wholesale_price": 5,
                    "shipping_cost": 2,
                    "destination": "UK",
                    "estimated_dispatch_days": 2,
                    "stock_status": status,
                    "dropshipping_terms": "Direct fulfilment stated",
                    "blind_shipping_confirmed": "yes",
                    "returns_policy_url": "https://supplier.example/returns",
                    "observed_at": "2026-12-30",
                    "source_url": "https://supplier.example/item",
                }])
                result = analyse_supplier_offers(frame)
                self.assertEqual(result.loc[0, "review_status"], "Needs review")
                self.assertIn("item is unavailable", result.loc[0, "review_notes"])

    def test_negative_dropshipping_term_variants_are_flagged(self):
        for terms in ("No drop shipping", "Does not offer dropshipping", "Not permitted"):
            with self.subTest(terms=terms):
                frame = pd.DataFrame([{
                    "supplier_name": "Supplier",
                    "product": "Item",
                    "product_url": "https://supplier.example/item",
                    "wholesale_price": 5,
                    "shipping_cost": 2,
                    "destination": "UK",
                    "estimated_dispatch_days": 2,
                    "stock_status": "In stock",
                    "dropshipping_terms": terms,
                    "blind_shipping_confirmed": "yes",
                    "returns_policy_url": "https://supplier.example/returns",
                    "observed_at": "2026-12-30",
                    "source_url": "https://supplier.example/item",
                }])
                result = analyse_supplier_offers(frame)
                self.assertEqual(result.loc[0, "review_status"], "Needs review")
                self.assertIn("terms are not confirmed", result.loc[0, "review_notes"])

    def test_unknown_stock_and_unconfirmed_terms_are_not_ready(self):
        frame = pd.DataFrame([{
            "supplier_name": "Supplier",
            "product": "Item",
            "product_url": "https://supplier.example/item",
            "wholesale_price": 5,
            "shipping_cost": 2,
            "destination": "UK",
            "estimated_dispatch_days": 2,
            "stock_status": "Unknown",
            "dropshipping_terms": "Unconfirmed",
            "blind_shipping_confirmed": "yes",
            "returns_policy_url": "https://supplier.example/returns",
            "observed_at": "2026-12-30",
            "source_url": "https://supplier.example/item",
        }])
        result = analyse_supplier_offers(frame)
        self.assertEqual(result.loc[0, "review_status"], "Needs review")
        self.assertIn("Stock availability is not confirmed", result.loc[0, "review_notes"])
        self.assertIn("terms are not confirmed", result.loc[0, "review_notes"])

    def test_supplier_reported_unavailable_stock_is_flagged(self):
        frame = pd.DataFrame([{
            "supplier_name": "Supplier",
            "product": "Item",
            "product_url": "https://supplier.example/item",
            "wholesale_price": 5,
            "shipping_cost": 2,
            "destination": "UK",
            "estimated_dispatch_days": 2,
            "stock_status": "Out of stock",
            "dropshipping_terms": "Direct fulfilment stated",
            "blind_shipping_confirmed": "yes",
            "returns_policy_url": "https://supplier.example/returns",
            "observed_at": "2026-12-30",
            "source_url": "https://supplier.example/item",
        }])
        result = analyse_supplier_offers(frame)
        self.assertEqual(result.loc[0, "review_status"], "Needs review")
        self.assertIn("item is unavailable", result.loc[0, "review_notes"])

    def test_exact_name_matching_calculates_supplier_specific_profit(self):
        candidates = pd.DataFrame([{
            "product": "Desk organiser",
            "selling_price": 25,
            "marketplace_fees": 4,
            "other_unit_costs": 1,
        }])
        offers = pd.DataFrame([{
            "supplier": "Example Supplier",
            "product": " desk organiser ",
            "product_url": "https://supplier.example/product/1",
            "wholesale_price": 8.50,
            "shipping_cost": 2.00,
            "destination": "United Kingdom",
            "dispatch_days": 3,
            "stock_status": "In stock (supplier stated)",
            "dropshipping_terms": "Direct fulfilment stated",
            "blind_shipping_confirmed": "yes",
            "returns_policy_url": "https://supplier.example/returns",
            "observed_at": "2026-12-29",
            "source_url": "https://supplier.example/product/1",
        }])
        result = match_supplier_offers_to_candidates(candidates, offers)
        self.assertEqual(len(result), 1)
        self.assertEqual(result.loc[0, "landed_supplier_cost"], 10.50)
        self.assertEqual(result.loc[0, "estimated_unit_profit"], 9.50)
        self.assertEqual(result.loc[0, "destination"], "United Kingdom")
        self.assertEqual(result.loc[0, "estimated_dispatch_days"], 3)
        self.assertTrue(result.loc[0, "blind_shipping_confirmed"])
        self.assertEqual(result.loc[0, "supplier_evidence_freshness"], "Fresh (0–7 days)")
        self.assertEqual(result.loc[0, "supplier_review_status"], "Ready for manual verification")

    def test_stale_supplier_offer_does_not_produce_profit_estimate(self):
        candidates = pd.DataFrame([{
            "product": "Desk organiser",
            "selling_price": 25,
            "marketplace_fees": 4,
            "other_unit_costs": 1,
        }])
        offers = pd.DataFrame([{
            "supplier": "Example Supplier",
            "product": "Desk organiser",
            "product_url": "https://supplier.example/product/1",
            "wholesale_price": 8.50,
            "shipping_cost": 2.00,
            "destination": "United Kingdom",
            "dispatch_days": 3,
            "stock_status": "In stock",
            "dropshipping_terms": "Direct fulfilment stated",
            "blind_shipping_confirmed": "yes",
            "returns_policy_url": "https://supplier.example/returns",
            "observed_at": "2026-10-01",
            "source_url": "https://supplier.example/product/1",
        }])
        result = match_supplier_offers_to_candidates(candidates, offers)
        self.assertEqual(result.loc[0, "supplier_review_status"], "Needs review")
        self.assertTrue(pd.isna(result.loc[0, "estimated_unit_profit"]))

    def test_infinite_candidate_cost_does_not_produce_profit(self):
        candidates = pd.DataFrame([{
            "product": "Desk organiser",
            "selling_price": 25,
            "marketplace_fees": float("inf"),
            "other_unit_costs": 1,
        }])
        offers = pd.DataFrame([{
            "supplier": "Example Supplier",
            "product": "Desk organiser",
            "product_url": "https://supplier.example/product/1",
            "wholesale_price": 8.50,
            "shipping_cost": 2.00,
            "destination": "United Kingdom",
            "dispatch_days": 3,
            "stock_status": "In stock",
            "dropshipping_terms": "Direct fulfilment stated",
            "blind_shipping_confirmed": "yes",
            "returns_policy_url": "https://supplier.example/returns",
            "observed_at": "2026-12-30",
            "source_url": "https://supplier.example/product/1",
        }])
        result = match_supplier_offers_to_candidates(candidates, offers)
        self.assertTrue(pd.isna(result.loc[0, "estimated_unit_profit"]))

    def test_malformed_supplier_url_port_is_rejected(self):
        frame = pd.DataFrame([{
            "supplier_name": "Supplier", "product": "Item",
            "product_url": "https://supplier.example:bad/item",
            "wholesale_price": 5, "shipping_cost": 2, "destination": "UK",
            "estimated_dispatch_days": 2, "stock_status": "In stock",
            "dropshipping_terms": "Direct fulfilment stated",
            "blind_shipping_confirmed": "yes",
            "returns_policy_url": "https://supplier.example/returns",
            "observed_at": "2026-12-30", "source_url": "https://supplier.example/item",
        }])
        result = analyse_supplier_offers(frame).iloc[0]
        self.assertEqual(result["review_status"], "Needs review")
        self.assertIn("invalid product URL", result["review_notes"])

    def test_non_exact_product_names_are_not_matched(self):
        candidates = pd.DataFrame([{"product": "Desk organiser"}])
        offers = pd.DataFrame([{"product": "Desk organiser large"}])
        result = match_supplier_offers_to_candidates(candidates, offers)
        self.assertTrue(result.empty)


if __name__ == "__main__":
    unittest.main()


class SupplierComparisonTests(unittest.TestCase):
    def test_comparison_only_compares_ready_offers_and_handles_ties(self):
        base = {
            "product": "Desk organiser",
            "supplier_review_status": "Ready for manual verification",
        }
        frame = pd.DataFrame([
            {**base, "supplier_name": "Supplier A", "landed_supplier_cost": 10.0},
            {**base, "supplier_name": "Supplier B", "landed_supplier_cost": 10.0},
            {**base, "supplier_name": "Supplier C", "landed_supplier_cost": 13.0},
            {**base, "supplier_name": "Supplier D", "landed_supplier_cost": 5.0,
             "supplier_review_status": "Needs review"},
        ])
        result = add_supplier_comparison_context(frame)
        self.assertEqual(result["matched_supplier_count"].tolist(), [4, 4, 4, 4])
        self.assertEqual(result["ready_supplier_count"].tolist(), [3, 3, 3, 3])
        self.assertEqual(result.loc[0, "landed_cost_comparison"],
                         "Lowest supplied landed cost (not a recommendation)")
        self.assertEqual(result.loc[1, "landed_cost_comparison"],
                         "Lowest supplied landed cost (not a recommendation)")
        self.assertEqual(result.loc[2, "landed_cost_comparison"], "Higher supplied landed cost")
        self.assertEqual(result.loc[2, "difference_from_lowest_ready_cost"], 3.0)
        self.assertEqual(result.loc[3, "landed_cost_comparison"],
                         "Not comparable — offer needs review")
        self.assertTrue(pd.isna(result.loc[3, "difference_from_lowest_ready_cost"]))

    def test_comparison_with_no_ready_offers_is_not_comparable(self):
        frame = pd.DataFrame([{
            "product": "Desk organiser", "supplier_name": "Supplier A",
            "landed_supplier_cost": 8.0, "supplier_review_status": "Needs review",
        }])
        result = add_supplier_comparison_context(frame)
        self.assertEqual(result.loc[0, "ready_supplier_count"], 0)
        self.assertEqual(result.loc[0, "landed_cost_comparison"],
                         "Not comparable — offer needs review")


class SupplierReadinessSummaryTests(unittest.TestCase):
    def test_summary_counts_repeated_issues_and_freshness(self):
        analysed = pd.DataFrame([
            {"review_status": "Needs review", "evidence_freshness": "Fresh (0–7 days)",
             "review_notes": "Stock status not supplied; Neutral/blind shipping not confirmed"},
            {"review_status": "Needs review", "evidence_freshness": "Stale (over 30 days)",
             "review_notes": "Stock status not supplied; Supplier evidence is over 30 days old; refresh before relying on it"},
            {"review_status": "Ready for manual verification", "evidence_freshness": "Fresh (0–7 days)",
             "review_notes": "Basic fields supplied — independently verify supplier, stock and policy claims"},
        ])
        summary = summarise_supplier_readiness(analysed)
        self.assertEqual(summary["total_offers"], 3)
        self.assertEqual(summary["ready_offers"], 1)
        self.assertEqual(summary["needs_review"], 2)
        self.assertEqual(summary["issue_counts"]["Stock status not supplied"], 2)
        self.assertEqual(summary["freshness_counts"]["Fresh (0–7 days)"], 2)

    def test_empty_summary_is_safe(self):
        summary = summarise_supplier_readiness(pd.DataFrame())
        self.assertEqual(summary["total_offers"], 0)
        self.assertEqual(summary["issue_counts"], {})
