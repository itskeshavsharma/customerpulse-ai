import pandas as pd
import numpy as np
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler
from sklearn.ensemble import RandomForestClassifier, IsolationForest
from sklearn.metrics.pairwise import cosine_similarity
from utils.logger import logger

def detect_outliers_isolation_forest(dataframe: pd.DataFrame, contamination: float = 0.05) -> pd.Series:
    """
    Train an Isolation Forest model to detect multi-dimensional outlier records.
    Returns a pandas Series where -1 indicates anomaly, and 1 indicates normal.
    """
    try:
        numeric_cols = dataframe.select_dtypes(include=[np.number]).columns
        if len(numeric_cols) == 0:
            logger.warning("No numeric columns found for Isolation Forest anomaly detection.")
            return pd.Series(1, index=dataframe.index)
            
        scaler = StandardScaler()
        scaled_data = scaler.fit_transform(dataframe[numeric_cols].fillna(0))
        
        model = IsolationForest(contamination=contamination, random_state=42)
        outliers = model.fit_predict(scaled_data)
        logger.info("Executed Isolation Forest anomaly detection pipeline successfully.")
        return pd.Series(outliers, index=dataframe.index)
    except Exception as e:
        logger.error(f"Failed Isolation Forest training: {str(e)}")
        return pd.Series(1, index=dataframe.index)

def train_customer_segmentation(df: pd.DataFrame, n_clusters: int = 4) -> pd.DataFrame:
    """
    Compute customer RFM (Recency, Frequency, Monetary) metrics and
    cluster them using Scikit-learn's K-Means model.
    """
    try:
        # Check required fields, fallback if not found
        cust_col = "Customer_ID" if "Customer_ID" in df.columns else df.select_dtypes(include=["object"]).columns[0]
        rev_col = "Revenue" if "Revenue" in df.columns else df.select_dtypes(include=[np.number]).columns[0]
        date_col = "Date" if "Date" in df.columns else None
        
        # Calculate Frequency and Monetary values
        cust_grouped = df.groupby(cust_col).agg(
            Frequency=(rev_col, "count"),
            Monetary=(rev_col, "sum")
        ).reset_index()
        
        # Calculate Recency if date exists
        if date_col:
            df[date_col] = pd.to_datetime(df[date_col])
            max_date = df[date_col].max()
            recency_df = df.groupby(cust_col).agg(
                Last_Purchase=(date_col, "max")
            ).reset_index()
            recency_df["Recency"] = (max_date - recency_df["Last_Purchase"]).dt.days
            rfm_df = pd.merge(cust_grouped, recency_df[[cust_col, "Recency"]], on=cust_col)
        else:
            # Fallback mock Recency if date does not exist
            np.random.seed(42)
            rfm_df = cust_grouped.copy()
            rfm_df["Recency"] = np.random.randint(1, 100, size=len(rfm_df))
            
        # Standardize features
        scaler = StandardScaler()
        features = ["Recency", "Frequency", "Monetary"]
        scaled_features = scaler.fit_transform(rfm_df[features].fillna(0))
        
        # Run K-Means Clustering
        kmeans = KMeans(n_clusters=n_clusters, random_state=42, n_init=10)
        rfm_df["Cluster"] = kmeans.fit_predict(scaled_features)
        
        # Map clusters to business segment names based on cluster metrics
        cluster_means = rfm_df.groupby("Cluster")["Monetary"].mean().sort_values(ascending=False)
        segment_map = {}
        labels = ["Champions", "Loyal Customers", "At Risk", "Hibernating"]
        for i, cluster_idx in enumerate(cluster_means.index):
            segment_map[cluster_idx] = labels[min(i, len(labels) - 1)]
            
        rfm_df["Segment"] = rfm_df["Cluster"].map(segment_map)
        logger.info("Successfully trained K-Means Customer Segmentation model.")
        return rfm_df
    except Exception as e:
        logger.error(f"Error in customer segmentation pipeline: {str(e)}")
        raise e

