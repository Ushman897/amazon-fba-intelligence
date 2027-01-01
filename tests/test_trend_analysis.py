import unittest
import pandas as pd
from trend_analysis import analyse_trends, trends_template, attach_trend_signals, parse_google_trends_export, is_normalised_trends_frame

class TrendAnalysisTests(unittest.TestCase):
    def test_normalised_trend_alias_headers_are_recognised(self):
        frame = pd.DataFrame(columns=["search_term", "date", "interest"])
        self.assertTrue(is_normalised_trends_frame(frame))

    def test_incomplete_trend_headers_are_not_recognised_as_normalised(self):
        frame = pd.DataFrame(columns=["search_term", "date", "other"])
        self.assertFalse(is_normalised_trends_frame(frame))

    def test_hyphenated_alias_headers_are_analysed(self):
        frame = pd.DataFrame([
            {"search-term": "lamp", "observed-at": "2026-01-01", "interest-index": 20},
            {"search-term": "lamp", "observed-at": "2026-02-01", "interest-index": 35},
        ])
        self.assertTrue(is_normalised_trends_frame(frame))
        result = analyse_trends(frame).iloc[0]
        self.assertEqual(result["direction"], "Rising")
        self.assertEqual(result["observations"], 2)

    def test_template_columns(self):
        self.assertEqual(list(trends_template().columns),
                         ["keyword", "observed_at", "interest_index", "region", "source_url"])

    def test_rising_interest_is_not_sales_claim(self):
        frame = pd.DataFrame([
            {"keyword": "desk organiser", "observed_at": "2026-01-01", "interest_index": 30, "region": "GB", "source_url": "https://trends.google.com/"},
            {"keyword": "desk organiser", "observed_at": "2026-02-01", "interest_index": 55, "region": "GB", "source_url": "https://trends.google.com/"},
        ])
        result = analyse_trends(frame).iloc[0]
        self.assertEqual(result["direction"], "Rising")
        self.assertEqual(result["change_points"], 25)
        self.assertIn("not Amazon searches", result["review_notes"])

    def test_invalid_values_are_ignored(self):
        frame = pd.DataFrame([
            {"keyword": "lamp", "date": "2026-01-01", "interest": 20},
            {"keyword": "lamp", "date": "2026-02-01", "interest": 101},
            {"keyword": "lamp", "date": "bad-date", "interest": 40},
        ])
        result = analyse_trends(frame).iloc[0]
        self.assertEqual(result["observations"], 1)
        self.assertEqual(result["direction"], "Insufficient observations")

    def test_keywords_are_kept_separate(self):
        frame = pd.DataFrame([
            {"keyword": "lamp", "date": "2026-01-01", "interest": 20},
            {"keyword": "lamp", "date": "2026-02-01", "interest": 30},
            {"keyword": "chair", "date": "2026-01-01", "interest": 50},
            {"keyword": "chair", "date": "2026-02-01", "interest": 45},
        ])
        result = analyse_trends(frame).set_index("keyword")
        self.assertEqual(result.loc["lamp", "direction"], "Rising")
        self.assertEqual(result.loc["chair", "direction"], "Falling")


    def test_parse_raw_google_trends_export_with_metadata_and_multiple_terms(self):
        raw = pd.DataFrame([
            ["Category: All categories", "", ""],
            ["Week", "desk organiser", "storage box"],
            ["2026-01-04", "25", "40"],
            ["2026-01-11", "50", "35"],
        ])
        parsed = parse_google_trends_export(raw)
        self.assertEqual(len(parsed), 4)
        summary = analyse_trends(parsed).set_index("keyword")
        self.assertEqual(summary.loc["desk organiser", "direction"], "Rising")
        self.assertEqual(summary.loc["storage box", "direction"], "Falling")

    def test_raw_google_trends_export_rejects_unknown_layout(self):
        with self.assertRaises(ValueError):
            parse_google_trends_export(pd.DataFrame([["something", "else"], ["x", "y"]]))

if __name__ == "__main__":
    unittest.main()
