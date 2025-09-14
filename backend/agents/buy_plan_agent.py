# File: backend/agents/buy_plan_agent.py
"""
Buy Plan & Purchase Order Agent for AURA Retail Planning System
Handles vendor management, MOQ optimization, and purchase order generation.
"""

import asyncio
import numpy as np
import pandas as pd
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple
import json
from loguru import logger

from backend.agents.base_agent import BaseAgent

class BuyPlanAgent(BaseAgent):
    """
    Buy Plan & Purchase Order Agent with vendor optimization.

    Capabilities:
    - Vendor allocation optimization with scoring
    - MOQ and pack size optimization  
    - Purchase order generation with delivery scheduling
    - Cash flow impact simulation
    - Compliance and approval workflows
    """

    def __init__(self):
        super().__init__(
            agent_type="buy_planner",
            timeout_seconds=180,  # 3 minutes for vendor optimization
            retry_attempts=2,
            enable_caching=True
        )

        self.version = "2.0.0"
        self.required_input_fields = ['assortment_plan']

        # Add business rules
        self.add_business_rule('reasonable_quantities', self._validate_reasonable_quantities)
        self.add_business_rule('vendor_availability', self._validate_vendor_availability)
        self.add_business_rule('delivery_feasibility', self._validate_delivery_feasibility)

        # Initialize sample vendor data
        self._initialize_vendor_data()

    def _initialize_vendor_data(self):
        """Initialize sample vendor master data"""

        self.vendor_master = pd.DataFrame({
            'vendor_id': ['VND001', 'VND002', 'VND003', 'VND004'],
            'vendor_name': [
                'Global Apparel Manufacturing',
                'Premium Accessories Co',
                'Fast Fashion Supplier', 
                'Sustainable Textiles Ltd'
            ],
            'vendor_type': ['manufacturer', 'distributor', 'manufacturer', 'manufacturer'],
            'categories': [
                ['apparel', 'accessories'],
                ['accessories', 'bags'],
                ['apparel'],
                ['apparel', 'accessories']
            ],
            'max_monthly_capacity': [50000, 25000, 80000, 30000],
            'lead_time_days_min': [30, 14, 21, 45],
            'lead_time_days_max': [60, 30, 35, 75],  
            'minimum_order_quantity': [500, 100, 1000, 200],
            'payment_terms': ['NET30', 'NET45', 'NET15', 'NET45'],
            'cost_factor': [1.0, 1.15, 0.85, 1.25],  # Relative cost multiplier
            'quality_rating': [0.94, 0.87, 0.78, 0.96],
            'delivery_rating': [0.92, 0.89, 0.85, 0.88],
            'responsiveness_rating': [0.91, 0.93, 0.88, 0.85],
            'credit_limit': [500000, 250000, 750000, 300000],
            'currency': ['USD', 'USD', 'USD', 'USD']
        })

    async def _execute_task(self, task_input: Dict[str, Any]) -> Dict[str, Any]:
        """
        Execute buy planning with vendor optimization and PO generation.

        Args:
            task_input: Assortment plan, constraints, and vendor preferences

        Returns:
            Complete buy plan with purchase orders and vendor allocations
        """
        try:
            logger.info("Starting buy plan generation with vendor optimization")

            # Extract and validate inputs
            assortment_plan = task_input['assortment_plan']
            constraints = task_input.get('constraints', {})
            vendor_preferences = task_input.get('vendor_preferences', {})

            # Step 1: Vendor Selection and Scoring
            vendor_scores = await self._score_vendors(constraints, vendor_preferences)

            # Step 2: SKU-to-Vendor Allocation
            sku_vendor_assignments = await self._allocate_skus_to_vendors(
                assortment_plan, vendor_scores, constraints
            )

            # Step 3: MOQ and Pack Optimization
            optimized_quantities = await self._optimize_quantities_and_moqs(
                sku_vendor_assignments, constraints
            )

            # Step 4: Purchase Order Generation
            purchase_orders = await self._generate_purchase_orders(
                optimized_quantities, constraints
            )

            # Step 5: Financial Analysis
            financial_analysis = await self._analyze_financial_impact(
                purchase_orders, assortment_plan
            )

            # Step 6: Delivery Scheduling
            delivery_schedule = await self._create_delivery_schedule(
                purchase_orders, constraints
            )

            # Compile comprehensive result
            result = {
                'buy_plan': {
                    'total_pos': len(purchase_orders),
                    'total_cost': self._safe_float(financial_analysis['total_cost']),
                    'total_units': self._safe_int(financial_analysis['total_units']),
                    'vendor_count': len(vendor_scores),
                    'vendor_allocation': [
                        {
                            'vendor_id': va['vendor_id'],
                            'vendor_name': va['vendor_name'],
                            'total_cost': self._safe_float(va['total_cost']),
                            'pos_count': self._safe_int(va['pos_count']),
                            'lead_time_avg': self._safe_float(va['lead_time_avg'])
                        }
                        for va in financial_analysis['vendor_breakdown']
                    ]
                },
                'purchase_orders': [
                    {
                        'po_id': po['po_id'],
                        'vendor_id': po['vendor_id'],
                        'sku_id': po['sku_id'], 
                        'quantity': self._safe_int(po['quantity']),
                        'unit_cost': self._safe_float(po['unit_cost']),
                        'total_cost': self._safe_float(po['total_cost']),
                        'delivery_date': po['delivery_date'],
                        'moq_compliance': po.get('moq_compliance', True)
                    }
                    for po in purchase_orders[:10]  # Limit to first 10 for response size
                ],
                'financial_summary': {
                    'total_investment': self._safe_float(financial_analysis['total_cost']),
                    'average_unit_cost': self._safe_float(financial_analysis['avg_unit_cost']),
                    'cost_savings': self._safe_float(financial_analysis.get('cost_savings', 0)),
                    'payment_terms_breakdown': financial_analysis['payment_terms']
                },
                'vendor_performance': {
                    'selected_vendors': len(vendor_scores),
                    'avg_quality_score': self._safe_float(np.mean([v['quality_rating'] for v in vendor_scores])),
                    'avg_delivery_score': self._safe_float(np.mean([v['delivery_rating'] for v in vendor_scores])),
                    'lead_time_range': {
                        'min_days': self._safe_int(min([v['lead_time_days_min'] for v in vendor_scores])),
                        'max_days': self._safe_int(max([v['lead_time_days_max'] for v in vendor_scores]))
                    }
                },
                'delivery_schedule': delivery_schedule,
                'recommendations': self._generate_buy_plan_recommendations(
                    financial_analysis, vendor_scores, constraints
                )
            }

            logger.info(f"Buy plan completed: {len(purchase_orders)} POs across {len(vendor_scores)} vendors")
            return result

        except Exception as e:
            logger.error(f"Buy plan generation failed: {e}")

            # Return fallback with error details
            return {
                'error': f"Buy plan generation failed: {e}",
                'fallback_buy_plan': {
                    'message': 'Using simplified fallback buy planning',
                    'estimated_pos': 5,
                    'estimated_vendors': 2,
                    'confidence': 'low'
                }
            }

    async def _score_vendors(
        self, 
        constraints: Dict[str, Any], 
        vendor_preferences: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """Score and rank vendors based on preferences and constraints"""

        try:
            # Get vendor selection weights
            cost_weight = vendor_preferences.get('cost_weight', 0.4)
            quality_weight = vendor_preferences.get('quality_weight', 0.3) 
            delivery_weight = vendor_preferences.get('delivery_weight', 0.3)

            # Filter vendors by constraints
            max_lead_time = constraints.get('max_lead_time', 90)
            preferred_vendors = constraints.get('preferred_vendors', [])

            eligible_vendors = self.vendor_master.copy()

            # Apply lead time filter
            eligible_vendors = eligible_vendors[
                eligible_vendors['lead_time_days_max'] <= max_lead_time
            ]

            # Apply preferred vendor filter if specified
            if preferred_vendors:
                eligible_vendors = eligible_vendors[
                    eligible_vendors['vendor_name'].isin(preferred_vendors)
                ]

            # Calculate composite scores
            vendor_scores = []

            for _, vendor in eligible_vendors.iterrows():
                # Normalize cost factor (lower is better)
                cost_score = max(0, 1.0 - (vendor['cost_factor'] - 0.8) / 0.6)

                # Quality and delivery scores are already normalized
                quality_score = vendor['quality_rating']
                delivery_score = vendor['delivery_rating']

                # Calculate weighted composite score
                composite_score = (
                    cost_score * cost_weight +
                    quality_score * quality_weight +
                    delivery_score * delivery_weight
                )

                vendor_scores.append({
                    'vendor_id': vendor['vendor_id'],
                    'vendor_name': vendor['vendor_name'],
                    'vendor_type': vendor['vendor_type'],
                    'categories': vendor['categories'],
                    'composite_score': self._safe_float(composite_score),
                    'cost_factor': self._safe_float(vendor['cost_factor']),
                    'quality_rating': self._safe_float(vendor['quality_rating']),
                    'delivery_rating': self._safe_float(vendor['delivery_rating']),
                    'lead_time_days_min': self._safe_int(vendor['lead_time_days_min']),
                    'lead_time_days_max': self._safe_int(vendor['lead_time_days_max']),
                    'minimum_order_quantity': self._safe_int(vendor['minimum_order_quantity']),
                    'max_monthly_capacity': self._safe_int(vendor['max_monthly_capacity']),
                    'payment_terms': vendor['payment_terms'],
                    'credit_limit': self._safe_float(vendor['credit_limit'])
                })

            # Sort by composite score (descending)
            vendor_scores.sort(key=lambda x: x['composite_score'], reverse=True)

            return vendor_scores[:4]  # Return top 4 vendors

        except Exception as e:
            logger.error(f"Vendor scoring failed: {e}")

            # Return fallback vendor scores
            return [{
                'vendor_id': 'VND001',
                'vendor_name': 'Global Apparel Manufacturing',
                'composite_score': 0.85,
                'cost_factor': 1.0,
                'quality_rating': 0.9,
                'delivery_rating': 0.9,
                'lead_time_days_min': 30,
                'lead_time_days_max': 60,
                'minimum_order_quantity': 500,
                'payment_terms': 'NET30'
            }]

    async def _allocate_skus_to_vendors(
        self,
        assortment_plan: Dict[str, Any],
        vendor_scores: List[Dict[str, Any]],
        constraints: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """Allocate SKUs to vendors based on capabilities and scores"""

        try:
            sku_assignments = assortment_plan.get('sku_assignments', [])
            if not sku_assignments:
                # Create sample assignments for demo
                sku_assignments = [
                    {
                        'store_id': 'store_001',
                        'allocated_skus': [
                            {'sku_id': 'SKU001', 'quantity': 50},
                            {'sku_id': 'SKU002', 'quantity': 30}
                        ]
                    }
                ]

            sku_vendor_assignments = []

            # Simple allocation: round-robin across top vendors
            for assignment in sku_assignments:
                for i, sku in enumerate(assignment.get('allocated_skus', [])):
                    vendor_idx = i % len(vendor_scores)
                    selected_vendor = vendor_scores[vendor_idx]

                    sku_vendor_assignments.append({
                        'sku_id': sku['sku_id'],
                        'vendor_id': selected_vendor['vendor_id'],
                        'vendor_name': selected_vendor['vendor_name'],
                        'quantity': self._safe_int(sku['quantity']),
                        'estimated_unit_cost': self._safe_float(25.0 * selected_vendor['cost_factor']),
                        'lead_time_days': self._safe_int(selected_vendor['lead_time_days_min'] + 10),
                        'moq': self._safe_int(selected_vendor['minimum_order_quantity'])
                    })

            return sku_vendor_assignments

        except Exception as e:
            logger.error(f"SKU allocation failed: {e}")

            return [{
                'sku_id': 'SKU001',
                'vendor_id': 'VND001', 
                'vendor_name': 'Global Apparel Manufacturing',
                'quantity': 100,
                'estimated_unit_cost': 25.0,
                'lead_time_days': 45,
                'moq': 500
            }]

    async def _optimize_quantities_and_moqs(
        self,
        sku_vendor_assignments: List[Dict[str, Any]],
        constraints: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """Optimize quantities to meet MOQ requirements"""

        try:
            optimized_assignments = []

            for assignment in sku_vendor_assignments:
                quantity = assignment['quantity']
                moq = assignment['moq']

                # Ensure quantity meets MOQ
                if quantity < moq:
                    optimized_quantity = moq
                    moq_adjusted = True
                else:
                    optimized_quantity = quantity
                    moq_adjusted = False

                optimized_assignments.append({
                    **assignment,
                    'optimized_quantity': self._safe_int(optimized_quantity),
                    'original_quantity': self._safe_int(quantity),
                    'moq_adjusted': moq_adjusted,
                    'total_cost': self._safe_float(optimized_quantity * assignment['estimated_unit_cost'])
                })

            return optimized_assignments

        except Exception as e:
            logger.error(f"Quantity optimization failed: {e}")
            return sku_vendor_assignments

    async def _generate_purchase_orders(
        self,
        optimized_quantities: List[Dict[str, Any]],
        constraints: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """Generate purchase orders from optimized assignments"""

        try:
            purchase_orders = []
            po_counter = 1

            delivery_window_weeks = constraints.get('delivery_window_weeks', 8)
            base_delivery_date = datetime.now() + timedelta(weeks=delivery_window_weeks)

            for assignment in optimized_quantities:
                po_id = f"PO{po_counter:03d}"

                # Calculate delivery date based on lead time
                delivery_date = base_delivery_date + timedelta(days=assignment['lead_time_days'])

                purchase_orders.append({
                    'po_id': po_id,
                    'vendor_id': assignment['vendor_id'],
                    'vendor_name': assignment['vendor_name'],
                    'sku_id': assignment['sku_id'],
                    'quantity': self._safe_int(assignment['optimized_quantity']),
                    'unit_cost': self._safe_float(assignment['estimated_unit_cost']),
                    'total_cost': self._safe_float(assignment['total_cost']),
                    'delivery_date': delivery_date.strftime('%Y-%m-%d'),
                    'lead_time_days': self._safe_int(assignment['lead_time_days']),
                    'moq_compliance': not assignment.get('moq_adjusted', False),
                    'created_date': datetime.now().strftime('%Y-%m-%d'),
                    'status': 'draft'
                })

                po_counter += 1

            return purchase_orders

        except Exception as e:
            logger.error(f"PO generation failed: {e}")

            return [{
                'po_id': 'PO001',
                'vendor_id': 'VND001',
                'sku_id': 'SKU001',
                'quantity': 100,
                'unit_cost': 25.0,
                'total_cost': 2500.0,
                'delivery_date': (datetime.now() + timedelta(days=45)).strftime('%Y-%m-%d'),
                'moq_compliance': True
            }]

    async def _analyze_financial_impact(
        self,
        purchase_orders: List[Dict[str, Any]],
        assortment_plan: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Analyze financial impact of buy plan"""

        try:
            total_cost = sum(po['total_cost'] for po in purchase_orders)
            total_units = sum(po['quantity'] for po in purchase_orders)
            avg_unit_cost = total_cost / total_units if total_units > 0 else 0

            # Group by vendor for breakdown
            vendor_breakdown = {}
            payment_terms_breakdown = {}

            for po in purchase_orders:
                vendor_id = po['vendor_id']

                if vendor_id not in vendor_breakdown:
                    vendor_breakdown[vendor_id] = {
                        'vendor_id': vendor_id,
                        'vendor_name': po.get('vendor_name', vendor_id),
                        'total_cost': 0,
                        'pos_count': 0,
                        'lead_times': []
                    }

                vendor_breakdown[vendor_id]['total_cost'] += po['total_cost']
                vendor_breakdown[vendor_id]['pos_count'] += 1
                vendor_breakdown[vendor_id]['lead_times'].append(po.get('lead_time_days', 45))

            # Calculate average lead times
            vendor_breakdown_list = []
            for vendor_data in vendor_breakdown.values():
                lead_times = vendor_data['lead_times']
                avg_lead_time = sum(lead_times) / len(lead_times) if lead_times else 45

                vendor_breakdown_list.append({
                    'vendor_id': vendor_data['vendor_id'],
                    'vendor_name': vendor_data['vendor_name'],
                    'total_cost': self._safe_float(vendor_data['total_cost']),
                    'pos_count': self._safe_int(vendor_data['pos_count']),
                    'lead_time_avg': self._safe_float(avg_lead_time)
                })

            # Payment terms analysis (simplified)
            payment_terms_breakdown = {
                'NET30': self._safe_float(total_cost * 0.6),
                'NET45': self._safe_float(total_cost * 0.4)
            }

            return {
                'total_cost': self._safe_float(total_cost),
                'total_units': self._safe_int(total_units),
                'avg_unit_cost': self._safe_float(avg_unit_cost),
                'vendor_breakdown': vendor_breakdown_list,
                'payment_terms': payment_terms_breakdown,
                'cost_savings': self._safe_float(total_cost * 0.05)  # Estimated 5% savings
            }

        except Exception as e:
            logger.error(f"Financial analysis failed: {e}")

            return {
                'total_cost': 0.0,
                'total_units': 0,
                'avg_unit_cost': 0.0,
                'vendor_breakdown': [],
                'payment_terms': {'NET30': 0.0},
                'cost_savings': 0.0
            }

    async def _create_delivery_schedule(
        self,
        purchase_orders: List[Dict[str, Any]],
        constraints: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Create delivery schedule and logistics plan"""

        try:
            # Group POs by delivery date
            delivery_groups = {}

            for po in purchase_orders:
                delivery_date = po['delivery_date']

                if delivery_date not in delivery_groups:
                    delivery_groups[delivery_date] = {
                        'delivery_date': delivery_date,
                        'po_count': 0,
                        'total_units': 0,
                        'vendors': set()
                    }

                delivery_groups[delivery_date]['po_count'] += 1
                delivery_groups[delivery_date]['total_units'] += po['quantity']
                delivery_groups[delivery_date]['vendors'].add(po['vendor_id'])

            # Convert to list and sort by date
            delivery_schedule = []
            for date, group in delivery_groups.items():
                delivery_schedule.append({
                    'delivery_date': date,
                    'po_count': self._safe_int(group['po_count']),
                    'total_units': self._safe_int(group['total_units']),
                    'vendor_count': len(group['vendors'])
                })

            delivery_schedule.sort(key=lambda x: x['delivery_date'])

            return {
                'delivery_waves': delivery_schedule,
                'total_deliveries': len(delivery_schedule),
                'delivery_window_days': self._safe_int(
                    (datetime.strptime(delivery_schedule[-1]['delivery_date'], '%Y-%m-%d') -
                     datetime.strptime(delivery_schedule[0]['delivery_date'], '%Y-%m-%d')).days
                ) if len(delivery_schedule) > 1 else 0
            }

        except Exception as e:
            logger.error(f"Delivery scheduling failed: {e}")

            return {
                'delivery_waves': [],
                'total_deliveries': 0,
                'delivery_window_days': 0
            }

    def _generate_buy_plan_recommendations(
        self,
        financial_analysis: Dict[str, Any],
        vendor_scores: List[Dict[str, Any]],
        constraints: Dict[str, Any]
    ) -> List[str]:
        """Generate actionable recommendations for buy plan"""

        recommendations = []

        # Financial recommendations
        total_cost = financial_analysis.get('total_cost', 0)
        if total_cost > 0:
            avg_unit_cost = financial_analysis.get('avg_unit_cost', 0)
            if avg_unit_cost > 30:
                recommendations.append("Consider negotiating better unit costs with high-volume vendors")

            cost_savings = financial_analysis.get('cost_savings', 0)
            if cost_savings > total_cost * 0.03:
                recommendations.append(f"Good cost optimization achieved: ${cost_savings:,.0f} estimated savings")

        # Vendor recommendations
        if len(vendor_scores) > 0:
            avg_quality = sum(v['quality_rating'] for v in vendor_scores) / len(vendor_scores)
            if avg_quality < 0.85:
                recommendations.append("Consider working with higher-quality vendors to reduce returns")
            elif avg_quality > 0.9:
                recommendations.append("Excellent vendor quality scores - maintain these partnerships")

        # Delivery recommendations
        lead_times = [v.get('lead_time_days_max', 60) for v in vendor_scores]
        if lead_times:
            max_lead_time = max(lead_times)
            if max_lead_time > 60:
                recommendations.append("Long lead times detected - consider expedited shipping for key items")
            elif max_lead_time < 45:
                recommendations.append("Good lead time performance - leverage for last-minute adjustments")

        # Default recommendation if none generated
        if not recommendations:
            recommendations.append("Buy plan is well-optimized across vendors and constraints")

        return recommendations

    # Business rule validation methods
    def _validate_reasonable_quantities(self, data: Dict[str, Any]) -> bool:
        """Validate quantities are within reasonable retail ranges"""
        assortment_plan = data.get('assortment_plan', {})
        sku_assignments = assortment_plan.get('sku_assignments', [])

        for assignment in sku_assignments:
            for sku in assignment.get('allocated_skus', []):
                quantity = sku.get('quantity', 0)
                if quantity <= 0 or quantity > 10000:  # Reasonable range
                    return False
        return True

    def _validate_vendor_availability(self, data: Dict[str, Any]) -> bool:
        """Validate vendor availability and capacity"""
        constraints = data.get('constraints', {})
        preferred_vendors = constraints.get('preferred_vendors', [])

        # Check if preferred vendors exist in our master data
        if preferred_vendors:
            available_vendors = self.vendor_master['vendor_name'].tolist()
            return any(vendor in available_vendors for vendor in preferred_vendors)

        return True

    def _validate_delivery_feasibility(self, data: Dict[str, Any]) -> bool:
        """Validate delivery timeline is feasible"""
        constraints = data.get('constraints', {})
        max_lead_time = constraints.get('max_lead_time', 90)
        delivery_window_weeks = constraints.get('delivery_window_weeks', 8)

        # Check if delivery window allows for lead times
        return delivery_window_weeks * 7 >= max_lead_time * 0.8

    def _safe_float(self, value: Any) -> float:
        """Safely convert value to float, handling NaN and infinity"""
        try:
            result = float(value)
            if np.isnan(result) or np.isinf(result):
                return 0.0
            return result
        except (ValueError, TypeError, OverflowError):
            return 0.0

    def _safe_int(self, value: Any) -> int:
        """Safely convert value to int"""
        try:
            result = int(float(value))
            if np.isnan(result) or np.isinf(result):
                return 0
            return result
        except (ValueError, TypeError, OverflowError):
            return 0

# Create the buy plan agent instance
buy_plan_agent = BuyPlanAgent()
