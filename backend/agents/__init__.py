# File: backend/agents/__init__.py
"""
Agents package initialization.
Exports all available agents for the orchestration system.
"""

from .base_agent import BaseAgent
from .seed_planner_agent import seed_planner_agent, SeedPlannerAgent
from .optimization_agent import optimization_agent, OptimizationAgent

# Agent registry for easy lookup
AGENT_REGISTRY = {
    "seed_planner": seed_planner_agent,
    "optimizer": optimization_agent,
}

__all__ = [
    "BaseAgent",
    "SeedPlannerAgent", 
    "seed_planner_agent",
    "OptimizationAgent",
    "optimization_agent",
    "AGENT_REGISTRY",
]
