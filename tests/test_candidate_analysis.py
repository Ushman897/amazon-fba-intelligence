import unittest

import pandas as pd

from candidate_analysis import analyse_candidates, candidate_template


class CandidateAnalysisTests(unittest.TestCase):
    def test_hyphenated_headers_are_normalised(self):
        frame = pd.DataFrame([{
            "product": "Header test", "selling-price": 20, "product-cost": 6,
            "amazon-fees": 4, "other-unit-costs": 1,
            "evidence-url": "https://example.com/source",
        }])
        result = analyse_candidates(frame).iloc[0]
        self.assertEqual(result["unit_profit"], 9)
        self.assertTrue(result["inputs_complete"])

    def test_unit_economics_are_calculated_from_inputs(self):
        frame = pd.DataFrame([{
            "Product": "Demo item",
            "Selling Price": 20,
            "Product Cost": 6,
            "Amazon Fees": 4,
            "Other Unit Costs": 1,
            "Monthly Sales": 10,
            "Evidence URL": "https://example.com/source",
        }])
        result = analyse_candidates(frame).iloc[0]
        self.assertEqual(result["unit_profit"], 9)
        self.assertEqual(result["margin_percent"], 45)
        self.assertEqual(result["monthly_profit_estimate"], 90)
        self.assertEqual(result["break_even_selling_price"], 11)
        self.assertTrue(result["inputs_complete"])

    def test_sensitivity_scenarios_are_transparent_and_deterministic(self):
        frame = pd.DataFrame([{
            "Product": "Scenario item",
            "Selling Price": 20,
            "Product Cost": 6,
            "Amazon Fees": 4,
            "Other Unit Costs": 1,
        }])
        result = analyse_candidates(frame).iloc[0]
        self.assertEqual(result["unit_profit"], 9)
        self.assertAlmostEqual(result["unit_profit_price_down_5pct"], 8)
        self.assertAlmostEqual(result["unit_profit_supplier_cost_up_10pct"], 8.4)
        self.assertAlmostEqual(result["unit_profit_combined_downside"], 7.4)
        self.assertEqual(
            result["downside_scenario_status"],
            "Positive in combined stress scenario",
        )

    def test_downside_status_distinguishes_negative_and_unassessed(self):
        frame = pd.DataFrame([
            {
                "Product": "Fragile margin",
                "Selling Price": 10,
                "Product Cost": 7,
                "Amazon Fees": 2,
                "Other Unit Costs": 0.5,
            },
            {"Product": "Missing costs", "Selling Price": 10},
        ])
        result = analyse_candidates(frame)
        self.assertEqual(
            result.loc[0, "downside_scenario_status"],
            "Negative in combined stress scenario",
        )
        self.assertEqual(
            result.loc[1, "downside_scenario_status"],
            "Not assessed — incomplete or invalid inputs",
        )

    def test_sensitivity_scenarios_are_withheld_for_invalid_inputs(self):
        frame = pd.DataFrame([{
            "Product": "Incomplete scenario",
            "Selling Price": 20,
            "Product Cost": 6,
        }])
        result = analyse_candidates(frame).iloc[0]
        self.assertTrue(pd.isna(result["unit_profit_price_down_5pct"]))
        self.assertTrue(pd.isna(result["unit_profit_supplier_cost_up_10pct"]))
        self.assertTrue(pd.isna(result["unit_profit_combined_downside"]))

    def test_missing_core_inputs_are_not_filled_with_fake_values(self):
        frame = pd.DataFrame([{"Product": "Incomplete item", "Selling Price": 12}])
        result = analyse_candidates(frame).iloc[0]
        self.assertFalse(result["inputs_complete"])
        self.assertTrue(pd.isna(result["unit_profit"]))

    def test_missing_fees_are_not_assumed_to_be_zero(self):
        frame = pd.DataFrame([{
            "Product": "Fee unknown",
            "Selling Price": 20,
            "Product Cost": 6,
            "Other Unit Costs": 1,
        }])
        result = analyse_candidates(frame).iloc[0]
        self.assertFalse(result["inputs_complete"])
        self.assertTrue(pd.isna(result["unit_profit"]))

    def test_negative_costs_are_rejected_for_profit_calculation(self):
        frame = pd.DataFrame([{
            "Product": "Invalid cost",
            "Selling Price": 20,
            "Product Cost": -2,
            "Amazon Fees": 4,
            "Other Unit Costs": 1,
        }])
        result = analyse_candidates(frame).iloc[0]
        self.assertFalse(result["inputs_complete"])
        self.assertTrue(pd.isna(result["unit_profit"]))
        self.assertIn("Costs cannot be negative", result["validation_notes"])

    def test_negative_monthly_units_only_withhold_monthly_estimate(self):
        frame = pd.DataFrame([{
            "Product": "Invalid monthly estimate",
            "Selling Price": 20,
            "Product Cost": 6,
            "Amazon Fees": 4,
            "Other Unit Costs": 1,
            "Monthly Sales": -5,
        }])
        result = analyse_candidates(frame).iloc[0]
        self.assertTrue(result["inputs_complete"])
        self.assertEqual(result["unit_profit"], 9)
        self.assertTrue(pd.isna(result["monthly_profit_estimate"]))
        self.assertIn("Monthly units cannot be negative", result["validation_notes"])

    def test_infinite_cost_and_monthly_units_are_rejected(self):
        frame = pd.DataFrame([{
            "Product": "Infinite inputs",
            "Selling Price": 20,
            "Product Cost": 6,
            "Amazon Fees": float("inf"),
            "Other Unit Costs": 1,
            "Monthly Sales": float("inf"),
        }])
        result = analyse_candidates(frame).iloc[0]
        self.assertFalse(result["inputs_complete"])
        self.assertTrue(pd.isna(result["unit_profit"]))
        self.assertTrue(pd.isna(result["monthly_profit_estimate"]))
        self.assertIn("Numeric inputs must be finite", result["validation_notes"])

    def test_zero_selling_price_is_rejected(self):
        frame = pd.DataFrame([{
            "Product": "Zero price",
            "Selling Price": 0,
            "Product Cost": 0,
            "Amazon Fees": 0,
            "Other Unit Costs": 0,
        }])
        result = analyse_candidates(frame).iloc[0]
        self.assertFalse(result["inputs_complete"])
        self.assertTrue(pd.isna(result["unit_profit"]))

    def test_blank_rows_are_ignored(self):
        frame = pd.DataFrame([
            {"Product": "Valid", "Selling Price": 10, "Product Cost": 3},
            {"Product": "", "Selling Price": 20, "Product Cost": 4},
        ])
        self.assertEqual(len(analyse_candidates(frame)), 1)

    def test_evidence_url_requires_http_or_https_and_a_hostname(self):
        frame = pd.DataFrame([
            {"Product": "Valid URL", "Evidence URL": "https://example.com/item"},
            {"Product": "Missing scheme", "Evidence URL": "example.com/item"},
            {"Product": "Wrong scheme", "Evidence URL": "ftp://example.com/item"},
            {"Product": "Malformed port", "Evidence URL": "https://example.com:bad/item"},
            {"Product": "Blank URL", "Evidence URL": ""},
        ])
        result = analyse_candidates(frame)
        self.assertEqual(
            result.loc[0, "evidence_status"],
            "Source link supplied — verify independently",
        )
        self.assertTrue(
            result.loc[1:3, "evidence_status"].str.startswith("Malformed source link").all()
        )
        self.assertEqual(result.loc[4, "evidence_status"], "No source link supplied")

    def test_template_has_expected_columns(self):
        self.assertIn("Evidence URL", candidate_template().columns)


if __name__ == "__main__":
    unittest.main()
