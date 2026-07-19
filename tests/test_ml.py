import unittest
import pandas as pd
import numpy as np
import sys
import os

# Append project root to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services.ml_service import (
    train_customer_segmentation,
    predict_customer_churn,
    recommend_products,
    detect_outliers_isolation_forest
)

class TestMLModule(unittest.TestCase):
    def setUp(self):
        # Create a mock transactional dataset
        np.random.seed(42)
        rows = 100
        dates = pd.date_range(start="2026-01-01", periods=rows, freq="D")
        customer_ids = [f"CUST-{np.random.randint(1001, 1010)}" for _ in range(rows)]
        products = np.random.choice(["ProdA", "ProdB", "ProdC", "ProdD"], size=rows)
        revenues = np.random.uniform(10.0, 500.0, size=rows)
        
        self.mock_df = pd.DataFrame({
            "Date": dates,
            "Customer_ID": customer_ids,
            "Product": products,
            "Revenue": revenues
        })

    def test_isolation_forest(self):
        outliers = detect_outliers_isolation_forest(self.mock_df, contamination=0.1)
        self.assertEqual(len(outliers), len(self.mock_df))
        # Ensure outputs are -1 (outlier) or 1 (inlier)
        self.assertTrue(set(outliers.unique()).issubset({1, -1}))

    def test_customer_segmentation(self):
        segments_df = train_customer_segmentation(self.mock_df, n_clusters=3)
        self.assertIn("Segment", segments_df.columns)
        self.assertIn("Monetary", segments_df.columns)
        # Verify mapping worked
        self.assertFalse(segments_df["Segment"].isnull().any())
        self.assertTrue(len(segments_df) > 0)

    def test_churn_prediction(self):
        churn_df = predict_customer_churn(self.mock_df)
        self.assertIn("Churn_Probability", churn_df.columns)
        # Probabilities must be within [0, 1]
        self.assertTrue((churn_df["Churn_Probability"] >= 0.0).all())
        self.assertTrue((churn_df["Churn_Probability"] <= 1.0).all())

    def test_product_recommendations(self):
        cust_id = "CUST-1005"
        recs = recommend_products(self.mock_df, cust_id, top_n=2)
        self.assertEqual(len(recs), 2)
        # Must return valid products from mock categories
        self.assertTrue(set(recs).issubset({"ProdA", "ProdB", "ProdC", "ProdD"}))

if __name__ == "__main__":
    unittest.main()
