# File: backend/agents/optimization_agent.py
"""
Optimization Agent for generating and analyzing assortment optimization scenarios.
Evaluates different strategies and provides recommendations for optimal assortment performance.
"""

import random
from typing import Any, Dict, List

from loguru import logger

from backend.agents.base_agent import BaseAgent
from backend.models.schemas import AgentType


class OptimizationAgent(BaseAgent):
    """
    Agent responsible for optimizing assortment plans and generating scenarios.
    Analyzes trade-offs between revenue, margin, and risk to recommend optimal strategies.
    """

    def __init__(self):
        super().__init__(AgentType.OPTIMIZER, timeout_seconds=45)

        # Optimization scenario templates
        self.scenario_templates = {
            "conservative": {
                "description": "Risk-averse approach focusing on proven performers",
                "risk_multiplier": 0.3,
                "revenue_multiplier": 0.95,
                "margin_boost": 0.02
            },
            "aggressive": {
                "description": "High-growth strategy with trend-focused and new items",
                "risk_multiplier": 0.8,
                "revenue_multiplier": 1.25,
                "margin_boost": 0.08
            },
            "balanced": {
                "description": "Optimal balance of risk, revenue, and margin",
                "risk_multiplier": 0.45,
                "revenue_multiplier": 1.12,
                "margin_boost": 0.05
            },
            "margin_focused": {
                "description": "Prioritizes margin improvement over revenue growth",
                "risk_multiplier": 0.35,
                "revenue_multiplier": 1.03,
                "margin_boost": 0.12
            },
            "volume_focused": {
                "description": "Maximizes sales volume and market penetration",
                "risk_multiplier": 0.55,
                "revenue_multiplier": 1.35,
                "margin_boost": 0.01
            }
        }

    async def _execute_task(self, task_input: Dict[str, Any]) -> Dict[str, Any]:
        """
        Generate optimization scenarios and recommend best approach.

        Args:
            task_input: Contains base_plan, optimization_goals, constraints

        Returns:
            Optimization scenarios with analysis and recommendations
        """
        # Extract input parameters
        base_plan = self._safe_get(task_input, "base_plan", {})
        optimization_goals = self._safe_get(task_input, "optimization_goals", ["revenue", "margin"])
        constraints = self._safe_get(task_input, "constraints", {})

        logger.info(f"Optimizing plan with goals: {optimization_goals}")

        # Determine base revenue for scenario calculations
        base_revenue = self._estimate_base_revenue(base_plan, constraints)

        # Generate scenarios
        scenarios = []
        scenario_names = self._select_scenarios(optimization_goals)

        for scenario_name in scenario_names:
            scenario = self._generate_scenario(
                scenario_name, 
                base_revenue, 
                base_plan,
                constraints
            )
            scenarios.append(scenario)

        # Determine recommended scenario
        recommended_scenario = self._recommend_best_scenario(scenarios, optimization_goals)

        # Generate insights
        insights = self._generate_optimization_insights(scenarios, optimization_goals, constraints)

        result = {
            "optimization_scenarios": scenarios,
            "recommended_scenario": recommended_scenario,
            "key_insights": insights,
            "optimization_criteria": optimization_goals,
            "base_revenue_estimate": base_revenue,
            "metadata": {
                "scenarios_generated": len(scenarios),
                "optimization_method": "multi_objective_scenario_analysis",
                "confidence_level": "high"
            }
        }

        logger.info(f"Generated {len(scenarios)} scenarios, recommending '{recommended_scenario}'")
        return result

    def _estimate_base_revenue(self, base_plan: Dict[str, Any], constraints: Dict[str, Any]) -> float:
        """Estimate base revenue from plan parameters"""
        # Use budget as base estimate, then apply multipliers
        budget = constraints.get("budget", 500000)
        season = constraints.get("season", "current")

        # Revenue is typically 2-4x the cost/budget
        revenue_multiple = 2.8

        # Seasonal adjustments
        seasonal_multipliers = {
            "summer": 1.15,
            "winter": 1.05,
            "spring": 1.1,
            "fall": 1.08,
            "current": 1.12
        }

        base_revenue = budget * revenue_multiple
        seasonal_factor = seasonal_multipliers.get(season, 1.0)

        return base_revenue * seasonal_factor

    def _select_scenarios(self, optimization_goals: List[str]) -> List[str]:
        """Select relevant scenarios based on optimization goals"""
        if "revenue" in optimization_goals and "margin" in optimization_goals:
            return ["conservative", "balanced", "aggressive"]
        elif "margin" in optimization_goals:
            return ["conservative", "margin_focused", "balanced"]
        elif "revenue" in optimization_goals:
            return ["balanced", "aggressive", "volume_focused"]
        else:
            return ["conservative", "balanced", "aggressive"]

    def _generate_scenario(
        self, 
        scenario_name: str, 
        base_revenue: float,
        base_plan: Dict[str, Any],
        constraints: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Generate a specific optimization scenario"""
        template = self.scenario_templates[scenario_name]

        # Calculate scenario metrics
        projected_revenue = base_revenue * template["revenue_multiplier"]
        margin_improvement = template["margin_boost"]
        risk_score = template["risk_multiplier"]

        # Add some randomness for realism
        projected_revenue *= random.uniform(0.95, 1.05)
        margin_improvement *= random.uniform(0.8, 1.2)
        risk_score *= random.uniform(0.85, 1.15)

        # Ensure risk score stays within bounds
        risk_score = max(0.1, min(0.9, risk_score))

        scenario = {
            "scenario_id": scenario_name,
            "description": template["description"],
            "projected_revenue": round(projected_revenue, 2),
            "margin_improvement": round(margin_improvement, 3),
            "risk_score": round(risk_score, 2),
            "implementation_complexity": self._assess_complexity(scenario_name),
            "expected_timeline": self._estimate_timeline(scenario_name)
        }

        return scenario

    def _assess_complexity(self, scenario_name: str) -> str:
        """Assess implementation complexity for scenario"""
        complexity_map = {
            "conservative": "Low",
            "balanced": "Medium", 
            "aggressive": "High",
            "margin_focused": "Medium",
            "volume_focused": "High"
        }
        return complexity_map.get(scenario_name, "Medium")

    def _estimate_timeline(self, scenario_name: str) -> str:
        """Estimate implementation timeline for scenario"""
        timeline_map = {
            "conservative": "4-6 weeks",
            "balanced": "6-8 weeks",
            "aggressive": "8-12 weeks", 
            "margin_focused": "6-10 weeks",
            "volume_focused": "10-14 weeks"
        }
        return timeline_map.get(scenario_name, "6-8 weeks")

    def _recommend_best_scenario(self, scenarios: List[Dict[str, Any]], goals: List[str]) -> str:
        """Recommend best scenario based on optimization goals"""
        if not scenarios:
            return "balanced"

        # Score scenarios based on goals
        best_scenario = None
        best_score = -1

        for scenario in scenarios:
            score = 0

            if "revenue" in goals:
                # Higher revenue is better
                revenue_score = scenario["projected_revenue"] / max(s["projected_revenue"] for s in scenarios)
                score += revenue_score * 0.4

            if "margin" in goals:
                # Higher margin improvement is better
                margin_score = scenario["margin_improvement"] / max(s["margin_improvement"] for s in scenarios)
                score += margin_score * 0.4

            # Lower risk is generally better
            max_risk = max(s["risk_score"] for s in scenarios)
            risk_penalty = scenario["risk_score"] / max_risk
            score -= risk_penalty * 0.2

            if score > best_score:
                best_score = score
                best_scenario = scenario["scenario_id"]

        return best_scenario or "balanced"

    def _generate_optimization_insights(
        self, 
        scenarios: List[Dict[str, Any]], 
        goals: List[str],
        constraints: Dict[str, Any]
    ) -> List[str]:
        """Generate actionable insights from optimization analysis"""
        insights = []

        if not scenarios:
            return ["Unable to generate insights without scenario data"]

        # Revenue insights
        revenue_range = max(s["projected_revenue"] for s in scenarios) - min(s["projected_revenue"] for s in scenarios)
        if revenue_range > 200000:
            insights.append(f"Scenario selection could impact revenue by up to ${revenue_range:,.0f}")

        # Risk insights
        high_risk_scenarios = [s for s in scenarios if s["risk_score"] > 0.6]
        if high_risk_scenarios:
            insights.append("High-risk scenarios show significant upside potential but require careful monitoring")

        # Margin insights
        best_margin_scenario = max(scenarios, key=lambda s: s["margin_improvement"])
        if best_margin_scenario["margin_improvement"] > 0.08:
            insights.append(f"'{best_margin_scenario['scenario_id']}' scenario offers exceptional margin improvement potential")

        # Implementation insights
        complex_scenarios = [s for s in scenarios if s.get("implementation_complexity") == "High"]
        if complex_scenarios:
            insights.append("Complex scenarios may require additional resources and extended timelines")

        # Regional insights
        categories = constraints.get("categories", [])
        if len(categories) > 2:
            insights.append("Consider regional customization to maximize performance across diverse categories")

        return insights[:4]  # Return top 4 insights


# Agent instance for registration
optimization_agent = OptimizationAgent()
