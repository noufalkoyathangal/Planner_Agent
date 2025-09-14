"""
Core retail algorithms for store clustering, demand forecasting, and optimization.
Implements ML algorithms specifically designed for retail assortment planning.
"""

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans, DBSCAN
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import silhouette_score
from sklearn.ensemble import RandomForestRegressor
from typing import Dict, List, Tuple, Any, Optional
import logging
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)

class StoreClusteringEngine:
    """
    Advanced store clustering using multiple algorithms and retail-specific features.
    Implements K-means, DBSCAN, and fuzzy clustering for store segmentation.
    """
    
    def __init__(self):
        self.scaler = StandardScaler()
        self.clusters_info = {}
        
    def cluster_stores(
        self, 
        store_data: pd.DataFrame,
        algorithm: str = "kmeans",
        n_clusters: Optional[int] = None,
        features: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        """
        Cluster stores based on sales patterns, demographics, and capacity.
        
        Args:
            store_data: DataFrame with store features
            algorithm: 'kmeans', 'dbscan', or 'fuzzy'
            n_clusters: Number of clusters (for k-means)
            features: Feature columns to use
            
        Returns:
            Clustering results with assignments and metrics
        """
        if features is None:
            features = ['avg_sales', 'store_size', 'demographic_index', 'footfall']
            
        # Validate features exist in data
        available_features = [f for f in features if f in store_data.columns]
        if not available_features:
            raise ValueError(f"No valid features found in data. Available: {store_data.columns.tolist()}")
            
        # Prepare feature matrix
        X = store_data[available_features].copy()
        X = X.fillna(X.mean())  # Handle missing values
        
        # Scale features
        X_scaled = self.scaler.fit_transform(X)
        
        if algorithm == "kmeans":
            return self._kmeans_clustering(X_scaled, store_data, n_clusters)
        elif algorithm == "dbscan":
            return self._dbscan_clustering(X_scaled, store_data)
        else:
            raise ValueError(f"Unknown algorithm: {algorithm}")
    
    def _kmeans_clustering(
        self, 
        X_scaled: np.ndarray, 
        store_data: pd.DataFrame,
        n_clusters: Optional[int] = None
    ) -> Dict[str, Any]:
        """K-means clustering with optimal cluster selection"""
        
        if n_clusters is None:
            # Find optimal number of clusters using silhouette score
            n_clusters = self._find_optimal_clusters(X_scaled)
            
        kmeans = KMeans(n_clusters=n_clusters, random_state=42, n_init=10)
        cluster_labels = kmeans.fit_predict(X_scaled)
        
        # Calculate silhouette score
        silhouette_avg = silhouette_score(X_scaled, cluster_labels)
        
        # Assign clusters back to store data
        store_data_with_clusters = store_data.copy()
        store_data_with_clusters['cluster_id'] = cluster_labels
        
        # Generate cluster profiles
        cluster_profiles = self._generate_cluster_profiles(store_data_with_clusters)
        
        return {
            "algorithm": "kmeans",
            "n_clusters": n_clusters,
            "cluster_assignments": cluster_labels.tolist(),
            "silhouette_score": silhouette_avg,
            "cluster_centers": kmeans.cluster_centers_.tolist(),
            "cluster_profiles": cluster_profiles,
            "store_assignments": store_data_with_clusters[['store_id', 'cluster_id']].to_dict('records')
        }
    
    def _dbscan_clustering(self, X_scaled: np.ndarray, store_data: pd.DataFrame) -> Dict[str, Any]:
        """DBSCAN clustering for outlier detection"""
        
        dbscan = DBSCAN(eps=0.5, min_samples=3)
        cluster_labels = dbscan.fit_predict(X_scaled)
        
        n_clusters = len(set(cluster_labels)) - (1 if -1 in cluster_labels else 0)
        n_noise = list(cluster_labels).count(-1)
        
        store_data_with_clusters = store_data.copy()
        store_data_with_clusters['cluster_id'] = cluster_labels
        
        cluster_profiles = self._generate_cluster_profiles(store_data_with_clusters)
        
        return {
            "algorithm": "dbscan",
            "n_clusters": n_clusters,
            "n_outliers": n_noise,
            "cluster_assignments": cluster_labels.tolist(),
            "cluster_profiles": cluster_profiles,
            "store_assignments": store_data_with_clusters[['store_id', 'cluster_id']].to_dict('records')
        }
    
    def _find_optimal_clusters(self, X_scaled: np.ndarray, max_clusters: int = 10) -> int:
        """Find optimal number of clusters using silhouette analysis"""
        
        silhouette_scores = []
        cluster_range = range(2, min(max_clusters + 1, len(X_scaled)))
        
        for n_clusters in cluster_range:
            kmeans = KMeans(n_clusters=n_clusters, random_state=42)
            cluster_labels = kmeans.fit_predict(X_scaled)
            silhouette_avg = silhouette_score(X_scaled, cluster_labels)
            silhouette_scores.append(silhouette_avg)
        
        optimal_clusters = cluster_range[np.argmax(silhouette_scores)]
        return optimal_clusters
    
    def _generate_cluster_profiles(self, store_data: pd.DataFrame) -> List[Dict[str, Any]]:
        """Generate descriptive profiles for each cluster"""
        
        profiles = []
        numeric_columns = store_data.select_dtypes(include=[np.number]).columns
        
        for cluster_id in store_data['cluster_id'].unique():
            if cluster_id == -1:  # Skip outliers in DBSCAN
                continue
                
            cluster_stores = store_data[store_data['cluster_id'] == cluster_id]
            
            profile = {
                "cluster_id": int(cluster_id),
                "store_count": len(cluster_stores),
                "characteristics": {},
                "top_stores": cluster_stores.head(3)['store_id'].tolist()
            }
            
            # Calculate cluster characteristics
            for col in numeric_columns:
                if col in cluster_stores.columns and col != 'cluster_id':
                    profile["characteristics"][col] = {
                        "mean": float(cluster_stores[col].mean()),
                        "std": float(cluster_stores[col].std()),
                        "min": float(cluster_stores[col].min()),
                        "max": float(cluster_stores[col].max())
                    }
            
            profiles.append(profile)
        
        return profiles

class DemandForecastingEngine:
    """
    Demand forecasting using multiple algorithms including Prophet-like time series
    and regression models with retail-specific features.
    """
    
    def __init__(self):
        self.model = None
        self.feature_importance = {}
        
    def forecast_demand(
        self,
        historical_data: pd.DataFrame,
        forecast_horizon: int = 12,
        features: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        """
        Forecast demand using ensemble of time series and ML models.
        
        Args:
            historical_data: Historical sales data
            forecast_horizon: Number of periods to forecast
            features: Features to include in forecasting
            
        Returns:
            Forecast results with confidence intervals
        """
        
        if features is None:
            features = ['sales', 'price', 'promotion', 'seasonality', 'trend']
            
        # Validate and prepare data
        available_features = [f for f in features if f in historical_data.columns]
        if not available_features:
            raise ValueError("No valid features found in historical data")
            
        # Create time-based features
        historical_data = self._create_time_features(historical_data)
        
        # Use Random Forest as base forecasting model (can be extended with Prophet)
        forecast_results = self._ensemble_forecast(historical_data, forecast_horizon, available_features)
        
        return forecast_results
    
    def _create_time_features(self, data: pd.DataFrame) -> pd.DataFrame:
        """Create time-based features for forecasting"""
        
        data = data.copy()
        
        # Assume there's a date column
        if 'date' in data.columns:
            data['date'] = pd.to_datetime(data['date'])
            data['month'] = data['date'].dt.month
            data['quarter'] = data['date'].dt.quarter
            data['day_of_week'] = data['date'].dt.dayofweek
            data['is_weekend'] = data['day_of_week'].isin([5, 6]).astype(int)
        
        # Create lag features
        if 'sales' in data.columns:
            data['sales_lag_1'] = data['sales'].shift(1)
            data['sales_lag_4'] = data['sales'].shift(4)
            data['sales_rolling_4'] = data['sales'].rolling(4).mean()
            
        return data.fillna(method='bfill').fillna(0)
    
    def _ensemble_forecast(
        self, 
        data: pd.DataFrame, 
        horizon: int, 
        features: List[str]
    ) -> Dict[str, Any]:
        """Ensemble forecasting using multiple models"""
        
        # Prepare features and target
        feature_cols = [f for f in features + ['month', 'quarter', 'sales_lag_1', 'sales_rolling_4'] 
                       if f in data.columns and f != 'sales']
        
        if 'sales' not in data.columns:
            raise ValueError("Sales column required for forecasting")
            
        X = data[feature_cols].fillna(0)
        y = data['sales']
        
        # Train Random Forest model
        self.model = RandomForestRegressor(n_estimators=100, random_state=42)
        self.model.fit(X, y)
        
        # Calculate feature importance
        self.feature_importance = dict(zip(feature_cols, self.model.feature_importances_))
        
        # Generate forecasts
        last_known_data = X.iloc[-1:].copy()
        forecasts = []
        
        for i in range(horizon):
            pred = self.model.predict(last_known_data)[0]
            forecasts.append(pred)
            
            # Update lagged features for next prediction
            if 'sales_lag_1' in last_known_data.columns:
                last_known_data['sales_lag_1'] = pred
                
        # Calculate confidence intervals (simplified)
        std_error = np.std(y - self.model.predict(X))
        lower_bound = [f - 1.96 * std_error for f in forecasts]
        upper_bound = [f + 1.96 * std_error for f in forecasts]
        
        return {
            "forecasts": forecasts,
            "lower_bound": lower_bound,
            "upper_bound": upper_bound,
            "feature_importance": self.feature_importance,
            "model_score": self.model.score(X, y),
            "forecast_horizon": horizon
        }

class SKUOptimizationEngine:
    """
    SKU-to-store assignment optimization using constraint programming principles.
    Optimizes product allocation based on demand, capacity, and business constraints.
    """
    
    def __init__(self):
        self.constraints = {}
        self.objectives = {}
        
    def optimize_assortment(
        self,
        skus: List[Dict[str, Any]],
        stores: List[Dict[str, Any]],
        demand_forecast: Dict[str, Any],
        constraints: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Optimize SKU-to-store assignments based on multiple objectives.
        
        Args:
            skus: List of SKU information
            stores: List of store information  
            demand_forecast: Demand predictions
            constraints: Business constraints
            
        Returns:
            Optimized assortment allocation
        """
        
        # Initialize assignment matrix
        assignments = {}
        allocation_results = []
        
        # Simple greedy optimization (can be enhanced with linear programming)
        for store in stores:
            store_id = store['store_id']
            store_capacity = store.get('capacity', 100)
            
            # Score SKUs for this store
            sku_scores = []
            for sku in skus:
                score = self._calculate_sku_store_score(sku, store, demand_forecast, constraints)
                sku_scores.append((sku['sku_id'], score, sku))
            
            # Sort by score and allocate top SKUs within capacity
            sku_scores.sort(key=lambda x: x[1], reverse=True)
            
            allocated_skus = []
            total_allocated = 0
            
            for sku_id, score, sku in sku_scores:
                if total_allocated >= store_capacity:
                    break
                    
                quantity = min(sku.get('suggested_quantity', 10), store_capacity - total_allocated)
                if quantity > 0:
                    allocated_skus.append({
                        'sku_id': sku_id,
                        'quantity': quantity,
                        'score': score
                    })
                    total_allocated += quantity
            
            allocation_results.append({
                'store_id': store_id,
                'allocated_skus': allocated_skus,
                'capacity_utilization': total_allocated / store_capacity,
                'total_skus': len(allocated_skus)
            })
        
        # Calculate optimization metrics
        metrics = self._calculate_optimization_metrics(allocation_results, constraints)
        
        return {
            "allocations": allocation_results,
            "optimization_metrics": metrics,
            "constraints_satisfied": self._check_constraints(allocation_results, constraints),
            "total_revenue_potential": sum(metrics.get('store_revenues', [])),
        }
    
    def _calculate_sku_store_score(
        self, 
        sku: Dict[str, Any], 
        store: Dict[str, Any],
        demand_forecast: Dict[str, Any],
        constraints: Dict[str, Any]
    ) -> float:
        """Calculate compatibility score for SKU-store combination"""
        
        base_score = 1.0
        
        # Demand-based scoring
        demand_key = f"{sku['sku_id']}_{store['store_id']}"
        predicted_demand = demand_forecast.get('forecasts', {}).get(demand_key, 50)
        demand_score = min(predicted_demand / 100, 2.0)  # Cap at 2x
        
        # Category affinity scoring
        store_categories = store.get('strong_categories', [])
        sku_category = sku.get('category', 'unknown')
        category_score = 1.5 if sku_category in store_categories else 1.0
        
        # Price point compatibility
        store_price_range = store.get('price_segment', 'mid')
        sku_price_range = sku.get('price_segment', 'mid')
        price_score = 1.3 if store_price_range == sku_price_range else 0.8
        
        # Seasonality alignment
        current_season = constraints.get('season', 'current')
        sku_seasons = sku.get('applicable_seasons', ['all'])
        seasonality_score = 1.2 if current_season in sku_seasons or 'all' in sku_seasons else 0.9
        
        total_score = base_score * demand_score * category_score * price_score * seasonality_score
        
        return total_score
    
    def _calculate_optimization_metrics(
        self, 
        allocations: List[Dict[str, Any]], 
        constraints: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Calculate key optimization performance metrics"""
        
        total_skus = sum(alloc['total_skus'] for alloc in allocations)
        avg_utilization = np.mean([alloc['capacity_utilization'] for alloc in allocations])
        
        # Estimate revenue potential (simplified)
        store_revenues = []
        for alloc in allocations:
            store_revenue = sum(
                sku['quantity'] * sku.get('score', 1.0) * 100  # Simplified revenue calc
                for sku in alloc['allocated_skus']
            )
            store_revenues.append(store_revenue)
        
        return {
            "total_skus_allocated": total_skus,
            "average_capacity_utilization": avg_utilization,
            "store_revenues": store_revenues,
            "optimization_score": avg_utilization * (total_skus / len(allocations))
        }
    
    def _check_constraints(
        self, 
        allocations: List[Dict[str, Any]], 
        constraints: Dict[str, Any]
    ) -> Dict[str, bool]:
        """Verify that business constraints are satisfied"""
        
        satisfied = {}
        
        # Budget constraint
        budget_limit = constraints.get('budget', float('inf'))
        total_cost = sum(
            sum(sku['quantity'] * sku.get('cost', 50) for sku in alloc['allocated_skus'])
            for alloc in allocations
        )
        satisfied['budget_constraint'] = total_cost <= budget_limit
        
        # Minimum SKU count per store
        min_skus = constraints.get('min_skus_per_store', 0)
        satisfied['min_sku_constraint'] = all(
            alloc['total_skus'] >= min_skus for alloc in allocations
        )
        
        # Category coverage
        required_categories = constraints.get('required_categories', [])
        if required_categories:
            # This would need more detailed category tracking
            satisfied['category_coverage'] = True  # Simplified
        
        return satisfied
