import io
import unittest

import pandas as pd

from unittest.mock import Mock, patch

from data_sources import (
    STANDARD_COLUMNS, combine_product_data, get_open_food_facts_product,
    import_products_csv, search_open_food_facts,
)


class DataSourceTests(unittest.TestCase):
    def test_csv_import_maps_common_product_columns(self):
        csv_file = io.StringIO("Product,Brand,Barcode,Category,Size\nTea bags,Example,12345,Drinks,80 bags\n")
        result = import_products_csv(csv_file)

        self.assertEqual(len(result), 1)
        self.assertEqual(result.loc[0, "product_name"], "Tea bags")
        self.assertEqual(result.loc[0, "brand"], "Example")
        self.assertEqual(result.loc[0, "barcode"], "12345")
        self.assertEqual(result.loc[0, "source"], "User-provided CSV")
        self.assertEqual(list(result.columns), STANDARD_COLUMNS)

    def test_csv_import_drops_rows_without_product_names(self):
        csv_file = io.StringIO("Product,Brand\n,Example\nCoffee,Sample\n")
        result = import_products_csv(csv_file)
        self.assertEqual(result["product_name"].tolist(), ["Coffee"])

    def test_combine_deduplicates_same_source_product(self):
        first = pd.DataFrame([{
            "product_name": "Coffee", "barcode": "123", "source": "Test"
        }])
        second = pd.DataFrame([{
            "product_name": "Coffee", "barcode": "123", "source": "Test"
        }])
        result = combine_product_data(first, second)
        self.assertEqual(len(result), 1)
        self.assertEqual(list(result.columns), STANDARD_COLUMNS)


    def test_blank_search_term_is_rejected(self):
        with self.assertRaises(ValueError):
            search_open_food_facts("   ")

    @patch("data_sources.requests.get")
    def test_search_normalises_catalogue_record(self, mocked_get):
        response = Mock()
        response.json.return_value = {
            "products": [{
                "code": "12345", "product_name": "Example oats",
                "brands": "Example Brand", "categories": "Breakfast foods",
                "quantity": "500 g",
            }]
        }
        mocked_get.return_value = response

        result = search_open_food_facts("oats", 20)

        self.assertEqual(result.loc[0, "product_name"], "Example oats")
        self.assertEqual(result.loc[0, "barcode"], "12345")
        self.assertIn("/product/12345", result.loc[0, "source_url"])
        response.raise_for_status.assert_called_once()

    @patch("data_sources.requests.get")
    def test_barcode_lookup_returns_none_for_missing_product(self, mocked_get):
        response = Mock()
        response.json.return_value = {"status": 0}
        mocked_get.return_value = response

        self.assertIsNone(get_open_food_facts_product("123456"))
        response.raise_for_status.assert_called_once()

    def test_combine_returns_standard_empty_schema(self):
        result = combine_product_data(pd.DataFrame())
        self.assertTrue(result.empty)
        self.assertEqual(list(result.columns), STANDARD_COLUMNS)


if __name__ == "__main__":
    unittest.main()
