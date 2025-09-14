# File: backend/agents/seed_planner_agent.py
"""
Seed Planner Agent for generating initial assortment plans.
Handles assortment creation based on season, categories, and business constraints.
"""

import random
from typing import Any, Dict, List

from loguru import logger

from backend.agents.base_agent import BaseAgent
from backend.models.schemas import AgentType


class SeedPlannerAgent(BaseAgent):
    """
    Agent responsible for generating initial assortment seed plans.
    Creates product assortments based on seasonal trends, categories, and business constraints.
    """

    def __init__(self):
        super().__init__(AgentType.SEED_PLANNER, timeout_seconds=30)

        # Mock data for demo purposes - in production, this would come from databases
        self.category_multipliers = {
            "apparel": 30,
            "accessories": 20, 
            "shoes": 25,
            "bags": 15,
            "jewelry": 10,
        }

        self.seasonal_factors = {
            "spring": 1.1,
            "summer": 1.3,
            "fall": 1.2,
            "winter": 1.0,
            "current": 1.15,
        }

        self.store_clusters = [
            {"cluster_id": "urban", "stores": 45, "multiplier": 1.4},
            {"cluster_id": "suburban", "stores": 78, "multiplier": 1.2},
            {"cluster_id": "rural", "stores": 23, "multiplier": 0.8},
        ]

    async def _execute_task(self, task_input: Dict[str, Any]) -> Dict[str, Any]:
        """
        Generate assortment seed plan based on input parameters.

        Args:
            task_input: Contains season, categories, budget, constraints

        Returns:
            Generated assortment plan with SKU distribution and recommendations
        """
        # Validate required inputs
        season = self._safe_get(task_input, "season", "current")
        categories = self._safe_get(task_input, "categories", ["apparel"])
        budget = self._safe_get(task_input, "budget", 500000)

        logger.info(f"Generating assortment plan for {season} season with budget ${budget:,}")

        # Calculate total SKUs based on categories and seasonal factors
        base_skus = sum(self.category_multipliers.get(cat, 20) for cat in categories)
        seasonal_factor = self.seasonal_factors.get(season.lower(), 1.0)
        total_skus = int(base_skus * seasonal_factor)

        # Calculate budget allocation (85-95% of total budget)
        allocation_rate = random.uniform(0.85, 0.95)
        budget_allocated = budget * allocation_rate

        # Generate category breakdown
        category_breakdown = {}
        for category in categories:
            cat_skus = int(self.category_multipliers.get(category, 20) * seasonal_factor)
            category_breakdown[category] = {
                "skus_planned": cat_skus,
                "description": f"{cat_skus} SKUs planned for {category}",
                "seasonal_factor": seasonal_factor
            }

        # Generate store cluster distribution
        clusters = []
        for cluster in self.store_clusters:
            cluster_skus = int(total_skus * cluster["multiplier"] * 0.4)  # 40% base allocation
            clusters.append({
                "cluster_id": cluster["cluster_id"],
                "stores": cluster["stores"],
                "skus": cluster_skus,
                "description": f"{cluster['stores']} stores in {cluster['cluster_id']} cluster"
            })

        # Generate insights and recommendations
        recommendations = self._generate_recommendations(season, categories, budget_allocated)

        # Calculate confidence score based on data quality
        confidence_score = self._calculate_confidence(season, categories, budget)

        result = {
            "assortment_plan": {
                "season": season,
                "total_skus": total_skus,
                "budget_allocated": budget_allocated,
                "budget_utilization": allocation_rate,
                "categories": category_breakdown,
                "store_clusters": clusters,
                "planning_horizon": "12_weeks"  # Standard planning horizon
            },
            "confidence_score": confidence_score,
            "recommendations": recommendations,
            "metadata": {
                "input_categories": categories,
                "seasonal_factor_applied": seasonal_factor,
                "planning_method": "category_multiplier_with_seasonal_adjustment"
            }
        }

        logger.info(f"Generated plan with {total_skus} SKUs and ${budget_allocated:,.0f} budget")
        return result

    def _generate_recommendations(self, season: str, categories: List[str], budget: float) -> List[str]:
        """Generate contextual recommendations based on plan parameters"""
        recommendations = []

        # Budget-based recommendations
        if budget > 1000000:
            recommendations.append("Consider premium product lines given the substantial budget")
        elif budget < 250000:
            recommendations.append("Focus on high-velocity, proven performers due to budget constraints")

        # Seasonal recommendations
        if season.lower() == "summer":
            recommendations.append("Include trending sustainable and eco-friendly options")
            recommendations.append("Plan for vacation and outdoor activity products")
        elif season.lower() == "winter":
            recommendations.append("Focus on seasonal and holiday-themed merchandise")
            recommendations.append("Consider cold-weather performance requirements")

        # Category-specific recommendations
        if "apparel" in categories:
            recommendations.append("Ensure size curve optimization across all store clusters")

        if "accessories" in categories:
            recommendations.append("Consider fast fashion trends and shorter lifecycle planning")

        # Default recommendations
        recommendations.extend([
            "Monitor competitor pricing and assortment strategies",
            "Plan for regional customization based on local preferences",
            "Consider implementing A/B testing for new product introductions"
        ])

        return recommendations[:4]  # Return top 4 recommendations

    def _calculate_confidence(self, season: str, categories: List[str], budget: float) -> float:
        """Calculate confidence score based on input data quality"""
        confidence = 0.7  # Base confidence

        # Boost confidence for known seasons
        if season.lower() in self.seasonal_factors:
            confidence += 0.1

        # Boost confidence for known categories
        known_categories = len([cat for cat in categories if cat in self.category_multipliers])
        confidence += (known_categories / len(categories)) * 0.15

        # Boost confidence for reasonable budgets
        if 100000 <= budget <= 2000000:
            confidence += 0.05

        return min(confidence, 0.98)  # Cap at 98%


# Agent instance for registration
seed_planner_agent = SeedPlannerAgent()
