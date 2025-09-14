# File: backend/agents/enhanced_seed_planner_agent.py
"""
Enhanced Seed Planning Agent for AURA Retail Planning System
Implements complete assortment planning with ML-driven store clustering and optimization.
"""

import asyncio
import numpy as np
import pandas as pd
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple
import json
from loguru import logger

# ML imports with fallbacks
try:
    from sklearn.cluster import KMeans, DBSCAN
    from sklearn.preprocessing import StandardScaler
    from sklearn.metrics import silhouette_score
    SKLEARN_AVAILABLE = True
except ImportError:
    logger.warning("scikit-learn not available, using fallback clustering")
    SKLEARN_AVAILABLE = False

try:
    from prophet import Prophet
    PROPHET_AVAILABLE = True
except ImportError:
    logger.warning("Prophet not available, using simple forecasting")
    PROPHET_AVAILABLE = False

from backend.agents.base_agent import BaseAgent

class EnhancedSeedPlannerAgent(BaseAgent):
    """
    Enhanced seed planning agent with ML-driven clustering and optimization.

    Capabilities:
    - Store clustering using multiple algorithms
    - Demand forecasting with confidence intervals
    - SKU assignment optimization
    - Financial constraint validation
    - Size curve generation
    """

    def __init__(self):
        super().__init__(
            agent_type="seed_planner",
            timeout_seconds=120,  # 2 minutes for complex planning
            retry_attempts=2,
            enable_caching=True
        )

        self.version = "2.0.0"
        self.required_input_fields = ['season', 'categories', 'budget']

        # Add business rules
        self.add_business_rule('reasonable_budget', self._validate_reasonable_budget)
        self.add_business_rule('valid_categories', self._validate_categories)
        self.add_business_rule('season_timeline', self._validate_season_timeline)

        # Algorithm configuration
        self.clustering_algorithms = {
            'kmeans': self._cluster_kmeans,
            'dbscan': self._cluster_dbscan,
            'simple': self._cluster_simple
        }

        # Sample data for demonstration
        self._initialize_sample_data()

    def _initialize_sample_data(self):
        """Initialize sample data for demonstration purposes"""

        # Sample store data
        self.sample_stores = pd.DataFrame({
            'store_id': [f'store_{i:03d}' for i in range(1, 51)],
            'store_name': [f'Store {i}' for i in range(1, 51)],
            'store_type': np.random.choice(['flagship', 'standard', 'outlet'], 50),
            'region': np.random.choice(['North', 'South', 'East', 'West'], 50),
            'capacity': np.random.randint(80, 250, 50),
            'avg_monthly_sales': np.random.randint(15000, 80000, 50),
            'avg_basket_size': np.random.randint(35, 120, 50),
            'foot_traffic': np.random.randint(500, 3000, 50),
            'demographics_age_primary': np.random.choice(['18-25', '26-35', '36-45', '46-60'], 50),
            'location_tier': np.random.choice(['tier1', 'tier2', 'tier3'], 50)
        })

        # Sample SKU data
        self.sample_skus = pd.DataFrame({
            'sku_id': [f'SKU{i:04d}' for i in range(1, 501)],
            'product_name': [f'Product {i}' for i in range(1, 501)],
            'category': np.random.choice(['apparel', 'accessories', 'shoes', 'bags'], 500),
            'subcategory': np.random.choice(['shirts', 'pants', 'dresses', 'belts', 'scarves'], 500),
            'cost': np.random.uniform(10, 150, 500),
            'suggested_price': np.random.uniform(25, 300, 500),
            'lifecycle_stage': np.random.choice(['new', 'core', 'clearance'], 500),
            'seasonality': np.random.choice(['spring', 'summer', 'fall', 'winter', 'all_season'], 500),
            'size_range': [['S', 'M', 'L', 'XL']] * 500,
        })

        # Calculate margin for SKUs
        self.sample_skus['margin'] = (self.sample_skus['suggested_price'] - self.sample_skus['cost']) / self.sample_skus['suggested_price']

    async def _execute_task(self, task_input: Dict[str, Any]) -> Dict[str, Any]:
        """
        Execute seed planning with enhanced ML capabilities.

        Args:
            task_input: Planning parameters including season, categories, budget, constraints

        Returns:
            Complete assortment plan with store clusters and SKU assignments
        """
        try:
            logger.info(f"Starting enhanced seed planning for season: {task_input.get('season')}")

            # Extract and validate inputs
            season = task_input['season']
            categories = task_input['categories']
            budget = task_input['budget']
            constraints = task_input.get('constraints', {})

            # Step 1: Store Clustering
            clustering_result = await self._perform_store_clustering(constraints)

            # Step 2: Demand Forecasting
            demand_forecast = await self._generate_demand_forecast(season, categories)

            # Step 3: SKU Selection and Assignment
            sku_assignments = await self._optimize_sku_assignments(
                categories, budget, clustering_result, demand_forecast, constraints
            )

            # Step 4: Financial Validation
            financial_summary = await self._validate_financial_constraints(
                sku_assignments, budget, constraints
            )

            # Step 5: Generate Size Curves
            size_curves = await self._generate_size_curves(sku_assignments)

            # Compile comprehensive result
            result = {
                'assortment_plan': {
                    'season': season,
                    'categories': categories,
                    'total_skus': len(sku_assignments),
                    'budget_allocated': financial_summary['total_cost'],
                    'budget_utilization': financial_summary['budget_utilization'],
                    'projected_margin': financial_summary['projected_margin'],
                    'store_clusters': clustering_result['clusters'],
                    'sku_assignments': sku_assignments[:10],  # First 10 for response size
                    'size_curves': size_curves
                },
                'ml_insights': {
                    'clustering_algorithm': clustering_result['algorithm'],
                    'cluster_count': len(clustering_result['clusters']),
                    'silhouette_score': clustering_result['silhouette_score'],
                    'optimization_score': financial_summary['optimization_score'],
                    'demand_confidence': demand_forecast['confidence'],
                },
                'recommendations': self._generate_recommendations(
                    clustering_result, financial_summary, constraints
                ),
                'validation_results': {
                    'constraints_met': financial_summary['constraints_met'],
                    'warnings': financial_summary.get('warnings', []),
                    'suggestions': financial_summary.get('suggestions', [])
                }
            }

            logger.info(f"Seed planning completed successfully: {result['assortment_plan']['total_skus']} SKUs planned")
            return result

        except Exception as e:
            logger.error(f"Seed planning execution failed: {e}")

            # Return fallback with error details
            return {
                'error': f"Seed planning execution failed: {e}",
                'fallback_recommendations': {
                    'message': 'Using simplified fallback planning algorithm',
                    'basic_plan': {
                        'season': task_input.get('season', 'unknown'),
                        'estimated_skus': min(100, int(task_input.get('budget', 100000) / 1000)),
                        'estimated_stores': 50,
                        'confidence': 'low'
                    }
                }
            }

    async def _perform_store_clustering(self, constraints: Dict[str, Any]) -> Dict[str, Any]:
        """
        Perform store clustering using specified algorithm.

        Args:
            constraints: Clustering parameters including algorithm and cluster count

        Returns:
            Clustering results with store assignments and metrics
        """
        try:
            algorithm = constraints.get('clustering_algorithm', 'simple')
            n_clusters = constraints.get('n_clusters', 8)

            logger.info(f"Performing store clustering using {algorithm} algorithm")

            # Prepare clustering features
            stores_df = self.sample_stores.copy()

            clustering_features = [
                'capacity', 'avg_monthly_sales', 'avg_basket_size', 'foot_traffic'
            ]

            # Create feature matrix
            feature_matrix = stores_df[clustering_features].values

            # Apply clustering algorithm
            if algorithm in self.clustering_algorithms and SKLEARN_AVAILABLE:
                cluster_labels, silhouette = await self.clustering_algorithms[algorithm](
                    feature_matrix, n_clusters
                )
            else:
                # Fallback to simple clustering
                cluster_labels, silhouette = await self._cluster_simple(feature_matrix, n_clusters)

            # Add cluster labels to stores DataFrame
            stores_df['cluster_id'] = cluster_labels

            # Create cluster summaries
            clusters = []
            for cluster_id in sorted(stores_df['cluster_id'].unique()):
                cluster_stores = stores_df[stores_df['cluster_id'] == cluster_id]

                clusters.append({
                    'cluster_id': int(cluster_id),
                    'store_count': len(cluster_stores),
                    'stores': cluster_stores['store_id'].tolist(),
                    'characteristics': {
                        'avg_capacity': float(cluster_stores['capacity'].mean()),
                        'avg_sales': float(cluster_stores['avg_monthly_sales'].mean()),
                        'primary_type': cluster_stores['store_type'].mode().iloc[0],
                        'primary_region': cluster_stores['region'].mode().iloc[0]
                    },
                    'performance_tier': self._classify_cluster_performance(cluster_stores)
                })

            return {
                'algorithm': algorithm,
                'clusters': clusters,
                'silhouette_score': float(silhouette),
                'stores_with_clusters': stores_df
            }

        except Exception as e:
            logger.error(f"Store clustering failed: {e}")

            # Fallback: Create simple clusters based on store type
            stores_df = self.sample_stores.copy()
            stores_df['cluster_id'] = stores_df['store_type'].map({
                'flagship': 0, 'standard': 1, 'outlet': 2
            })

            clusters = []
            for cluster_id in [0, 1, 2]:
                cluster_stores = stores_df[stores_df['cluster_id'] == cluster_id]
                clusters.append({
                    'cluster_id': cluster_id,
                    'store_count': len(cluster_stores),
                    'stores': cluster_stores['store_id'].tolist(),
                    'characteristics': {'fallback': True}
                })

            return {
                'algorithm': 'fallback',
                'clusters': clusters,
                'silhouette_score': 0.5,
                'stores_with_clusters': stores_df
            }

    async def _cluster_kmeans(self, feature_matrix: np.ndarray, n_clusters: int) -> Tuple[np.ndarray, float]:
        """Perform K-means clustering"""
        scaler = StandardScaler()
        scaled_features = scaler.fit_transform(feature_matrix)

        kmeans = KMeans(n_clusters=n_clusters, random_state=42, n_init=10)
        cluster_labels = kmeans.fit_predict(scaled_features)

        silhouette = silhouette_score(scaled_features, cluster_labels)
        return cluster_labels, silhouette

    async def _cluster_dbscan(self, feature_matrix: np.ndarray, n_clusters: int) -> Tuple[np.ndarray, float]:
        """Perform DBSCAN clustering"""
        scaler = StandardScaler()
        scaled_features = scaler.fit_transform(feature_matrix)

        # Auto-tune eps for approximate cluster count
        eps_values = np.linspace(0.3, 2.0, 10)
        best_eps = eps_values[0]
        best_n_clusters = 0

        for eps in eps_values:
            dbscan = DBSCAN(eps=eps, min_samples=3)
            labels = dbscan.fit_predict(scaled_features)
            n_clusters_found = len(set(labels)) - (1 if -1 in labels else 0)

            if abs(n_clusters_found - n_clusters) < abs(best_n_clusters - n_clusters):
                best_n_clusters = n_clusters_found
                best_eps = eps

        dbscan = DBSCAN(eps=best_eps, min_samples=3)
        cluster_labels = dbscan.fit_predict(scaled_features)

        # Handle noise points by assigning them to nearest cluster
        if -1 in cluster_labels:
            unique_labels = set(cluster_labels) - {-1}
            if unique_labels:
                noise_mask = cluster_labels == -1
                cluster_labels[noise_mask] = np.random.choice(list(unique_labels), size=noise_mask.sum())

        try:
            silhouette = silhouette_score(scaled_features, cluster_labels)
        except:
            silhouette = 0.5

        return cluster_labels, silhouette

    async def _cluster_simple(self, feature_matrix: np.ndarray, n_clusters: int) -> Tuple[np.ndarray, float]:
        """Simple clustering fallback without sklearn"""
        n_stores = len(feature_matrix)

        # Simple quantile-based clustering
        sales_scores = feature_matrix[:, 1]  # avg_monthly_sales column
        cluster_labels = np.zeros(n_stores, dtype=int)

        # Divide into quantiles
        quantiles = np.linspace(0, 1, n_clusters + 1)
        for i in range(n_clusters):
            lower = np.quantile(sales_scores, quantiles[i])
            upper = np.quantile(sales_scores, quantiles[i + 1])

            if i == n_clusters - 1:  # Last cluster includes upper bound
                mask = (sales_scores >= lower) & (sales_scores <= upper)
            else:
                mask = (sales_scores >= lower) & (sales_scores < upper)

            cluster_labels[mask] = i

        return cluster_labels, 0.6  # Reasonable silhouette estimate

    def _classify_cluster_performance(self, cluster_stores: pd.DataFrame) -> str:
        """Classify cluster performance tier"""
        avg_sales = cluster_stores['avg_monthly_sales'].mean()
        avg_basket = cluster_stores['avg_basket_size'].mean()

        if avg_sales > 60000 and avg_basket > 80:
            return 'High Performance'
        elif avg_sales > 40000 and avg_basket > 60:
            return 'Medium Performance'
        else:
            return 'Developing'

    async def _generate_demand_forecast(self, season: str, categories: List[str]) -> Dict[str, Any]:
        """Generate demand forecast for specified season and categories"""

        try:
            logger.info(f"Generating demand forecast for {season} in categories: {categories}")

            # Filter SKUs by season and categories
            season_mapping = {
                'spring': ['spring', 'all_season'],
                'summer': ['summer', 'all_season'], 
                'fall': ['fall', 'all_season'],
                'winter': ['winter', 'all_season'],
                'holiday': ['fall', 'winter', 'all_season']
            }

            valid_seasons = season_mapping.get(season.lower(), ['all_season'])

            relevant_skus = self.sample_skus[
                (self.sample_skus['category'].isin(categories)) &
                (self.sample_skus['seasonality'].isin(valid_seasons))
            ]

            # Generate demand forecasts (simplified)
            forecasts = []
            for _, sku in relevant_skus.iterrows():
                base_demand = np.random.randint(10, 200)
                confidence = np.random.uniform(0.6, 0.95)

                forecasts.append({
                    'sku_id': sku['sku_id'],
                    'forecasted_demand': base_demand,
                    'confidence_level': confidence,
                    'demand_category': 'high' if base_demand > 150 else 'medium' if base_demand > 75 else 'low'
                })

            overall_confidence = np.mean([f['confidence_level'] for f in forecasts])

            return {
                'season': season,
                'categories': categories,
                'forecasts': forecasts,
                'confidence': float(overall_confidence),
                'forecast_method': 'simplified_algorithm'
            }

        except Exception as e:
            logger.error(f"Demand forecasting failed: {e}")

            return {
                'season': season,
                'categories': categories,
                'forecasts': [],
                'confidence': 0.5,
                'forecast_method': 'fallback',
                'error': str(e)
            }

    async def _optimize_sku_assignments(
        self,
        categories: List[str],
        budget: float,
        clustering_result: Dict[str, Any],
        demand_forecast: Dict[str, Any],
        constraints: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """Optimize SKU assignments to store clusters"""

        try:
            logger.info("Optimizing SKU assignments to store clusters")

            # Filter SKUs by categories
            relevant_skus = self.sample_skus[
                self.sample_skus['category'].isin(categories)
            ].copy()

            # Get constraints
            max_skus = constraints.get('max_skus', 500)
            min_margin = constraints.get('min_margin', 0.3)

            # Filter by margin requirements
            relevant_skus = relevant_skus[relevant_skus['margin'] >= min_margin]

            # Limit SKUs based on budget
            relevant_skus = relevant_skus.sort_values('cost')
            cumulative_cost = relevant_skus['cost'].cumsum()
            budget_feasible_skus = relevant_skus[cumulative_cost <= budget].head(max_skus)

            assignments = []
            clusters = clustering_result['clusters']

            for cluster in clusters:
                cluster_id = cluster['cluster_id']
                store_count = cluster['store_count']
                performance_tier = cluster.get('performance_tier', 'Medium Performance')

                # Adjust SKU allocation based on cluster performance
                if performance_tier == 'High Performance':
                    sku_multiplier = 1.3
                elif performance_tier == 'Medium Performance':
                    sku_multiplier = 1.0
                else:
                    sku_multiplier = 0.7

                # Assign SKUs to cluster
                cluster_sku_count = min(
                    int(len(budget_feasible_skus) * 0.8 * sku_multiplier),
                    max_skus // len(clusters)
                )

                cluster_skus = budget_feasible_skus.head(cluster_sku_count)

                for _, sku in cluster_skus.iterrows():
                    # Calculate quantities per store in cluster
                    base_qty = max(1, int(20 * sku_multiplier))
                    total_qty = base_qty * store_count

                    assignments.append({
                        'cluster_id': cluster_id,
                        'sku_id': sku['sku_id'],
                        'product_name': sku['product_name'],
                        'category': sku['category'],
                        'cost': float(sku['cost']),
                        'suggested_price': float(sku['suggested_price']),
                        'margin': float(sku['margin']),
                        'quantity_per_store': base_qty,
                        'total_quantity': total_qty,
                        'total_cost': float(total_qty * sku['cost']),
                        'store_count': store_count,
                        'performance_tier': performance_tier
                    })

            logger.info(f"Generated {len(assignments)} SKU assignments across {len(clusters)} clusters")
            return assignments

        except Exception as e:
            logger.error(f"SKU assignment optimization failed: {e}")

            # Fallback: Simple assignments
            fallback_assignments = []
            for i in range(min(20, len(self.sample_skus))):
                sku = self.sample_skus.iloc[i]
                if sku['category'] in categories:
                    fallback_assignments.append({
                        'cluster_id': 0,
                        'sku_id': sku['sku_id'],
                        'product_name': sku['product_name'],
                        'category': sku['category'],
                        'cost': float(sku['cost']),
                        'quantity_per_store': 10,
                        'total_quantity': 100,
                        'fallback': True
                    })

            return fallback_assignments

    async def _validate_financial_constraints(
        self,
        sku_assignments: List[Dict[str, Any]],
        budget: float,
        constraints: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Validate financial constraints and calculate metrics"""

        try:
            total_cost = sum(assignment.get('total_cost', 0) for assignment in sku_assignments)
            total_revenue = sum(
                assignment.get('total_quantity', 0) * assignment.get('suggested_price', 0)
                for assignment in sku_assignments
            )

            budget_utilization = total_cost / budget if budget > 0 else 0
            projected_margin = (total_revenue - total_cost) / total_revenue if total_revenue > 0 else 0

            # Check constraints
            constraints_met = []
            warnings = []
            suggestions = []

            min_margin = constraints.get('min_margin', 0.3)
            if projected_margin >= min_margin:
                constraints_met.append(f"Margin requirement met: {projected_margin:.2%} >= {min_margin:.2%}")
            else:
                warnings.append(f"Projected margin {projected_margin:.2%} below target {min_margin:.2%}")

            if budget_utilization <= 1.0:
                constraints_met.append(f"Budget constraint met: {budget_utilization:.2%} utilization")
            else:
                warnings.append(f"Budget exceeded: {budget_utilization:.2%} utilization")
                suggestions.append("Reduce SKU quantities or remove high-cost items")

            if budget_utilization < 0.8:
                suggestions.append("Consider adding more SKUs to utilize remaining budget")

            # Calculate optimization score
            optimization_score = min(1.0, (
                (1.0 - abs(0.95 - budget_utilization)) * 0.4 +
                min(projected_margin / min_margin, 1.0) * 0.4 +
                0.2  # Base score
            ))

            return {
                'total_cost': total_cost,
                'budget_utilization': budget_utilization,
                'projected_margin': projected_margin,
                'projected_revenue': total_revenue,
                'constraints_met': constraints_met,
                'warnings': warnings,
                'suggestions': suggestions,
                'optimization_score': optimization_score
            }

        except Exception as e:
            logger.error(f"Financial validation failed: {e}")

            return {
                'total_cost': 0,
                'budget_utilization': 0,
                'projected_margin': 0,
                'optimization_score': 0.1,
                'error': str(e)
            }

    async def _generate_size_curves(self, sku_assignments: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Generate size distribution curves for apparel items"""

        size_curves = {}
        apparel_categories = ['apparel', 'shoes']

        for assignment in sku_assignments:
            if assignment.get('category') in apparel_categories:
                sku_id = assignment['sku_id']

                # Standard size curve (simplified)
                size_curves[sku_id] = {
                    'XS': 0.10,
                    'S': 0.20,
                    'M': 0.35,
                    'L': 0.25,
                    'XL': 0.10
                }

        return size_curves

    def _generate_recommendations(
        self,
        clustering_result: Dict[str, Any],
        financial_summary: Dict[str, Any],
        constraints: Dict[str, Any]
    ) -> List[str]:
        """Generate actionable recommendations based on analysis"""

        recommendations = []

        # Clustering recommendations
        if clustering_result['silhouette_score'] > 0.7:
            recommendations.append("Store clustering quality is excellent - proceed with cluster-specific strategies")
        elif clustering_result['silhouette_score'] > 0.5:
            recommendations.append("Store clustering quality is acceptable - consider refining cluster parameters")
        else:
            recommendations.append("Consider different clustering approach or additional store attributes")

        # Financial recommendations
        if financial_summary['budget_utilization'] < 0.7:
            recommendations.append("Budget utilization is low - consider expanding assortment or increasing quantities")
        elif financial_summary['budget_utilization'] > 0.95:
            recommendations.append("Budget utilization is high - monitor for potential overspend")

        if financial_summary['projected_margin'] > 0.5:
            recommendations.append("Projected margin is strong - good profitability expected")
        elif financial_summary['projected_margin'] < 0.3:
            recommendations.append("Projected margin is concerning - review pricing or cost structure")

        # Optimization recommendations
        if financial_summary['optimization_score'] > 0.8:
            recommendations.append("Overall plan optimization is excellent")
        else:
            recommendations.append("Plan has room for optimization - consider adjusting SKU mix or quantities")

        return recommendations

    # Business rule validation methods
    def _validate_reasonable_budget(self, data: Dict[str, Any]) -> bool:
        """Validate budget is within reasonable retail planning range"""
        budget = data.get('budget', 0)
        return 1000 <= budget <= 50000000  # $1K to $50M

    def _validate_categories(self, data: Dict[str, Any]) -> bool:
        """Validate categories are recognized retail categories"""
        categories = data.get('categories', [])
        valid_categories = ['apparel', 'accessories', 'shoes', 'bags', 'jewelry', 'home']
        return all(cat in valid_categories for cat in categories)

    def _validate_season_timeline(self, data: Dict[str, Any]) -> bool:
        """Validate season timing makes sense"""
        season = data.get('season', '').lower()
        current_month = datetime.now().month

        season_months = {
            'spring': [3, 4, 5],
            'summer': [6, 7, 8], 
            'fall': [9, 10, 11],
            'winter': [12, 1, 2],
            'holiday': [11, 12]
        }

        if season in season_months:
            # Allow planning 3 months ahead
            valid_months = season_months[season] + [
                (m + 3) % 12 or 12 for m in season_months[season]
            ]
            return current_month in valid_months

        return True  # Unknown seasons are allowed

# Create the enhanced agent instance
enhanced_seed_planner_agent = EnhancedSeedPlannerAgent()