def predict_customer_churn(df: pd.DataFrame) -> pd.DataFrame:
    """
    Train a Random Forest Classifier to predict customer churn probability.
    """
    try:
        cust_col = "Customer_ID" if "Customer_ID" in df.columns else df.select_dtypes(include=["object"]).columns[0]
        rev_col = "Revenue" if "Revenue" in df.columns else df.select_dtypes(include=[np.number]).columns[0]
        date_col = "Date" if "Date" in df.columns else None
        
        # Build features from customer behaviors
        rfm_df = train_customer_segmentation(df)
        
        # Synthetic Target variable: 1 if Recency > median, else 0 (representing churn)
        median_recency = rfm_df["Recency"].median()
        rfm_df["Target_Churned"] = (rfm_df["Recency"] > median_recency).astype(int)
        
        # Features & Target split
        X = rfm_df[["Recency", "Frequency", "Monetary"]]
        y = rfm_df["Target_Churned"]
        
        # Train Random Forest Classifier
        clf = RandomForestClassifier(n_estimators=50, random_state=42)
        clf.fit(X, y)
        
        # Predict Churn probability scores
        rfm_df["Churn_Probability"] = clf.predict_proba(X)[:, 1]
        logger.info("Successfully trained Random Forest Churn Predictor model.")
        return rfm_df[[cust_col, "Churn_Probability"]]
    except Exception as e:
        logger.error(f"Error in churn predictor pipeline: {str(e)}")
        raise e

def recommend_products(df: pd.DataFrame, customer_id: str, top_n: int = 3) -> list:
    """
    Collaborative filtering product recommendations based on
    Cosine Similarity on user-product buy matrices.
    """
    try:
        cust_col = "Customer_ID" if "Customer_ID" in df.columns else df.select_dtypes(include=["object"]).columns[0]
        prod_col = "Product" if "Product" in df.columns else "Category" if "Category" in df.columns else None
        rev_col = "Revenue" if "Revenue" in df.columns else df.select_dtypes(include=[np.number]).columns[0]
        
        if not prod_col:
            return ["No Products Found"]
            
        # Group to build User-Product matrix
        user_prod_matrix = df.groupby([cust_col, prod_col])[rev_col].sum().unstack(fill_value=0)
        
        if customer_id not in user_prod_matrix.index:
            # Fallback to overall popular products
            logger.warning(f"Customer {customer_id} not found in matrix. Returning popular products.")
            return list(df.groupby(prod_col)[rev_col].sum().sort_values(ascending=False).index[:top_n])
            
        # Calculate Customer Similarity matrix
        similarity_matrix = cosine_similarity(user_prod_matrix)
        similarity_df = pd.DataFrame(similarity_matrix, index=user_prod_matrix.index, columns=user_prod_matrix.index)
        
        # Get similar customer ID weights
        similar_users = similarity_df[customer_id].sort_values(ascending=False)[1:6]  # top 5 similar
        
        # Calculate recommendations scores
        rec_scores = {}
        target_purchases = user_prod_matrix.loc[customer_id]
        
        for sim_user, sim_weight in similar_users.items():
            sim_purchases = user_prod_matrix.loc[sim_user]
            for prod, purchase_amt in sim_purchases.items():
                # Recommend products the target customer hasn't purchased yet
                if target_purchases[prod] == 0:
                    rec_scores[prod] = rec_scores.get(prod, 0.0) + (purchase_amt * sim_weight)
                    
        # Sort and return top list
        sorted_recs = sorted(rec_scores.items(), key=lambda x: x[1], reverse=True)
        recs = [prod for prod, score in sorted_recs[:top_n]]
        
        # Fallback to popularity list if not enough recommendations
        if len(recs) < top_n:
            popular_prods = list(df.groupby(prod_col)[rev_col].sum().sort_values(ascending=False).index)
            for prod in popular_prods:
                if prod not in recs and target_purchases.get(prod, 0) == 0:
                    recs.append(prod)
                if len(recs) >= top_n:
                    break
                    
        logger.info(f"Generated product recommendations for customer: {customer_id}")
        return recs[:top_n]
    except Exception as e:
        logger.error(f"Error in recommendations pipeline: {str(e)}")
        return ["Error generating recommendations"]



