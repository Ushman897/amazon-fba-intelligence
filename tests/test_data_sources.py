import io
import unittest

import pandas as pd

from data_sources import STANDARD_COLUMNS, combine_product_data, import_products_csv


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

    def test_combine_returns_standard_empty_schema(self):
        result = combine_product_data(pd.DataFrame())
        self.assertTrue(result.empty)
        self.assertEqual(list(result.columns), STANDARD_COLUMNS)


if __name__ == "__main__":
    unittest.main()
