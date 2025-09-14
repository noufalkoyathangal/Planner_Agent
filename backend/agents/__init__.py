
"""
AURA Agents Package - Complete Agent Registry
Exports all available agents for the retail planning orchestration system.
"""

from .base_agent import BaseAgent

# Import all enhanced retail planning agents
try:
    from .seed_planner_agent import enhanced_seed_planner_agent, EnhancedSeedPlannerAgent
except ImportError:
    enhanced_seed_planner_agent = None
    EnhancedSeedPlannerAgent = None

try:
    from .buy_plan_agent import buy_plan_agent, BuyPlanAgent
except ImportError:
    buy_plan_agent = None
    BuyPlanAgent = None

try:
    from .pre_allocation_agent import pre_allocation_agent, PreAllocationAgent
except ImportError:
    pre_allocation_agent = None
    PreAllocationAgent = None

# Import legacy agents (if they exist)
try:
    from .seed_planner_agent import seed_planner_agent, SeedPlannerAgent
except ImportError:
    seed_planner_agent = None
    SeedPlannerAgent = None

try:
    from .optimization_agent import optimization_agent, OptimizationAgent
except ImportError:
    optimization_agent = None
    OptimizationAgent = None

# Complete Agent Registry for orchestration system
AGENT_REGISTRY = {}

# Register enhanced agents (preferred)
if enhanced_seed_planner_agent:
    AGENT_REGISTRY["seed_planner"] = enhanced_seed_planner_agent
    AGENT_REGISTRY["enhanced_seed_planner"] = enhanced_seed_planner_agent

if buy_plan_agent:
    AGENT_REGISTRY["buy_planner"] = buy_plan_agent
    AGENT_REGISTRY["buy_plan"] = buy_plan_agent

if pre_allocation_agent:
    AGENT_REGISTRY["allocator"] = pre_allocation_agent
    AGENT_REGISTRY["pre_allocation"] = pre_allocation_agent
    AGENT_REGISTRY["allocation"] = pre_allocation_agent

if optimization_agent:
    AGENT_REGISTRY["optimizer"] = optimization_agent
    AGENT_REGISTRY["optimization"] = optimization_agent

# Register legacy agents as fallbacks
if seed_planner_agent and "seed_planner" not in AGENT_REGISTRY:
    AGENT_REGISTRY["seed_planner"] = seed_planner_agent

# Agent type mapping for easy lookup
AGENT_TYPE_MAPPING = {
    "assortment_planning": "seed_planner",
    "seed_planning": "seed_planner", 
    "buy_planning": "buy_planner",
    "purchase_orders": "buy_planner",
    "allocation_planning": "allocator",
    "store_allocation": "allocator",
    "optimization": "optimizer",
    "scenario_analysis": "optimizer"
}

def get_agent(agent_name: str):
    """
    Get agent instance by name.
    
    Args:
        agent_name: Agent name or type
        
    Returns:
        Agent instance or None if not found
    """
    # Direct lookup
    if agent_name in AGENT_REGISTRY:
        return AGENT_REGISTRY[agent_name]
    
    # Type mapping lookup
    if agent_name in AGENT_TYPE_MAPPING:
        agent_key = AGENT_TYPE_MAPPING[agent_name]
        return AGENT_REGISTRY.get(agent_key)
    
    return None

def get_available_agents():
    """Get list of all available agents."""
    return list(AGENT_REGISTRY.keys())

def get_agent_info():
    """Get information about all registered agents."""
    info = {}
    for name, agent in AGENT_REGISTRY.items():
        if agent:
            info[name] = {
                "class": agent.__class__.__name__,
                "type": getattr(agent, 'agent_type', 'unknown'),
                "timeout": getattr(agent, 'timeout_seconds', 60),
                "available": True
            }
    return info

def validate_agents():
    """Validate that all critical agents are available."""
    critical_agents = ["seed_planner", "buy_planner", "allocator"]
    missing_agents = []
    
    for agent_name in critical_agents:
        if agent_name not in AGENT_REGISTRY or AGENT_REGISTRY[agent_name] is None:
            missing_agents.append(agent_name)
    
    if missing_agents:
        print(f"⚠️  Warning: Missing critical agents: {missing_agents}")
        return False
    
    print(f"✅ All critical agents available: {critical_agents}")
    return True

# Export all available classes and instances
exports = ["BaseAgent", "AGENT_REGISTRY", "AGENT_TYPE_MAPPING", 
          "get_agent", "get_available_agents", "get_agent_info", "validate_agents"]

# Add agent classes to exports
if EnhancedSeedPlannerAgent:
    exports.extend(["EnhancedSeedPlannerAgent", "enhanced_seed_planner_agent"])
    
if BuyPlanAgent:
    exports.extend(["BuyPlanAgent", "buy_plan_agent"])
    
if PreAllocationAgent:
    exports.extend(["PreAllocationAgent", "pre_allocation_agent"])
    
if OptimizationAgent:
    exports.extend(["OptimizationAgent", "optimization_agent"])
    
if SeedPlannerAgent:
    exports.extend(["SeedPlannerAgent", "seed_planner_agent"])

__all__ = exports

