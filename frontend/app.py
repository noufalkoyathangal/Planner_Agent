"""
Enhanced AURA Streamlit Application with Guided PRD Demo Flow
Demonstrates complete retail planning workflow as specified in PRD document.
"""

import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import httpx
import asyncio
import json
from datetime import datetime, date, timedelta
from typing import Dict, List, Any, Optional
import io
from dataclasses import dataclass
import time

# Configure Streamlit page
st.set_page_config(
    page_title="AURA - Retail Planning Demo",
    page_icon="🛍️",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Enhanced CSS for demo styling
st.markdown("""
<style>
    .main-header {
        font-size: 2.5rem;
        color: #1f77b4;
        text-align: center;
        margin-bottom: 2rem;
        border-bottom: 3px solid #1f77b4;
        padding-bottom: 1rem;
    }
    
    .demo-step {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        padding: 1rem;
        border-radius: 10px;
        color: white;
        margin: 1rem 0;
        border-left: 5px solid #f39c12;
    }
    
    .demo-completed {
        background: linear-gradient(135deg, #56ab2f 0%, #a8e6cf 100%);
        padding: 1rem;
        border-radius: 10px;
        color: white;
        margin: 1rem 0;
        border-left: 5px solid #27ae60;
    }
    
    .demo-current {
        background: linear-gradient(135deg, #f39c12 0%, #f1c40f 100%);
        padding: 1rem;
        border-radius: 10px;
        color: white;
        margin: 1rem 0;
        border-left: 5px solid #e67e22;
        animation: pulse 2s infinite;
    }
    
    @keyframes pulse {
        0% { transform: scale(1); }
        50% { transform: scale(1.02); }
        100% { transform: scale(1); }
    }
    
    .metric-card {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        padding: 1rem;
        border-radius: 10px;
        color: white;
        text-align: center;
        margin: 0.5rem 0;
    }
    
    .status-success { color: #27ae60; font-weight: bold; }
    .status-pending { color: #f39c12; font-weight: bold; }
    .status-error { color: #e74c3c; font-weight: bold; }
    
    .workflow-step {
        border: 2px solid #3498db;
        border-radius: 8px;
        padding: 1rem;
        margin: 0.5rem 0;
        background-color: #f8f9fa;
    }
    
    .api-response {
        background-color: #2c3e50;
        color: #ecf0f1;
        padding: 1rem;
        border-radius: 5px;
        font-family: monospace;
        font-size: 12px;
        max-height: 300px;
        overflow-y: auto;
    }
</style>
""", unsafe_allow_html=True)

# Configuration
API_BASE_URL = "http://localhost:8000/api/v1"

@dataclass
class DemoState:
    """Demo flow state management"""
    current_step: int = 0
    completed_steps: List[int] = None
    seed_plan_result: Dict = None
    buy_plan_result: Dict = None
    allocation_result: Dict = None
    workflow_id: str = None
    
    def __post_init__(self):
        if self.completed_steps is None:
            self.completed_steps = []

# Initialize session state
if 'demo_state' not in st.session_state:
    st.session_state.demo_state = DemoState()

if 'api_responses' not in st.session_state:
    st.session_state.api_responses = []

class APIClient:
    """Enhanced API client with error handling"""
    
    def __init__(self, base_url: str):
        self.base_url = base_url
    
    async def post(self, endpoint: str, data: Dict[str, Any], params: Dict[str, Any] = None) -> Dict[str, Any]:
        """Make async POST request with error handling"""
        try:
            async with httpx.AsyncClient(timeout=60.0) as client:
                response = await client.post(
                    f"{self.base_url}{endpoint}", 
                    json=data, 
                    params=params or {}
                )
                response.raise_for_status()
                return response.json()
        except httpx.HTTPStatusError as e:
            return {
                "success": False,
                "error": f"HTTP {e.response.status_code}: {e.response.text}",
                "status_code": e.response.status_code
            }
        except Exception as e:
            return {
                "success": False, 
                "error": str(e),
                "error_type": type(e).__name__
            }
    
    async def get(self, endpoint: str, params: Dict[str, Any] = None) -> Dict[str, Any]:
        """Make async GET request with error handling"""
        try:
            async with httpx.AsyncClient() as client:
                response = await client.get(
                    f"{self.base_url}{endpoint}", 
                    params=params or {}
                )
                response.raise_for_status()
                return response.json()
        except Exception as e:
            return {"success": False, "error": str(e)}

# Initialize API client
api_client = APIClient(API_BASE_URL)

def run_async(coro):
    """Helper to run async functions in Streamlit"""
    try:
        loop = asyncio.get_event_loop()
        return loop.run_until_complete(coro)
    except RuntimeError:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        return loop.run_until_complete(coro)

def log_api_response(step_name: str, response: Dict[str, Any]):
    """Log API response for debugging"""
    timestamp = datetime.now().strftime("%H:%M:%S")
    st.session_state.api_responses.append({
        'timestamp': timestamp,
        'step': step_name,
        'response': response
    })

def display_demo_header():
    """Display demo header with progress"""
    st.markdown('<div class="main-header">🛍️ AURA - Complete PRD Demo Flow</div>', unsafe_allow_html=True)
    
    # Demo progress
    demo_steps = [
        "🏥 System Health Check",
        "🌱 Seed Planning (Agent 1)",
        "🔄 Scenario Optimization", 
        "🛒 Buy Plan Generation (Agent 2)",
        "📦 Store Allocation (Agent 3)",
        "✅ Workflow Approval",
        "📤 Export & Integration"
    ]
    
    progress = (st.session_state.demo_state.current_step + 1) / len(demo_steps)
    st.progress(progress)
    
    col1, col2, col3 = st.columns([1, 2, 1])
    with col2:
        st.markdown(f"**Step {st.session_state.demo_state.current_step + 1}/{len(demo_steps)}: {demo_steps[st.session_state.demo_state.current_step]}**")

def display_demo_sidebar():
    """Enhanced sidebar for demo navigation"""
    st.sidebar.markdown("### 🎯 PRD Demo Flow")
    
    demo_steps = [
        ("🏥", "Health Check", 0),
        ("🌱", "Seed Planning", 1), 
        ("🔄", "Optimization", 2),
        ("🛒", "Buy Planning", 3),
        ("📦", "Allocation", 4),
        ("✅", "Approval", 5),
        ("📤", "Export", 6)
    ]
    
    current_step = st.session_state.demo_state.current_step
    
    for icon, name, step_num in demo_steps:
        if step_num in st.session_state.demo_state.completed_steps:
            status_icon = "✅"
            status_class = "demo-completed"
        elif step_num == current_step:
            status_icon = "▶️"
            status_class = "demo-current"
        else:
            status_icon = "⏳"
            status_class = "demo-step"
        
        st.sidebar.markdown(f"""
        <div class="{status_class}">
            {status_icon} {icon} {name}
        </div>
        """, unsafe_allow_html=True)
    
    st.sidebar.markdown("---")
    
    # Demo controls
    st.sidebar.markdown("### 🎮 Demo Controls")
    
    col1, col2 = st.sidebar.columns(2)
    with col1:
        if st.button("⏮️ Previous", key="prev_step"):
            if st.session_state.demo_state.current_step > 0:
                st.session_state.demo_state.current_step -= 1
                st.rerun()
    
    with col2:
        if st.button("⏭️ Next", key="next_step"):
            if st.session_state.demo_state.current_step < 6:
                st.session_state.demo_state.current_step += 1
                st.rerun()
    
    if st.sidebar.button("🔄 Reset Demo"):
        st.session_state.demo_state = DemoState()
        st.session_state.api_responses = []
        st.rerun()
    
    # API Responses Log
    if st.session_state.api_responses:
        st.sidebar.markdown("### 📋 API Responses")
        for i, response in enumerate(st.session_state.api_responses[-3:]):  # Show last 3
            with st.sidebar.expander(f"{response['step']} - {response['timestamp']}"):
                if response['response'].get('success'):
                    st.success("✅ Success")
                else:
                    st.error("❌ Error")
                st.json(response['response'])

def step_0_system_health():
    """Step 0: System Health Check"""
    st.header("🏥 System Health Check")
    
    st.markdown("""
    ### Welcome to AURA PRD Complete Demo!
    
    This demo will walk you through the complete retail planning workflow as specified in the PRD document:
    
    1. **Seed Plan Agent** - ML-driven assortment planning
    2. **Optimization Scenarios** - What-if analysis  
    3. **Buy Plan Agent** - Vendor management & PO generation
    4. **Pre-Allocation Agent** - Store allocation optimization
    5. **Workflow Management** - Approval processes
    6. **Export Integration** - ERP publishing
    
    Let's start by checking system health...
    """)
    
    if st.button("🚀 Start Health Check", type="primary"):
        with st.spinner("Checking system health..."):
            # Call health check API
            health_result = run_async(api_client.get("/health"))
            log_api_response("Health Check", health_result)
            
            if health_result.get("overall_healthy"):
                st.success("✅ System is healthy and ready!")
                
                # Display health metrics
                col1, col2, col3 = st.columns(3)
                
                with col1:
                    st.metric("System Status", "Healthy" if health_result.get("overall_healthy") else "Issues")
                
                with col2:
                    agents = health_result.get("services", {}).get("agents", {})
                    healthy_agents = sum(1 for v in agents.values() if v)
                    st.metric("Active Agents", f"{healthy_agents}/{len(agents)}")
                
                with col3:
                    workflow_engine = health_result.get("services", {}).get("workflow_engine", {})
                    st.metric("Active Workflows", workflow_engine.get("active_workflows", 0))
                
                # Show detailed health info
                with st.expander("Detailed Health Information"):
                    st.json(health_result)
                
                # Mark step as completed and move to next
                st.session_state.demo_state.completed_steps.append(0)
                st.session_state.demo_state.current_step = 1
                
                st.info("✅ Health check completed! Click 'Next' or the button below to proceed to Seed Planning.")
                if st.button("🌱 Proceed to Seed Planning"):
                    st.rerun()
                    
            else:
                st.error("❌ System health check failed!")
                st.json(health_result)

def step_1_seed_planning():
    """Step 1: Seed Planning with Real API"""
    st.header("🌱 Seed Assortment Planning (Agent 1)")
    
    st.markdown("""
    ### AURA Vision - See the First Plan
    
    The Seed Plan Agent uses ML algorithms to:
    - **Cluster stores** based on performance and demographics
    - **Forecast demand** using historical data and trends
    - **Optimize SKU assignments** with financial constraints
    - **Generate size curves** for apparel items
    """)
    
    # Planning parameters with realistic defaults
    col1, col2 = st.columns(2)
    
    with col1:
        season = st.selectbox(
            "Season",
            ["spring_2025", "summer_2025", "fall_2025", "winter_2025"],
            index=0
        )
        
        categories = st.multiselect(
            "Product Categories",
            ["apparel", "accessories", "shoes", "bags"],
            default=["apparel", "accessories"]
        )
        
        budget = st.number_input(
            "Planning Budget ($)",
            min_value=100000,
            max_value=5000000,
            value=750000,
            step=50000
        )
    
    with col2:
        clustering_algorithm = st.selectbox(
            "Store Clustering Algorithm",
            ["kmeans", "dbscan", "simple"],
            index=0,
            help="ML algorithm for store clustering"
        )
        
        n_clusters = st.number_input(
            "Target Number of Clusters",
            min_value=3,
            max_value=15,
            value=8
        )
        
        min_margin = st.slider(
            "Minimum Margin Requirement",
            0.20, 0.60, 0.40, 0.05,
            help="Minimum gross margin for SKU selection"
        )
    
    # Advanced constraints
    with st.expander("Advanced Planning Constraints"):
        col3, col4 = st.columns(2)
        with col3:
            max_skus = st.number_input("Max SKUs per Plan", 100, 1000, 500)
            regional_factors = st.checkbox("Apply Regional Factors", True)
        with col4:
            seasonal_adjustments = st.checkbox("Seasonal Demand Adjustments", True)
            vm_priorities = st.checkbox("VM Priority Rules", True)
    
    if st.button("🚀 Generate Seed Plan", type="primary"):
        # Prepare API request
        request_data = {
            "season": season,
            "categories": categories,
            "budget": budget,
            "constraints": {
                "clustering_algorithm": clustering_algorithm,
                "n_clusters": n_clusters,
                "min_margin": min_margin,
                "max_skus": max_skus,
                "regional_factors": regional_factors,
                "seasonal_adjustments": seasonal_adjustments,
                "vm_priorities": vm_priorities
            },
            "clustering_algorithm": clustering_algorithm,
            "n_clusters": n_clusters
        }
        
        # Show progress
        progress_bar = st.progress(0)
        status_text = st.empty()
        
        try:
            status_text.text("🔄 Calling Seed Planning API...")
            progress_bar.progress(20)
            
            # Make actual API call
            result = run_async(api_client.post(
                "/planning/seed-plan",
                request_data,
                {"user_id": "demo_user"}
            ))
            
            progress_bar.progress(100)
            status_text.empty()
            progress_bar.empty()
            
            log_api_response("Seed Planning", result)
            
            if result.get("success"):
                st.success("✅ Seed plan generated successfully!")
                
                # Store result for next steps
                st.session_state.demo_state.seed_plan_result = result
                st.session_state.demo_state.workflow_id = result.get("workflow_id")
                
                # Display results
                display_seed_plan_results(result)
                
                # Mark step completed
                st.session_state.demo_state.completed_steps.append(1)
                st.session_state.demo_state.current_step = 2
                
                if st.button("🔄 Proceed to Scenario Optimization"):
                    st.rerun()
                    
            else:
                st.error("❌ Seed planning failed!")
                st.markdown(f"**Error:** {result.get('error', 'Unknown error')}")
                
                # Show fallback if available
                if result.get('fallback_recommendations'):
                    st.warning("Using fallback recommendations:")
                    st.json(result['fallback_recommendations'])
                
                # Show full response for debugging
                with st.expander("Full API Response"):
                    st.json(result)
                    
        except Exception as e:
            progress_bar.empty()
            status_text.empty()
            st.error(f"❌ Error calling API: {str(e)}")

def display_seed_plan_results(result: Dict[str, Any]):
    """Display comprehensive seed plan results"""
    
    st.subheader("📊 Seed Plan Results")
    
    # Extract data
    plan = result.get("assortment_plan", {})
    insights = result.get("ml_insights", {})
    
    # Key metrics
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        st.metric(
            "Total SKUs Planned",
            f"{plan.get('total_skus', 0):,}",
            help="Total SKUs in assortment plan"
        )
    
    with col2:
        st.metric(
            "Budget Utilization", 
            f"{plan.get('budget_utilization', 0):.1%}",
            f"${plan.get('budget_allocated', 0):,.0f}"
        )
    
    with col3:
        st.metric(
            "Store Clusters",
            f"{len(plan.get('store_clusters', []))}",
            help="Number of store clusters created"
        )
    
    with col4:
        st.metric(
            "Optimization Score",
            f"{insights.get('optimization_score', 0):.3f}",
            help="ML optimization quality (0-1)"
        )
    
    # Store clustering visualization
    if plan.get('store_clusters'):
        st.subheader("🏪 Store Clustering Results")
        
        cluster_df = pd.DataFrame(plan['store_clusters'])
        
        # Pie chart of store distribution
        fig_pie = px.pie(
            cluster_df,
            values='store_count', 
            names='performance_tier',
            title='Store Distribution by Performance Tier',
            color_discrete_sequence=px.colors.qualitative.Set3
        )
        fig_pie.update_traces(textposition='inside', textinfo='percent+label')
        st.plotly_chart(fig_pie, use_container_width=True)
        
        # Cluster details table
        st.markdown("**Cluster Details:**")
        cluster_display = cluster_df[['cluster_id', 'store_count', 'performance_tier']].copy()
        cluster_display.columns = ['Cluster ID', 'Store Count', 'Performance Tier']
        st.dataframe(cluster_display, use_container_width=True, hide_index=True)
    
    # ML Insights
    st.subheader("🤖 ML Algorithm Insights")
    col1, col2 = st.columns(2)
    
    with col1:
        st.metric("Clustering Algorithm", insights.get('clustering_algorithm', 'Unknown'))
        st.metric("Silhouette Score", f"{insights.get('silhouette_score', 0):.3f}")
    
    with col2:
        st.metric("Demand Confidence", f"{insights.get('demand_confidence', 0):.2%}")
        st.metric("Cluster Count", insights.get('cluster_count', 0))
    
    # Recommendations
    if result.get('recommendations'):
        st.subheader("💡 Strategic Recommendations")
        for i, rec in enumerate(result['recommendations'][:3], 1):
            st.markdown(f"{i}. {rec}")

def step_2_scenario_optimization():
    """Step 2: Scenario Optimization"""
    st.header("🔄 Scenario Optimization (AURA Horizon)")
    
    st.markdown("""
    ### AURA Horizon - Explore Future Possibilities
    
    Create and compare different scenarios to optimize your assortment plan:
    - **What-if analysis** with different parameters
    - **Local context integration** (events, promotions)
    - **Multi-metric scoring** for comparison
    """)
    
    if not st.session_state.demo_state.seed_plan_result:
        st.warning("⚠️ Please complete Seed Planning first!")
        return
    
    # Scenario parameters
    st.subheader("🎯 Scenario Configuration")
    
    col1, col2 = st.columns(2)
    
    with col1:
        scenario_name = st.text_input("Scenario Name", "Holiday Promotion Scenario")
        budget_adjustment = st.slider("Budget Adjustment", -20, 50, 10, 5, 
                                    help="Percentage change from base plan")
        
    with col2:
        promotion_boost = st.slider("Promotional Lift Factor", 1.0, 2.5, 1.3, 0.1)
        regional_focus = st.selectbox("Regional Focus", ["All Regions", "Tier 1 Cities", "Tier 2 Cities"])
    
    # Local context
    with st.expander("Local Context & Events"):
        st.markdown("**Upcoming Events & Promotions:**")
        col3, col4 = st.columns(2)
        
        with col3:
            black_friday = st.checkbox("Black Friday Impact", True)
            holiday_season = st.checkbox("Holiday Season Boost", True)
            
        with col4:
            new_store_opening = st.checkbox("New Store Openings", False)
            competitor_entry = st.checkbox("Competitor Market Entry", False)
    
    if st.button("🎯 Generate Scenario Analysis", type="primary"):
        with st.spinner("Analyzing scenario..."):
            
            # Simulate scenario analysis (in real implementation, this would call scenario API)
            base_plan = st.session_state.demo_state.seed_plan_result['assortment_plan']
            
            # Create scenario modifications
            scenario_budget = base_plan['budget_allocated'] * (1 + budget_adjustment/100)
            scenario_skus = int(base_plan['total_skus'] * promotion_boost * 0.8)
            scenario_margin = base_plan.get('projected_margin', 0.45) * 0.95  # Slightly reduced due to promotion
            
            scenario_result = {
                'scenario_name': scenario_name,
                'base_vs_scenario': {
                    'base_budget': base_plan['budget_allocated'],
                    'scenario_budget': scenario_budget,
                    'budget_change': budget_adjustment,
                    'base_skus': base_plan['total_skus'],
                    'scenario_skus': scenario_skus,
                    'base_margin': base_plan.get('projected_margin', 0.45),
                    'scenario_margin': scenario_margin
                },
                'scenario_score': 0.87,  # Simulated score
                'recommendations': [
                    f"Scenario shows {budget_adjustment}% budget increase is feasible",
                    f"Promotional lift of {promotion_boost}x appears sustainable",
                    "Consider gradual rollout in Tier 1 markets first"
                ]
            }
            
            st.success(f"✅ Scenario '{scenario_name}' analysis completed!")
            
            # Display scenario comparison
            display_scenario_comparison(scenario_result)
            
            # Mark step completed
            st.session_state.demo_state.completed_steps.append(2)
            st.session_state.demo_state.current_step = 3
            
            if st.button("🛒 Proceed to Buy Planning"):
                st.rerun()

def display_scenario_comparison(scenario_result: Dict[str, Any]):
    """Display scenario vs base plan comparison"""
    
    st.subheader("📊 Scenario Analysis Results")
    
    base_vs_scenario = scenario_result['base_vs_scenario']
    
    # Comparison metrics
    col1, col2, col3 = st.columns(3)
    
    with col1:
        budget_delta = base_vs_scenario['scenario_budget'] - base_vs_scenario['base_budget']
        st.metric(
            "Budget Impact",
            f"${base_vs_scenario['scenario_budget']:,.0f}",
            f"${budget_delta:+,.0f}"
        )
    
    with col2:
        sku_delta = base_vs_scenario['scenario_skus'] - base_vs_scenario['base_skus']
        st.metric(
            "SKU Count",
            f"{base_vs_scenario['scenario_skus']:,}",
            f"{sku_delta:+,d}"
        )
    
    with col3:
        margin_delta = base_vs_scenario['scenario_margin'] - base_vs_scenario['base_margin']
        st.metric(
            "Projected Margin",
            f"{base_vs_scenario['scenario_margin']:.2%}",
            f"{margin_delta:+.1%}"
        )
    
    # Scenario score
    st.subheader("🎯 Scenario Quality Score")
    score = scenario_result['scenario_score']
    st.progress(score)
    st.markdown(f"**Overall Score:** {score:.2%} - {'Excellent' if score > 0.8 else 'Good' if score > 0.6 else 'Needs Improvement'}")
    
    # Recommendations
    st.subheader("💡 Scenario Recommendations")
    for i, rec in enumerate(scenario_result['recommendations'], 1):
        st.markdown(f"{i}. {rec}")

def step_3_buy_planning():
    """Step 3: Buy Plan & Purchase Order Generation"""
    st.header("🛒 Buy Plan & Purchase Orders (Agent 2)")
    
    st.markdown("""
    ### AURA Forge - Shape Purchase Orders
    
    The Buy Plan Agent transforms your assortment into actionable purchase orders:
    - **Vendor allocation optimization** with scoring
    - **MOQ and pack size optimization** 
    - **Delivery scheduling** and logistics
    - **Financial impact analysis**
    """)
    
    if not st.session_state.demo_state.seed_plan_result:
        st.warning("⚠️ Please complete Seed Planning first!")
        return
    
    # Buy planning parameters
    st.subheader("🎯 Purchase Planning Parameters")
    
    col1, col2 = st.columns(2)
    
    with col1:
        delivery_window_weeks = st.number_input("Delivery Window (weeks)", 4, 16, 8)
        preferred_vendors = st.multiselect(
            "Preferred Vendors",
            ["Global Apparel Mfg", "Premium Accessories Co", "Fast Fashion Supplier", "Sustainable Textiles"],
            default=["Global Apparel Mfg", "Premium Accessories Co"]
        )
    
    with col2:
        max_lead_time = st.number_input("Max Lead Time (days)", 30, 120, 60)
        payment_terms = st.selectbox("Preferred Payment Terms", ["NET30", "NET45", "NET60"], index=1)
    
    # Vendor preferences
    with st.expander("Vendor Selection Criteria"):
        col3, col4, col5 = st.columns(3)
        
        with col3:
            cost_weight = st.slider("Cost Weight", 0.0, 1.0, 0.4, 0.1)
        with col4:
            quality_weight = st.slider("Quality Weight", 0.0, 1.0, 0.3, 0.1)  
        with col5:
            delivery_weight = st.slider("Delivery Weight", 0.0, 1.0, 0.3, 0.1)
    
    if st.button("🎯 Generate Buy Plan & POs", type="primary"):
        
        # Prepare buy plan request
        assortment_plan = st.session_state.demo_state.seed_plan_result.get('assortment_plan', {})
        
        request_data = {
            "assortment_plan": {
                "sku_assignments": [
                    {
                        "store_id": "store_001",
                        "allocated_skus": [
                            {"sku_id": "SKU001", "quantity": 50},
                            {"sku_id": "SKU002", "quantity": 30}
                        ]
                    },
                    {
                        "store_id": "store_002", 
                        "allocated_skus": [
                            {"sku_id": "SKU001", "quantity": 25},
                            {"sku_id": "SKU003", "quantity": 40}
                        ]
                    }
                ],
                "season": assortment_plan.get('season', 'spring_2025'),
                "budget": assortment_plan.get('budget_allocated', 750000)
            },
            "constraints": {
                "max_lead_time": max_lead_time,
                "preferred_vendors": preferred_vendors,
                "payment_terms": payment_terms,
                "delivery_window_weeks": delivery_window_weeks
            },
            "vendor_preferences": {
                "cost_weight": cost_weight,
                "quality_weight": quality_weight,
                "delivery_weight": delivery_weight
            }
        }
        
        with st.spinner("Generating purchase orders..."):
            # Call buy plan API
            result = run_async(api_client.post(
                "/planning/buy-plan",
                request_data,
                {"user_id": "demo_user"}
            ))
            
            log_api_response("Buy Planning", result)
            
            if result.get("success"):
                st.success("✅ Buy plan and purchase orders generated!")
                
                # Store result
                st.session_state.demo_state.buy_plan_result = result
                
                # Display results
                display_buy_plan_results(result)
                
                # Mark step completed
                st.session_state.demo_state.completed_steps.append(3)
                st.session_state.demo_state.current_step = 4
                
                if st.button("📦 Proceed to Store Allocation"):
                    st.rerun()
                    
            else:
                st.error("❌ Buy planning failed!")
                st.json(result)

def display_buy_plan_results(result: Dict[str, Any]):
    """Display buy plan and PO results"""
    
    st.subheader("📋 Buy Plan Results")
    
    buy_plan = result.get("buy_plan", {})
    purchase_orders = result.get("purchase_orders", [])
    
    # Key metrics
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        st.metric("Total POs Generated", buy_plan.get("total_pos", len(purchase_orders)))
    
    with col2:
        st.metric("Total Cost", f"${buy_plan.get('total_cost', 0):,.0f}")
    
    with col3:
        vendor_count = len(buy_plan.get("vendor_allocation", []))
        st.metric("Vendors Engaged", vendor_count)
    
    with col4:
        avg_delivery = np.mean([
            30 + i*5 for i in range(len(purchase_orders))  # Simulated delivery days
        ]) if purchase_orders else 0
        st.metric("Avg Delivery (days)", f"{avg_delivery:.0f}")
    
    # Vendor allocation chart
    if buy_plan.get("vendor_allocation"):
        st.subheader("🏭 Vendor Allocation")
        
        vendor_df = pd.DataFrame(buy_plan["vendor_allocation"])
        
        fig_vendor = px.bar(
            vendor_df,
            x='vendor_id',
            y='total_cost', 
            title='Purchase Order Value by Vendor',
            labels={'total_cost': 'PO Value ($)', 'vendor_id': 'Vendor'}
        )
        st.plotly_chart(fig_vendor, use_container_width=True)
    
    # Purchase Orders table
    if purchase_orders:
        st.subheader("📄 Generated Purchase Orders")
        
        po_df = pd.DataFrame(purchase_orders[:5])  # Show first 5 POs
        if not po_df.empty:
            # Format for display
            display_columns = ['po_id', 'vendor_id', 'sku_id', 'quantity', 'unit_cost', 'total_cost']
            available_columns = [col for col in display_columns if col in po_df.columns]
            
            if available_columns:
                st.dataframe(po_df[available_columns], use_container_width=True, hide_index=True)
            else:
                st.dataframe(po_df, use_container_width=True, hide_index=True)

def step_4_store_allocation():
    """Step 4: Pre-Season Store Allocation"""
    st.header("📦 Store Allocation Planning (Agent 3)")
    
    st.markdown("""
    ### AURA Pulse - Balance Stock to Demand
    
    The Pre-Allocation Agent optimizes inventory distribution:
    - **Multi-objective optimization** (sales, stockouts, VM priorities)
    - **Wave-based allocation** scheduling
    - **Transfer recommendations** for rebalancing
    - **Performance metrics** and validation
    """)
    
    if not st.session_state.demo_state.buy_plan_result:
        st.warning("⚠️ Please complete Buy Planning first!")
        return
    
    # Allocation parameters
    st.subheader("⚖️ Allocation Strategy")
    
    col1, col2 = st.columns(2)
    
    with col1:
        allocation_strategy = st.selectbox(
            "Allocation Strategy",
            ["balanced", "aggressive", "conservative"],
            index=0,
            help="Balanced: Equal risk/reward, Aggressive: Max sales, Conservative: Min stockouts"
        )
        
        min_allocation_per_store = st.number_input("Min Units per Store", 1, 50, 5)
        
    with col2:
        max_allocation_per_store = st.number_input("Max Units per Store", 10, 200, 50)
        
        vm_priority_weight = st.slider("VM Priority Weight", 0.0, 1.0, 0.3, 0.1,
                                     help="Weight for visual merchandising priorities")
    
    # Launch planning
    with st.expander("Launch Wave Planning"):
        col3, col4 = st.columns(2)
        
        with col3:
            launch_date = st.date_input("Initial Launch Date", 
                                      date.today() + timedelta(days=30))
            wave_count = st.number_input("Number of Waves", 1, 5, 2)
            
        with col4:
            flagship_priority = st.checkbox("Flagship Store Priority", True)
            safety_stock_pct = st.slider("Safety Stock %", 0, 30, 10)
    
    if st.button("⚖️ Generate Store Allocation", type="primary"):
        
        # Prepare allocation request
        buy_plan_pos = st.session_state.demo_state.buy_plan_result.get("purchase_orders", [])
        
        request_data = {
            "purchase_orders": [
                {
                    "po_id": "PO001",
                    "sku_id": "SKU001", 
                    "quantity": 100,
                    "delivery_date": "2025-10-15",
                    "vendor_id": "VND001"
                },
                {
                    "po_id": "PO002",
                    "sku_id": "SKU002",
                    "quantity": 75,
                    "delivery_date": "2025-10-20", 
                    "vendor_id": "VND002"
                }
            ],
            "store_data": {
                "stores": [
                    {
                        "store_id": "store_001",
                        "capacity": 150,
                        "store_type": "flagship", 
                        "performance_score": 0.85,
                        "location_tier": "tier1"
                    },
                    {
                        "store_id": "store_002",
                        "capacity": 100,
                        "store_type": "standard",
                        "performance_score": 0.72,
                        "location_tier": "tier2"
                    },
                    {
                        "store_id": "store_003",
                        "capacity": 80,
                        "store_type": "outlet",
                        "performance_score": 0.58, 
                        "location_tier": "tier3"
                    }
                ]
            },
            "launch_calendar": {
                "waves": [
                    {
                        "wave_id": "wave_1",
                        "launch_date": launch_date.strftime("%Y-%m-%d"),
                        "priority": "high"
                    }
                ]
            },
            "constraints": {
                "min_allocation_per_store": min_allocation_per_store,
                "max_allocation_per_store": max_allocation_per_store,
                "allocation_strategy": allocation_strategy,
                "vm_priority_weight": vm_priority_weight,
                "flagship_priority": flagship_priority,
                "safety_stock_pct": safety_stock_pct
            }
        }
        
        with st.spinner("Optimizing store allocations..."):
            # Call allocation API
            result = run_async(api_client.post(
                "/planning/allocation", 
                request_data,
                {"user_id": "demo_user"}
            ))
            
            log_api_response("Store Allocation", result)
            
            if result.get("success"):
                st.success("✅ Store allocation plan generated!")
                
                # Store result
                st.session_state.demo_state.allocation_result = result
                
                # Display results  
                display_allocation_results(result)
                
                # Mark step completed
                st.session_state.demo_state.completed_steps.append(4)
                st.session_state.demo_state.current_step = 5
                
                if st.button("✅ Proceed to Workflow Approval"):
                    st.rerun()
                    
            else:
                st.error("❌ Store allocation failed!")
                st.json(result)

def display_allocation_results(result: Dict[str, Any]):
    """Display allocation planning results"""
    
    st.subheader("📊 Allocation Results")
    
    allocation_plan = result.get("allocation_plan", {})
    store_allocations = result.get("store_allocations", [])
    
    # Key metrics
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        st.metric("Total Units Allocated", allocation_plan.get("total_units_allocated", 0))
    
    with col2:
        st.metric("Stores Covered", allocation_plan.get("stores_covered", 0))
    
    with col3:
        performance = result.get("performance_metrics", {})
        fulfillment = performance.get("average_demand_fulfillment", 0)
        st.metric("Avg Fulfillment", f"{fulfillment:.1%}")
    
    with col4:
        efficiency = performance.get("allocation_efficiency", 0)
        st.metric("Efficiency Score", f"{efficiency:.2f}")
    
    # Allocation distribution chart
    if store_allocations:
        st.subheader("🏪 Store Allocation Distribution")
        
        alloc_df = pd.DataFrame(store_allocations)
        
        if 'store_id' in alloc_df.columns and 'allocated_quantity' in alloc_df.columns:
            fig_alloc = px.bar(
                alloc_df,
                x='store_id',
                y='allocated_quantity',
                title='Inventory Allocation by Store',
                labels={'allocated_quantity': 'Units Allocated', 'store_id': 'Store ID'}
            )
            st.plotly_chart(fig_alloc, use_container_width=True)
        
        # Allocation details table
        st.markdown("**Allocation Details:**")
        display_columns = ['store_id', 'sku_id', 'allocated_quantity', 'demand_forecast', 'priority_score']
        available_columns = [col for col in display_columns if col in alloc_df.columns]
        
        if available_columns:
            st.dataframe(alloc_df[available_columns], use_container_width=True, hide_index=True)

def step_5_workflow_approval():
    """Step 5: Workflow Approval Process"""
    st.header("✅ Workflow Approval & Management")
    
    st.markdown("""
    ### Complete Planning Workflow Management
    
    Review and approve the complete planning workflow:
    - **End-to-end plan review** with all components
    - **Approval workflow** with role-based permissions  
    - **Audit trail** and change tracking
    - **Collaborative comments** and feedback
    """)
    
    if not all([
        st.session_state.demo_state.seed_plan_result,
        st.session_state.demo_state.buy_plan_result, 
        st.session_state.demo_state.allocation_result
    ]):
        st.warning("⚠️ Please complete all planning steps first!")
        return
    
    # Workflow summary
    st.subheader("📋 Complete Planning Summary")
    
    workflow_data = {
        "Workflow ID": st.session_state.demo_state.workflow_id or "WF_DEMO_001",
        "Status": "Ready for Approval",
        "Created": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "Total Budget": f"${st.session_state.demo_state.seed_plan_result['assortment_plan']['budget_allocated']:,.0f}",
        "Planning Steps": "✅ Seed Plan → ✅ Buy Plan → ✅ Allocation → ⏳ Approval"
    }
    
    for key, value in workflow_data.items():
        st.markdown(f"**{key}:** {value}")
    
    # Planning components summary
    col1, col2, col3 = st.columns(3)
    
    with col1:
        st.markdown("#### 🌱 Seed Plan")
        seed_plan = st.session_state.demo_state.seed_plan_result['assortment_plan']
        st.markdown(f"- **SKUs:** {seed_plan['total_skus']:,}")
        st.markdown(f"- **Clusters:** {len(seed_plan['store_clusters'])}")
        st.markdown(f"- **Budget:** {seed_plan['budget_utilization']:.1%}")
    
    with col2:
        st.markdown("#### 🛒 Buy Plan")
        buy_plan = st.session_state.demo_state.buy_plan_result.get('buy_plan', {})
        st.markdown(f"- **POs:** {buy_plan.get('total_pos', 'N/A')}")
        st.markdown(f"- **Vendors:** {len(buy_plan.get('vendor_allocation', []))}")
        st.markdown(f"- **Cost:** ${buy_plan.get('total_cost', 0):,.0f}")
    
    with col3:
        st.markdown("#### 📦 Allocation")
        alloc_plan = st.session_state.demo_state.allocation_result.get('allocation_plan', {})
        st.markdown(f"- **Units:** {alloc_plan.get('total_units_allocated', 'N/A')}")
        st.markdown(f"- **Stores:** {alloc_plan.get('stores_covered', 'N/A')}")
        performance = st.session_state.demo_state.allocation_result.get('performance_metrics', {})
        st.markdown(f"- **Efficiency:** {performance.get('allocation_efficiency', 0):.2f}")
    
    # Approval actions
    st.subheader("🎯 Approval Actions")
    
    col1, col2, col3 = st.columns(3)
    
    with col1:
        if st.button("✅ Approve Workflow", type="primary"):
            with st.spinner("Processing approval..."):
                time.sleep(1)  # Simulate processing
                st.success("✅ Workflow approved successfully!")
                
                # Mark step completed
                st.session_state.demo_state.completed_steps.append(5)
                st.session_state.demo_state.current_step = 6
                
                if st.button("📤 Proceed to Export"):
                    st.rerun()
    
    with col2:
        if st.button("📝 Request Changes"):
            st.info("Change request functionality would be implemented here")
    
    with col3:
        if st.button("❌ Reject Workflow"):
            st.error("Workflow rejection functionality would be implemented here")
    
    # Comments section
    st.subheader("💬 Workflow Comments")
    
    comment_text = st.text_area("Add approval comment:")
    if st.button("Add Comment"):
        if comment_text:
            st.success("Comment added to workflow!")
    
    # Sample existing comments
    st.markdown("**Previous Comments:**")
    sample_comments = [
        {"user": "Alice Johnson", "time": "10:15", "text": "Seed plan looks solid, good clustering results"},
        {"user": "Bob Smith", "time": "14:30", "text": "Buy plan vendor allocation is optimal"},
        {"user": "Carol Brown", "time": "16:45", "text": "Allocation strategy aligns with VM priorities"}
    ]
    
    for comment in sample_comments:
        st.markdown(f"**{comment['user']}** *{comment['time']}*: {comment['text']}")

def step_6_export_integration():
    """Step 6: Export & ERP Integration"""
    st.header("📤 Export & ERP Integration")
    
    st.markdown("""
    ### Complete Planning Export & Publishing
    
    Export and integrate your approved plans:
    - **Multi-format export** (Excel, CSV, JSON)
    - **ERP system integration** with data transformation
    - **Automated publishing** to external systems
    - **Export scheduling** and management
    """)
    
    if 5 not in st.session_state.demo_state.completed_steps:
        st.warning("⚠️ Please complete workflow approval first!")
        return
    
    # Export configuration
    st.subheader("📋 Export Configuration")
    
    col1, col2 = st.columns(2)
    
    with col1:
        export_type = st.selectbox(
            "Data to Export",
            ["Complete Planning Package", "Seed Plan Only", "Purchase Orders Only", "Store Allocations Only"]
        )
        
        export_format = st.selectbox(
            "Export Format", 
            ["Excel (Multi-sheet)", "CSV (Multiple files)", "JSON", "PDF Report"]
        )
        
        include_metadata = st.checkbox("Include ML Insights & Metadata", True)
    
    with col2:
        publish_erp = st.checkbox("Publish to ERP System", True)
        
        if publish_erp:
            erp_system = st.selectbox(
                "Target ERP System",
                ["SAP Retail", "Oracle Merchandising", "Generic ERP"]
            )
            
            transformation_profile = st.selectbox(
                "Data Transformation Profile",
                ["Standard Retail", "Fashion Specific", "Custom Mapping"]
            )
    
    # Export execution
    if st.button("🚀 Generate Complete Export", type="primary"):
        
        # Simulate export process
        with st.spinner("Generating comprehensive export..."):
            progress = st.progress(0)
            status = st.empty()
            
            # Step 1: Data preparation
            status.text("📊 Preparing planning data...")
            progress.progress(20)
            time.sleep(1)
            
            # Step 2: Format conversion
            status.text("📝 Converting to export format...")
            progress.progress(40)
            time.sleep(1)
            
            # Step 3: ERP transformation
            if publish_erp:
                status.text("🔄 Transforming for ERP system...")
                progress.progress(60)
                time.sleep(1)
                
                status.text("📤 Publishing to ERP...")
                progress.progress(80)
                time.sleep(1)
            
            # Step 4: Finalization
            status.text("✅ Finalizing export...")
            progress.progress(100)
            time.sleep(1)
        
        # Clear progress indicators
        progress.empty()
        status.empty()
        
        # Success message
        st.success("🎉 Export completed successfully!")
        
        # Export results
        display_export_results(export_type, export_format, publish_erp, erp_system if publish_erp else None)
        
        # Mark demo completed
        st.session_state.demo_state.completed_steps.append(6)
        
        # Demo completion
        st.balloons()
        st.markdown("---")
        st.markdown("### 🎊 Demo Completed Successfully!")
        st.markdown("""
        **Congratulations!** You've successfully demonstrated the complete AURA PRD workflow:
        
        ✅ **System Health Check** - Verified all agents are operational  
        ✅ **Seed Planning** - ML-driven assortment planning with clustering  
        ✅ **Scenario Optimization** - What-if analysis and optimization  
        ✅ **Buy Planning** - Vendor management and PO generation  
        ✅ **Store Allocation** - Multi-objective inventory optimization  
        ✅ **Workflow Approval** - Complete approval process  
        ✅ **Export & Integration** - ERP publishing and data export  
        
        The AURA system has successfully demonstrated all capabilities specified in the PRD document!
        """)

def display_export_results(export_type: str, export_format: str, publish_erp: bool, erp_system: str = None):
    """Display export results and download links"""
    
    st.subheader("📁 Export Results")
    
    # Export summary
    export_summary = {
        "Export ID": f"EXP_{datetime.now().strftime('%Y%m%d_%H%M%S')}",
        "Export Type": export_type,
        "Format": export_format,
        "Generated": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "File Size": "2.4 MB",
        "Records": "1,247 items"
    }
    
    for key, value in export_summary.items():
        st.markdown(f"**{key}:** {value}")
    
    # Download buttons
    col1, col2, col3 = st.columns(3)
    
    with col1:
        # Simulate file content
        export_content = json.dumps({
            "export_metadata": export_summary,
            "seed_plan": "Complete seed planning data...",
            "buy_plan": "Purchase orders and vendor data...", 
            "allocation": "Store allocation assignments...",
            "ml_insights": "Machine learning analysis results..."
        }, indent=2)
        
        st.download_button(
            label="📥 Download Export File",
            data=export_content,
            file_name=f"aura_complete_export_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json",
            mime="application/json"
        )
    
    with col2:
        if st.button("📊 View Export Summary"):
            st.json(export_summary)
    
    with col3:
        if st.button("🔄 Generate New Export"):
            st.info("New export generation would start here")
    
    # ERP publishing results
    if publish_erp and erp_system:
        st.subheader("🏢 ERP Publishing Results")
        
        erp_results = {
            "Target System": erp_system,
            "Transaction ID": f"TXN_{datetime.now().strftime('%Y%m%d_%H%M%S')}",
            "Status": "Successfully Published",
            "Records Transferred": "1,247",
            "Validation Status": "Passed",
            "Published At": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        }
        
        for key, value in erp_results.items():
            st.markdown(f"**{key}:** {value}")
        
        st.success("✅ Data successfully published to ERP system!")

def main():
    """Main demo application"""
    
    # Display demo header
    display_demo_header()
    
    # Display demo sidebar
    display_demo_sidebar()
    
    # Route to appropriate demo step
    current_step = st.session_state.demo_state.current_step
    
    if current_step == 0:
        step_0_system_health()
    elif current_step == 1:
        step_1_seed_planning() 
    elif current_step == 2:
        step_2_scenario_optimization()
    elif current_step == 3:
        step_3_buy_planning()
    elif current_step == 4:
        step_4_store_allocation()
    elif current_step == 5:
        step_5_workflow_approval()
    elif current_step == 6:
        step_6_export_integration()
    
    # Footer with demo info
    st.markdown("---")
    st.markdown("**AURA Retail Planning System - PRD Complete Demo** | Built with Streamlit & FastAPI")

if __name__ == "__main__":
    main()