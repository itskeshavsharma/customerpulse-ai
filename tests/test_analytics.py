import unittest
import pandas as pd
import numpy as np
import sys
import os

# Append project root to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services.analytics_service import profile_dataset, clean_dataset

class TestAnalyticsModule(unittest.TestCase):
    def setUp(self):
        # Create a mock dataframe with mixed features, missing values, and duplicates
        self.mock_data = pd.DataFrame({
            "id": [1, 2, 3, 4, 4],  # duplicate row index 4
            "val": [10.0, np.nan, 30.0, 40.0, 40.0],  # missing value at index 1
            "label": ["A", "B", "C", "D", "D"]
        })

    def test_profile_dataset(self):
        profile = profile_dataset(self.mock_data)
        
        self.assertEqual(profile["rows"], 5)
        self.assertEqual(profile["cols"], 3)
        self.assertEqual(profile["duplicate_rows"], 1)  # one duplicate row
        self.assertEqual(profile["missing_cells"], 1)   # one missing val
        
        # Verify stats inference
        self.assertIn("val", profile["columns"])
        self.assertEqual(profile["columns"]["val"]["missing_count"], 1)
        self.assertEqual(profile["columns"]["val"]["stats"]["median"], 35.0)

    def test_clean_dataset(self):
        # Test deduplication and median imputation
        cleaned = clean_dataset(self.mock_data, drop_duplicates=True, impute_method="median")
        
        # Deduplicated: rows should be 4
        self.assertEqual(len(cleaned), 4)
        # Imputed: "val" column should have no null values
        self.assertFalse(cleaned["val"].isnull().any())
        # Imputed value at index 1 should be the median (30.0)
        self.assertEqual(cleaned.iloc[1]["val"], 30.0)
        
        # Test drop rows strategy
        dropped = clean_dataset(self.mock_data, drop_duplicates=True, impute_method="drop_rows")
        # Row 1 has Nan, Row 4 is duplicate. Deduplicated & dropped Nan = 3 rows remaining
        self.assertEqual(len(dropped), 3)

if __name__ == "__main__":
    unittest.main()
