import unittest

import pandas as pd

from candidate_analysis import analyse_candidates, candidate_template


class CandidateAnalysisTests(unittest.TestCase):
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

    def test_blank_rows_are_ignored(self):
        frame = pd.DataFrame([
            {"Product": "Valid", "Selling Price": 10, "Product Cost": 3},
            {"Product": "", "Selling Price": 20, "Product Cost": 4},
        ])
        self.assertEqual(len(analyse_candidates(frame)), 1)

    def test_template_has_expected_columns(self):
        self.assertIn("Evidence URL", candidate_template().columns)


if __name__ == "__main__":
    unittest.main()
