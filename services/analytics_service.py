"""
Calculates Diagnostic profiles (Cohorts, RFM Segments, and statistical summaries).
"""
import pandas as pd
import numpy as np
import streamlit as st
from utils.logger import logger

def profile_dataset(df: pd.DataFrame) -> dict:
    """
    Profile a pandas DataFrame to generate detailed metrics,
    including row/column count, missing cell counts, duplicates, 
    data types, and a compound Dataset Health Score.
    """
    try:
        total_rows = len(df)
        total_cols = len(df.columns)
        total_cells = total_rows * total_cols
        
        if total_cells == 0:
            return {
                "rows": 0, "cols": 0, "cells": 0, "missing_cells": 0,
                "missing_pct": 0.0, "duplicate_rows": 0, "duplicate_pct": 0.0,
                "columns": {}, "health_score": 0.0
            }
            
        # Calculate missing values
        missing_by_col = df.isnull().sum().to_dict()
        total_missing = sum(missing_by_col.values())
        missing_pct = (total_missing / total_cells) * 100.0
        
        # Calculate duplicates
        duplicate_count = int(df.duplicated().sum())
        duplicate_pct = (duplicate_count / total_rows) * 100.0
        
        # Profile each column
        columns_profile = {}
        for col in df.columns:
            col_missing = missing_by_col[col]
            col_missing_pct = (col_missing / total_rows) * 100.0
            
            # Simple inference of column data type
            dtype_str = str(df[col].dtype)
            unique_count = int(df[col].nunique())
            
            # Basic summary stats if numeric
            stats = {}
            if np.issubdtype(df[col].dtype, np.number):
                stats = {
                    "min": float(df[col].min()) if not pd.isna(df[col].min()) else None,
                    "max": float(df[col].max()) if not pd.isna(df[col].max()) else None,
                    "mean": float(df[col].mean()) if not pd.isna(df[col].mean()) else None,
                    "median": float(df[col].median()) if not pd.isna(df[col].median()) else None
                }
                
            columns_profile[col] = {
                "dtype": dtype_str,
                "missing_count": int(col_missing),
                "missing_pct": round(col_missing_pct, 2),
                "unique_count": unique_count,
                "stats": stats
            }
            
        # Compute Dataset Health Score
        # Start at 100.0. Deduct based on missing cells (up to 50pts) and duplicates (up to 30pts)
        missing_deduction = (total_missing / total_cells) * 50.0
        duplicate_deduction = (duplicate_count / total_rows) * 30.0
        
        # Extra penalty for mixed data types (Object columns with mixed numeric/strings)
        mixed_penalty = 0.0
        for col in df.columns:
            if df[col].dtype == 'object':
                # Check if there are both numbers and strings in the object column
                has_numeric = df[col].apply(lambda x: isinstance(x, (int, float)) and not pd.isna(x)).any()
                has_string = df[col].apply(lambda x: isinstance(x, str)).any()
                if has_numeric and has_string:
                    mixed_penalty += 5.0  # 5 points penalty per mixed column
                    
        health_score = 100.0 - missing_deduction - duplicate_deduction - min(mixed_penalty, 20.0)
        health_score = max(0.0, round(health_score, 1))
        
        return {
            "rows": total_rows,
            "cols": total_cols,
            "cells": total_cells,
            "missing_cells": int(total_missing),
            "missing_pct": round(missing_pct, 2),
            "duplicate_rows": duplicate_count,
            "duplicate_pct": round(duplicate_pct, 2),
            "columns": columns_profile,
            "health_score": health_score
        }
    except Exception as e:
        logger.error(f"Error profiling dataset: {str(e)}")
        raise e

def clean_dataset(df: pd.DataFrame, drop_duplicates: bool = True, impute_method: str = "median") -> pd.DataFrame:
    """
    Clean the dataframe based on user configuration.
    """
    try:
        cleaned_df = df.copy()
        
        # Deduplication
        if drop_duplicates:
            cleaned_df = cleaned_df.drop_duplicates()
            logger.info("Removed duplicate rows from dataset.")
            
        # Missing value imputation
        if impute_method in ["mean", "median"]:
            for col in cleaned_df.columns:
                if np.issubdtype(cleaned_df[col].dtype, np.number):
                    if impute_method == "mean":
                        fill_val = cleaned_df[col].mean()
                    else:
                        fill_val = cleaned_df[col].median()
                    cleaned_df[col] = cleaned_df[col].fillna(fill_val)
        elif impute_method == "drop_rows":
            cleaned_df = cleaned_df.dropna()
            logger.info("Dropped rows with missing cells.")
            
        return cleaned_df
    except Exception as e:
        logger.error(f"Error during dataset cleaning: {str(e)}")
        raise e

def calculate_rfm_segments(dataframe):
    pass

def calculate_cohort_retention(dataframe):
    pass

@st.cache_data
def generate_synthetic_analytics_data() -> pd.DataFrame:
    """Generate mock corporate dataset to populate views on initial launch."""
    np.random.seed(42)
    rows = 500
    
    dates = pd.date_range(start="2026-01-01", periods=rows, freq="h")
    customer_ids = [f"CUST-{np.random.randint(1000, 2000)}" for _ in range(rows)]
    products = np.random.choice(["Fabric Pro", "Power Nodes", "Notion Vault", "Model Core", "Intel Flow"], size=rows)
    categories = np.random.choice(["Software", "Compute", "Cloud Storage", "AI Compute"], size=rows)
    regions = np.random.choice(["North America", "Europe", "Asia-Pacific", "Latin America"], size=rows)
    revenues = np.random.uniform(50.0, 1500.0, size=rows)
    segments = np.random.choice(["Champions", "Loyal Customers", "At Risk", "Hibernating", "New Customers"], size=rows)
    
    df = pd.DataFrame({
        "Date": dates,
        "Customer_ID": customer_ids,
        "Product": products,
        "Category": categories,
        "Region": regions,
        "Revenue": revenues,
        "Segment": segments
    })
    
    # Introduce some artificial missingness and duplicates for cleaning tests if needed
    return df


