import unittest
import pandas as pd

from product_discovery import analyse_discovery, discovery_template, summarise_product_discovery


class ProductDiscoveryTests(unittest.TestCase):
    def test_template_has_expected_columns(self):
        self.assertIn("selling_price", discovery_template().columns)
        self.assertIn("source_url", discovery_template().columns)

    def test_hyphenated_headers_are_normalised(self):
        frame = pd.DataFrame([{
            "product-name": "Header test", "selling-price": 20, "supplier-cost": 5,
            "delivery-cost": 1, "marketplace-fees": 3, "other-unit-costs": 1,
            "demand-type": "Search interest", "monthly-units": 20, "competitors": 4,
            "evidence-url": "https://example.com/general",
            "price-evidence-url": "https://example.com/price",
            "demand-evidence-url": "https://example.com/demand",
            "competition-evidence-url": "https://example.com/competition",
            "date-observed": "2026-12-31",
        }])
        result = analyse_discovery(frame).iloc[0]
        self.assertTrue(result["evidence_complete"])
        self.assertEqual(result["product"], "Header test")

    def test_complete_observation_gets_transparent_triage(self):
        frame = pd.DataFrame([{
            "product": "Sample organiser",
            "selling_price": 25,
            "supplier_cost": 8,
            "delivery_cost": 2,
            "marketplace_fees": 4,
            "other_unit_costs": 1,
            "demand_evidence_type": "Third-party sales estimate",

            "monthly_sales_estimate": 100,
            "competitor_count": 10,
            "source_url": "https://example.com/research",
            "price_source_url": "https://example.com/price",
            "demand_source_url": "https://example.com/demand",
            "competition_source_url": "https://example.com/competition",
            "observed_at": "2026-12-29",
        }])
        result = analyse_discovery(frame).iloc[0]
        self.assertEqual(result["estimated_unit_profit"], 10)
        self.assertTrue(result["evidence_complete"])
        self.assertIsInstance(result["triage_score"], float)
        self.assertIn("independently verify", result["review_notes"])

    def test_score_components_explain_total_and_are_withheld_with_incomplete_evidence(self):
        complete = pd.DataFrame([{
            "product": "Score breakdown",
            "selling_price": 25, "supplier_cost": 8, "delivery_cost": 2,
            "marketplace_fees": 4, "other_unit_costs": 1,
            "demand_evidence_type": "Third-party sales estimate",

            "monthly_sales_estimate": 100, "competitor_count": 10,
            "source_url": "https://example.com/research",
            "price_source_url": "https://example.com/price",
            "demand_source_url": "https://example.com/demand",
            "competition_source_url": "https://example.com/competition",
            "observed_at": "2026-12-29",
        }])
        result = analyse_discovery(complete).iloc[0]
        components = ["profit_points", "freshness_points", "demand_points", "competition_points"]
        self.assertAlmostEqual(sum(result[column] for column in components), result["triage_score"], places=1)

        incomplete = analyse_discovery(pd.DataFrame([{"product": "No evidence"}])).iloc[0]
        self.assertTrue(all(pd.isna(incomplete[column]) for column in components))
    def test_shared_evidence_host_is_flagged_without_claiming_independence(self):
        frame = pd.DataFrame([{
            "product": "Shared host example",
            "selling_price": 25, "supplier_cost": 8, "delivery_cost": 2,
            "marketplace_fees": 4, "other_unit_costs": 1,
            "demand_evidence_type": "Third-party sales estimate",

            "monthly_sales_estimate": 100, "competitor_count": 10,
            "source_url": "https://example.com/research",
            "price_source_url": "https://example.com/price",
            "demand_source_url": "https://example.com/demand",
            "competition_source_url": "https://example.com/competition",
            "observed_at": pd.Timestamp.now(tz="UTC").strftime("%Y-%m-%d"),
        }])
        result = analyse_discovery(frame).iloc[0]
        self.assertEqual(result["signal_source_host_count"], 1)
        self.assertTrue(result["evidence_complete"])
        self.assertIn("independent corroboration is not established", result["review_notes"])

    def test_score_components_respect_documented_caps(self):
        frame = pd.DataFrame([{
            "product": "Capped inputs",
            "selling_price": 100, "supplier_cost": 0, "delivery_cost": 0,
            "marketplace_fees": 0, "other_unit_costs": 0,
            "demand_evidence_type": "Third-party sales estimate",

            "monthly_sales_estimate": 100000, "competitor_count": 0,
            "source_url": "https://example.com/research",
            "price_source_url": "https://example.com/price",
            "demand_source_url": "https://example.com/demand",
            "competition_source_url": "https://example.com/competition",
            "observed_at": pd.Timestamp.now(tz="UTC").strftime("%Y-%m-%d"),
        }])
        result = analyse_discovery(frame).iloc[0]
        self.assertEqual(result["profit_points"], 40)
        self.assertEqual(result["freshness_points"], 25)
        self.assertEqual(result["demand_points"], 20)
        self.assertEqual(result["competition_points"], 15)
        self.assertEqual(result["triage_score"], 100)
    def test_missing_evidence_withholds_score(self):
        result = analyse_discovery(pd.DataFrame([{"product": "Unknown"}])).iloc[0]
        self.assertFalse(result["evidence_complete"])
        self.assertTrue(pd.isna(result["triage_score"]))
        self.assertEqual(result["triage_band"], "Insufficient evidence")

    def test_loss_is_flagged(self):
        frame = pd.DataFrame([{
            "product": "Loss maker",
            "selling_price": 10,
            "supplier_cost": 8,
            "delivery_cost": 2,
            "marketplace_fees": 2,
            "other_unit_costs": 0,
            "demand_evidence_type": "Third-party sales estimate",

            "monthly_sales_estimate": 30,
            "competitor_count": 4,
            "source_url": "https://example.com/item",
            "price_source_url": "https://example.com/price",
            "demand_source_url": "https://example.com/demand",
            "competition_source_url": "https://example.com/competition",
            "observed_at": "2026-12-29",
        }])
        result = analyse_discovery(frame).iloc[0]
        self.assertEqual(result["estimated_unit_profit"], -2)
        self.assertEqual(result["triage_band"], "Unprofitable on supplied inputs")

    def test_infinite_numeric_observations_are_rejected(self):
        frame = pd.DataFrame([{
            "product": "Invalid infinity",
            "selling_price": 25,
            "supplier_cost": 8,
            "delivery_cost": 2,
            "marketplace_fees": 4,
            "other_unit_costs": 1,
            "demand_evidence_type": "Third-party sales estimate",

            "monthly_sales_estimate": float("inf"),
            "competitor_count": 10,
            "source_url": "https://example.com/research",
            "price_source_url": "https://example.com/price",
            "demand_source_url": "https://example.com/demand",
            "competition_source_url": "https://example.com/competition",
            "observed_at": "2026-12-29",
        }])
        result = analyse_discovery(frame).iloc[0]
        self.assertFalse(result["evidence_complete"])
        self.assertTrue(pd.isna(result["triage_score"]))
        self.assertIn("monthly demand estimate", result["review_notes"])

    def test_fractional_unit_and_competitor_counts_withhold_score(self):
        frame = pd.DataFrame([{
            "product": "Fractional counts",
            "selling_price": 25,
            "supplier_cost": 8,
            "delivery_cost": 2,
            "marketplace_fees": 4,
            "other_unit_costs": 1,
            "demand_evidence_type": "Third-party sales estimate",

            "monthly_sales_estimate": 12.5,
            "competitor_count": 3.5,
            "source_url": "https://example.com/research",
            "price_source_url": "https://example.com/price",
            "demand_source_url": "https://example.com/demand",
            "competition_source_url": "https://example.com/competition",
            "observed_at": "2026-12-29",
        }])
        result = analyse_discovery(frame).iloc[0]
        self.assertFalse(result["evidence_complete"])
        self.assertTrue(pd.isna(result["triage_score"]))
        self.assertIn("whole number of units", result["review_notes"])
        self.assertIn("whole number", result["review_notes"])

    def test_signal_source_coverage_counts_valid_urls_without_claiming_trust(self):
        frame = pd.DataFrame([{
            "product": "Coverage example",
            "selling_price": 25, "supplier_cost": 8, "delivery_cost": 2,
            "marketplace_fees": 4, "other_unit_costs": 1,
            "demand_evidence_type": "Third-party sales estimate",

            "monthly_sales_estimate": 100, "competitor_count": 10,
            "source_url": "https://example.com/research",
            "price_source_url": "https://example.com/price",
            "demand_source_url": "https://example.com/demand",
            "competition_source_url": "https://example.com:99999/competition",
            "observed_at": "2026-12-29",
        }])
        result = analyse_discovery(frame).iloc[0]
        self.assertEqual(result["valid_signal_source_count"], 2)
        self.assertEqual(result["signal_source_coverage"], "2/3 signal sources have valid URL formats")
        self.assertFalse(result["evidence_complete"])
        self.assertTrue(pd.isna(result["triage_score"]))

    def test_malformed_port_is_rejected(self):
        frame = pd.DataFrame([{
            "product": "Malformed port",
            "selling_price": 25, "supplier_cost": 8, "delivery_cost": 2,
            "marketplace_fees": 4, "other_unit_costs": 1,
            "demand_evidence_type": "Third-party sales estimate",

            "monthly_sales_estimate": 100, "competitor_count": 10,
            "source_url": "https://example.com:bad/research",
            "price_source_url": "https://example.com/price",
            "demand_source_url": "https://example.com/demand",
            "competition_source_url": "https://example.com/competition",
            "observed_at": "2026-12-29",
        }])
        result = analyse_discovery(frame).iloc[0]
        self.assertFalse(result["evidence_complete"])
        self.assertIn("general evidence URL", result["review_notes"])

    def test_reused_signal_url_is_not_counted_as_independent_evidence(self):
        frame = pd.DataFrame([{
            "product": "Reused source",
            "selling_price": 25, "supplier_cost": 8, "delivery_cost": 2,
            "marketplace_fees": 4, "other_unit_costs": 1,
            "demand_evidence_type": "Third-party sales estimate",

            "monthly_sales_estimate": 100, "competitor_count": 10,
            "source_url": "https://example.com/research",
            "price_source_url": "https://example.com/shared",
            "demand_source_url": "https://example.com/shared/",
            "competition_source_url": "https://example.com/shared",
            "observed_at": "2026-12-29",
        }])
        result = analyse_discovery(frame).iloc[0]
        self.assertEqual(result["valid_signal_source_count"], 3)
        self.assertEqual(result["distinct_signal_source_count"], 1)
        self.assertFalse(result["evidence_complete"])
        self.assertTrue(pd.isna(result["triage_score"]))
        self.assertIn("must be distinct", result["review_notes"])
        self.assertEqual(result["review_status"], "Blocked - complete source links")

    def test_distinct_signal_urls_are_counted_separately(self):
        frame = pd.DataFrame([{
            "product": "Independent source URLs",
            "selling_price": 25, "supplier_cost": 8, "delivery_cost": 2,
            "marketplace_fees": 4, "other_unit_costs": 1,
            "demand_evidence_type": "Third-party sales estimate",

            "monthly_sales_estimate": 100, "competitor_count": 10,
            "source_url": "https://example.com/research",
            "price_source_url": "https://example.com/price",
            "demand_source_url": "https://example.com/demand",
            "competition_source_url": "https://example.com/competition",
            "observed_at": "2026-12-29",
        }])
        result = analyse_discovery(frame).iloc[0]
        self.assertEqual(result["distinct_signal_source_count"], 3)
        self.assertTrue(result["evidence_complete"])

    def test_missing_signal_specific_sources_withholds_score(self):
        frame = pd.DataFrame([{
            "product": "Source gaps",
            "selling_price": 25,
            "supplier_cost": 8,
            "delivery_cost": 2,
            "marketplace_fees": 4,
            "other_unit_costs": 1,
            "demand_evidence_type": "Third-party sales estimate",

            "monthly_sales_estimate": 100,
            "competitor_count": 10,
            "source_url": "https://example.com/research",
            "observed_at": "2026-12-29",
        }])
        result = analyse_discovery(frame).iloc[0]
        self.assertFalse(result["evidence_complete"])
        self.assertTrue(pd.isna(result["triage_score"]))
        self.assertIn("price evidence URL", result["review_notes"])
        self.assertIn("demand evidence URL", result["review_notes"])


    def test_stale_evidence_is_flagged_and_score_withheld(self):
        frame = pd.DataFrame([{
            "product": "Old research",
            "selling_price": 25,
            "supplier_cost": 8,
            "delivery_cost": 2,
            "marketplace_fees": 4,
            "other_unit_costs": 1,
            "demand_evidence_type": "Third-party sales estimate",

            "monthly_sales_estimate": 100,
            "competitor_count": 10,
            "source_url": "https://example.com/research",
            "price_source_url": "https://example.com/price",
            "demand_source_url": "https://example.com/demand",
            "competition_source_url": "https://example.com/competition",
            "observed_at": "2026-10-01",
        }])
        result = analyse_discovery(frame).iloc[0]
        self.assertEqual(result["evidence_freshness"], "Stale (over 30 days)")
        self.assertFalse(result["evidence_complete"])
        self.assertTrue(pd.isna(result["triage_score"]))
        self.assertIn("over 30 days old", result["review_notes"])


    def test_duplicate_names_are_flagged_and_scores_withheld(self):
        base = {
            "selling_price": 25,
            "supplier_cost": 8,
            "delivery_cost": 2,
            "marketplace_fees": 4,
            "other_unit_costs": 1,
            "demand_evidence_type": "Third-party sales estimate",

            "monthly_sales_estimate": 100,
            "competitor_count": 10,
            "source_url": "https://example.com/research",
            "price_source_url": "https://example.com/price",
            "demand_source_url": "https://example.com/demand",
            "competition_source_url": "https://example.com/competition",
            "observed_at": "2026-12-29",
        }
        frame = pd.DataFrame([
            {"product": "Sample Organiser", **base},
            {"product": "  sample   organiser ", **base},
        ])
        result = analyse_discovery(frame)
        self.assertTrue(result["duplicate_candidate"].all())
        self.assertFalse(result["evidence_complete"].any())
        self.assertTrue(result["triage_score"].isna().all())
        self.assertTrue(result["review_notes"].str.contains("Duplicate product name").all())

    def test_review_status_explains_duplicate_stale_and_ready_candidates(self):
        base = {
            "selling_price": 25, "supplier_cost": 8, "delivery_cost": 2,
            "marketplace_fees": 4, "other_unit_costs": 1,
            "demand_evidence_type": "Third-party sales estimate",

            "monthly_sales_estimate": 100, "competitor_count": 10,
            "source_url": "https://example.com/research",
            "price_source_url": "https://example.com/price",
            "demand_source_url": "https://example.com/demand",
            "competition_source_url": "https://example.com/competition",
            "observed_at": "2026-12-29",
        }
        frame = pd.DataFrame([
            {"product": "Ready item", **base},
            {"product": "Duplicate item", **base},
            {"product": " duplicate   item ", **base},
            {"product": "Stale item", **{**base, "observed_at": "2026-10-01"}},
        ])
        result = analyse_discovery(frame)
        self.assertEqual(result.loc[0, "review_status"], "Ready for manual verification")
        self.assertTrue((result.loc[1:2, "review_status"] == "Blocked - duplicate product name").all())
        self.assertEqual(result.loc[3, "review_status"], "Blocked - refresh stale evidence")


    def test_discovery_summary_counts_source_host_diversity(self):
        base = {
            "selling_price": 25, "supplier_cost": 8, "delivery_cost": 2,
            "marketplace_fees": 4, "other_unit_costs": 1,
            "demand_evidence_type": "Third-party sales estimate",

            "monthly_sales_estimate": 100, "competitor_count": 10,
            "source_url": "https://example.com/research",
            "observed_at": pd.Timestamp.now(tz="UTC").strftime("%Y-%m-%d"),
        }
        frame = pd.DataFrame([
            {"product": "One host", **base,
             "price_source_url": "https://example.com/price",
             "demand_source_url": "https://example.com/demand",
             "competition_source_url": "https://example.com/competition"},
            {"product": "Three hosts", **base,
             "price_source_url": "https://prices.example.org/item",
             "demand_source_url": "https://demand.example.net/item",
             "competition_source_url": "https://competition.example.edu/item"},
        ])
        summary = summarise_product_discovery(analyse_discovery(frame))
        self.assertEqual(summary["source_host_counts"]["1 distinct hosts"], 1)
        self.assertEqual(summary["source_host_counts"]["3 distinct hosts"], 1)

    def test_demand_evidence_type_is_normalised_and_unknown_is_flagged(self):
        base = {
            "product": "Evidence type example",
            "selling_price": 25, "supplier_cost": 8, "delivery_cost": 2,
            "marketplace_fees": 4, "other_unit_costs": 1,
            "demand_evidence_type": "Third-party sales estimate",

            "monthly_sales_estimate": 100, "competitor_count": 10,
            "source_url": "https://example.com/research",
            "price_source_url": "https://example.com/price",
            "demand_source_url": "https://example.com/demand",
            "competition_source_url": "https://example.com/competition",
            "observed_at": pd.Timestamp.now(tz="UTC").strftime("%Y-%m-%d"),
        }
        search = analyse_discovery(pd.DataFrame([{**base, "demand_evidence_type": "Google Trends"}])).iloc[0]
        self.assertEqual(search["demand_evidence_type"], "Search interest")
        self.assertTrue(search["evidence_complete"])
        unknown_base = {**base, "demand_evidence_type": ""}
        unknown = analyse_discovery(pd.DataFrame([unknown_base])).iloc[0]
        self.assertEqual(unknown["demand_evidence_type"], "Other / unknown")
        self.assertFalse(unknown["evidence_complete"])
        self.assertIn("Demand evidence type is unknown", unknown["review_notes"])

    def test_proxy_and_claim_demand_types_receive_zero_demand_points(self):
        base = {
            "product": "Demand evidence policy",
            "selling_price": 25, "supplier_cost": 8, "delivery_cost": 2,
            "marketplace_fees": 4, "other_unit_costs": 1,
            "monthly_sales_estimate": 100, "competitor_count": 10,
            "source_url": "https://example.com/research",
            "price_source_url": "https://example.com/price",
            "demand_source_url": "https://example.com/demand",
            "competition_source_url": "https://example.com/competition",
            "observed_at": pd.Timestamp.now(tz="UTC").strftime("%Y-%m-%d"),
        }
        for evidence_type in ["Marketplace rank proxy", "Search interest", "Supplier claim"]:
            with self.subTest(evidence_type=evidence_type):
                result = analyse_discovery(pd.DataFrame([{
                    **base, "demand_evidence_type": evidence_type
                }])).iloc[0]
                self.assertTrue(result["evidence_complete"])
                self.assertEqual(result["demand_points"], 0.0)
                self.assertIn("receives 0 demand points", result["review_notes"])

    def test_unverified_sales_estimate_categories_can_score_but_are_labelled_unverified(self):
        base = {
            "product": "Unverified estimate policy",
            "selling_price": 25, "supplier_cost": 8, "delivery_cost": 2,
            "marketplace_fees": 4, "other_unit_costs": 1,
            "monthly_sales_estimate": 100, "competitor_count": 10,
            "source_url": "https://example.com/research",
            "price_source_url": "https://example.com/price",
            "demand_source_url": "https://example.com/demand",
            "competition_source_url": "https://example.com/competition",
            "observed_at": pd.Timestamp.now(tz="UTC").strftime("%Y-%m-%d"),
        }
        for evidence_type in ["Marketplace sales data (unverified)", "Third-party sales estimate"]:
            with self.subTest(evidence_type=evidence_type):
                result = analyse_discovery(pd.DataFrame([{
                    **base, "demand_evidence_type": evidence_type
                }])).iloc[0]
                self.assertEqual(result["demand_points"], 10.0)
                self.assertIn("unverified supplied sales estimate", result["review_notes"])

    def test_demand_evidence_summary_counts_categories(self):
        frame = pd.DataFrame([
            {"demand_evidence_type": "Search interest"},
            {"demand_evidence_type": "Supplier claim"},
            {"demand_evidence_type": "Search interest"},
        ])
        summary = summarise_product_discovery(frame)
        self.assertEqual(summary["demand_evidence_counts"]["Search interest"], 2)
        self.assertEqual(summary["demand_evidence_counts"]["Supplier claim"], 1)


if __name__ == "__main__":
    unittest.main()
