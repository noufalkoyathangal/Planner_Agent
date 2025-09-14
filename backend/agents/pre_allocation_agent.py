# File: backend/agents/pre_allocation_agent.py
"""
Pre-Allocation Agent for AURA Retail Planning System
Handles multi-objective store allocation optimization with wave scheduling.
"""

import asyncio
import numpy as np
import pandas as pd
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple
import json
from loguru import logger

from backend.agents.base_agent import BaseAgent

class PreAllocationAgent(BaseAgent):
    """
    Pre-Season Store Allocation Agent with multi-objective optimization.

    Capabilities:
    - Multi-objective optimization (maximize sales, minimize stockouts, VM priorities)
    - Wave-based allocation scheduling
    - Transfer recommendations for rebalancing
    - Performance metrics and validation
    - Alternative allocation strategies
    """

    def __init__(self):
        super().__init__(
            agent_type="pre_allocator",
            timeout_seconds=200,  # Longer timeout for optimization
            retry_attempts=2,
            enable_caching=True
        )

        self.version = "2.0.0"
        self.required_input_fields = ['purchase_orders', 'store_data']

        # Add business rules
        self.add_business_rule('allocation_balance', self._validate_allocation_balance)
        self.add_business_rule('capacity_constraints', self._validate_capacity_constraints)
        self.add_business_rule('minimum_allocations', self._validate_minimum_allocations)

        # Allocation strategies
        self.allocation_strategies = {
            'balanced': self._balanced_allocation_strategy,
            'aggressive': self._aggressive_allocation_strategy,
            'conservative': self._conservative_allocation_strategy
        }

    async def _execute_task(self, task_input: Dict[str, Any]) -> Dict[str, Any]:
        """
        Execute pre-season store allocation optimization.

        Args:
            task_input: Purchase orders, store data, launch calendar, and constraints

        Returns:
            Complete allocation plan with store assignments and performance metrics
        """
        try:
            logger.info("Starting pre-season store allocation optimization")

            # Extract and validate inputs
            purchase_orders = task_input['purchase_orders']
            store_data = task_input['store_data']
            launch_calendar = task_input.get('launch_calendar', {})
            constraints = task_input.get('constraints', {})

            # Step 1: Demand Forecasting by Store
            demand_forecasts = await self._forecast_store_demand(
                purchase_orders, store_data, constraints
            )

            # Step 2: Multi-Objective Allocation Optimization
            allocation_strategy = constraints.get('allocation_strategy', 'balanced')
            store_allocations = await self._optimize_allocations(
                purchase_orders, store_data, demand_forecasts, allocation_strategy, constraints
            )

            # Step 3: Wave Planning and Scheduling
            wave_schedule = await self._plan_allocation_waves(
                store_allocations, launch_calendar, constraints
            )

            # Step 4: Performance Validation
            performance_metrics = await self._calculate_performance_metrics(
                store_allocations, demand_forecasts, constraints
            )

            # Step 5: Transfer Recommendations
            transfer_recommendations = await self._generate_transfer_recommendations(
                store_allocations, demand_forecasts, constraints
            )

            # Step 6: Alternative Strategy Analysis
            alternative_strategies = await self._analyze_alternative_strategies(
                purchase_orders, store_data, demand_forecasts, constraints
            )

            # Compile comprehensive result
            result = {
                'allocation_plan': {
                    'strategy_selected': allocation_strategy,
                    'total_units_allocated': self._safe_int(
                        sum(alloc['allocated_quantity'] for alloc in store_allocations)
                    ),
                    'stores_covered': len(set(alloc['store_id'] for alloc in store_allocations)),
                    'skus_allocated': len(set(alloc['sku_id'] for alloc in store_allocations)),
                    'allocation_efficiency': self._safe_float(performance_metrics['allocation_efficiency'])
                },
                'store_allocations': [
                    {
                        'store_id': alloc['store_id'],
                        'sku_id': alloc['sku_id'],
                        'allocated_quantity': self._safe_int(alloc['allocated_quantity']),
                        'demand_forecast': self._safe_float(alloc['demand_forecast']),
                        'priority_score': self._safe_float(alloc['priority_score']),
                        'wave_assignment': alloc.get('wave_assignment', 'wave_1'),
                        'fulfillment_rate': self._safe_float(alloc.get('fulfillment_rate', 0.8))
                    }
                    for alloc in store_allocations[:20]  # Limit for response size
                ],
                'performance_metrics': {
                    'average_demand_fulfillment': self._safe_float(performance_metrics['avg_fulfillment']),
                    'allocation_efficiency': self._safe_float(performance_metrics['allocation_efficiency']),
                    'stockout_risk_score': self._safe_float(performance_metrics['stockout_risk']),
                    'inventory_balance_score': self._safe_float(performance_metrics['inventory_balance']),
                    'vm_priority_compliance': self._safe_float(performance_metrics['vm_compliance'])
                },
                'wave_schedule': wave_schedule,
                'transfer_recommendations': transfer_recommendations,
                'alternative_strategies': alternative_strategies,
                'validation_results': {
                    'constraints_satisfied': performance_metrics['constraints_satisfied'],
                    'warnings': performance_metrics.get('warnings', []),
                    'optimization_suggestions': performance_metrics.get('suggestions', [])
                }
            }

            logger.info(f"Allocation completed: {len(store_allocations)} assignments across {len(set(alloc['store_id'] for alloc in store_allocations))} stores")
            return result

        except Exception as e:
            logger.error(f"Store allocation failed: {e}")

            # Return fallback with error details
            return {
                'error': f"Store allocation failed: {e}",
                'fallback_allocation': {
                    'message': 'Using simplified fallback allocation',
                    'estimated_stores': 10,
                    'estimated_units': 500,
                    'confidence': 'low'
                }
            }

    async def _forecast_store_demand(
        self,
        purchase_orders: List[Dict[str, Any]],
        store_data: Dict[str, Any],
        constraints: Dict[str, Any]
    ) -> Dict[str, Dict[str, float]]:
        """Generate demand forecasts for each store-SKU combination"""

        try:
            stores = store_data.get('stores', [])
            demand_forecasts = {}

            # Create store performance mapping
            store_performance = {}
            for store in stores:
                store_id = store['store_id']
                performance_score = store.get('performance_score', 0.7)
                capacity = store.get('capacity', 100)
                store_type = store.get('store_type', 'standard')

                # Adjust demand based on store characteristics
                demand_multiplier = performance_score

                if store_type == 'flagship':
                    demand_multiplier *= 1.3
                elif store_type == 'outlet':
                    demand_multiplier *= 0.7

                store_performance[store_id] = {
                    'demand_multiplier': self._safe_float(demand_multiplier),
                    'capacity': self._safe_int(capacity),
                    'performance_score': self._safe_float(performance_score)
                }

            # Generate forecasts for each PO-store combination
            for po in purchase_orders:
                sku_id = po['sku_id']
                base_demand_per_store = self._safe_float(po['quantity'] / len(stores)) if stores else 0

                for store_id, perf_data in store_performance.items():
                    forecasted_demand = base_demand_per_store * perf_data['demand_multiplier']

                    # Add some randomness for realism
                    variance = forecasted_demand * 0.2  # 20% variance
                    forecasted_demand += np.random.uniform(-variance, variance)
                    forecasted_demand = max(1, forecasted_demand)  # Minimum of 1 unit

                    key = f"{store_id}_{sku_id}"
                    demand_forecasts[key] = {
                        'store_id': store_id,
                        'sku_id': sku_id,
                        'forecasted_demand': self._safe_float(forecasted_demand),
                        'confidence_level': self._safe_float(0.75 + performance_score * 0.2)
                    }

            return demand_forecasts

        except Exception as e:
            logger.error(f"Demand forecasting failed: {e}")

            # Return fallback forecasts
            return {
                'store_001_SKU001': {
                    'store_id': 'store_001',
                    'sku_id': 'SKU001',
                    'forecasted_demand': 25.0,
                    'confidence_level': 0.8
                }
            }

    async def _optimize_allocations(
        self,
        purchase_orders: List[Dict[str, Any]],
        store_data: Dict[str, Any],
        demand_forecasts: Dict[str, Dict[str, float]],
        strategy: str,
        constraints: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """Perform multi-objective allocation optimization"""

        try:
            strategy_func = self.allocation_strategies.get(strategy, self._balanced_allocation_strategy)
            allocations = await strategy_func(
                purchase_orders, store_data, demand_forecasts, constraints
            )

            # Apply constraints and adjustments
            final_allocations = await self._apply_allocation_constraints(
                allocations, constraints
            )

            return final_allocations

        except Exception as e:
            logger.error(f"Allocation optimization failed: {e}")

            # Return simple fallback allocation
            return [{
                'store_id': 'store_001',
                'sku_id': 'SKU001',
                'allocated_quantity': 50,
                'demand_forecast': 45.0,
                'priority_score': 0.8,
                'allocation_reason': 'fallback'
            }]

    async def _balanced_allocation_strategy(
        self,
        purchase_orders: List[Dict[str, Any]],
        store_data: Dict[str, Any],
        demand_forecasts: Dict[str, Dict[str, float]],
        constraints: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """Balanced allocation strategy - optimizes for overall efficiency"""

        allocations = []
        stores = store_data.get('stores', [])

        min_per_store = constraints.get('min_allocation_per_store', 5)
        max_per_store = constraints.get('max_allocation_per_store', 50)

        for po in purchase_orders:
            sku_id = po['sku_id']
            total_quantity = po['quantity']

            # Calculate allocation weights based on demand forecasts
            store_weights = {}
            total_weight = 0

            for store in stores:
                store_id = store['store_id']
                key = f"{store_id}_{sku_id}"

                if key in demand_forecasts:
                    forecast_data = demand_forecasts[key]
                    weight = forecast_data['forecasted_demand'] * forecast_data['confidence_level']

                    # Apply VM priority weight if specified
                    vm_weight = constraints.get('vm_priority_weight', 0.0)
                    if store.get('store_type') == 'flagship':
                        weight *= (1 + vm_weight)

                    store_weights[store_id] = self._safe_float(weight)
                    total_weight += weight

            # Allocate based on weights
            remaining_quantity = total_quantity

            for store_id, weight in store_weights.items():
                if remaining_quantity <= 0:
                    break

                # Calculate proportional allocation
                if total_weight > 0:
                    allocation = int((weight / total_weight) * total_quantity)
                else:
                    allocation = total_quantity // len(store_weights)

                # Apply min/max constraints
                allocation = max(min_per_store, min(max_per_store, allocation))
                allocation = min(allocation, remaining_quantity)

                if allocation > 0:
                    key = f"{store_id}_{sku_id}"
                    demand_data = demand_forecasts.get(key, {})

                    allocations.append({
                        'store_id': store_id,
                        'sku_id': sku_id,
                        'allocated_quantity': self._safe_int(allocation),
                        'demand_forecast': self._safe_float(demand_data.get('forecasted_demand', 0)),
                        'priority_score': self._safe_float(weight / max(store_weights.values()) if store_weights else 0.5),
                        'allocation_strategy': 'balanced'
                    })

                    remaining_quantity -= allocation

        return allocations

    async def _aggressive_allocation_strategy(
        self,
        purchase_orders: List[Dict[str, Any]],
        store_data: Dict[str, Any],
        demand_forecasts: Dict[str, Dict[str, float]],
        constraints: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """Aggressive strategy - maximize sales potential"""

        # Similar to balanced but prioritizes high-performing stores more heavily
        allocations = await self._balanced_allocation_strategy(
            purchase_orders, store_data, demand_forecasts, constraints
        )

        # Adjust allocations to favor top performers
        for allocation in allocations:
            if allocation['priority_score'] > 0.8:
                allocation['allocated_quantity'] = self._safe_int(
                    allocation['allocated_quantity'] * 1.2
                )
            allocation['allocation_strategy'] = 'aggressive'

        return allocations

    async def _conservative_allocation_strategy(
        self,
        purchase_orders: List[Dict[str, Any]],
        store_data: Dict[str, Any],
        demand_forecasts: Dict[str, Dict[str, float]],
        constraints: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """Conservative strategy - minimize stockout risk"""

        # Similar to balanced but with more even distribution
        allocations = await self._balanced_allocation_strategy(
            purchase_orders, store_data, demand_forecasts, constraints
        )

        # Apply safety factors
        for allocation in allocations:
            allocation['allocated_quantity'] = self._safe_int(
                allocation['allocated_quantity'] * 0.8
            )
            allocation['allocation_strategy'] = 'conservative'

        return allocations

    async def _apply_allocation_constraints(
        self,
        allocations: List[Dict[str, Any]],
        constraints: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """Apply business constraints to allocations"""

        constrained_allocations = []

        for allocation in allocations:
            # Apply min/max constraints
            min_alloc = constraints.get('min_allocation_per_store', 1)
            max_alloc = constraints.get('max_allocation_per_store', 1000)

            quantity = allocation['allocated_quantity']
            quantity = max(min_alloc, min(max_alloc, quantity))

            allocation['allocated_quantity'] = self._safe_int(quantity)
            constrained_allocations.append(allocation)

        return constrained_allocations

    async def _plan_allocation_waves(
        self,
        store_allocations: List[Dict[str, Any]],
        launch_calendar: Dict[str, Any],
        constraints: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Plan allocation waves and timing"""

        try:
            waves = launch_calendar.get('waves', [
                {'wave_id': 'wave_1', 'launch_date': (datetime.now() + timedelta(days=30)).strftime('%Y-%m-%d')}
            ])

            wave_schedule = []

            for i, wave in enumerate(waves):
                wave_allocations = [
                    alloc for j, alloc in enumerate(store_allocations)
                    if j % len(waves) == i  # Simple round-robin assignment
                ]

                total_units = sum(alloc['allocated_quantity'] for alloc in wave_allocations)

                wave_schedule.append({
                    'wave_id': wave['wave_id'],
                    'launch_date': wave.get('launch_date'),
                    'stores_count': len(set(alloc['store_id'] for alloc in wave_allocations)),
                    'total_units': self._safe_int(total_units),
                    'priority': wave.get('priority', 'medium')
                })

                # Assign wave to allocations
                for alloc in wave_allocations:
                    alloc['wave_assignment'] = wave['wave_id']

            return {
                'waves': wave_schedule,
                'total_waves': len(wave_schedule),
                'launch_window_days': self._safe_int(
                    (datetime.strptime(waves[-1]['launch_date'], '%Y-%m-%d') -
                     datetime.strptime(waves[0]['launch_date'], '%Y-%m-%d')).days
                ) if len(waves) > 1 else 0
            }

        except Exception as e:
            logger.error(f"Wave planning failed: {e}")

            return {
                'waves': [{
                    'wave_id': 'wave_1',
                    'launch_date': (datetime.now() + timedelta(days=30)).strftime('%Y-%m-%d'),
                    'stores_count': len(set(alloc['store_id'] for alloc in store_allocations)),
                    'total_units': sum(alloc['allocated_quantity'] for alloc in store_allocations)
                }],
                'total_waves': 1,
                'launch_window_days': 0
            }

    async def _calculate_performance_metrics(
        self,
        store_allocations: List[Dict[str, Any]],
        demand_forecasts: Dict[str, Dict[str, float]],
        constraints: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Calculate allocation performance metrics"""

        try:
            if not store_allocations:
                return {
                    'avg_fulfillment': 0.0,
                    'allocation_efficiency': 0.0,
                    'stockout_risk': 1.0,
                    'inventory_balance': 0.0,
                    'vm_compliance': 0.0,
                    'constraints_satisfied': []
                }

            # Calculate demand fulfillment rates
            fulfillment_rates = []

            for allocation in store_allocations:
                store_id = allocation['store_id']
                sku_id = allocation['sku_id']
                allocated_qty = allocation['allocated_quantity']

                key = f"{store_id}_{sku_id}"
                if key in demand_forecasts:
                    forecasted_demand = demand_forecasts[key]['forecasted_demand']
                    fulfillment_rate = min(1.0, allocated_qty / forecasted_demand) if forecasted_demand > 0 else 1.0
                    fulfillment_rates.append(fulfillment_rate)
                    allocation['fulfillment_rate'] = fulfillment_rate
                else:
                    allocation['fulfillment_rate'] = 0.8  # Default

            avg_fulfillment = np.mean(fulfillment_rates) if fulfillment_rates else 0.0

            # Calculate allocation efficiency (how well inventory is distributed)
            allocated_quantities = [alloc['allocated_quantity'] for alloc in store_allocations]
            if allocated_quantities:
                quantity_std = np.std(allocated_quantities)
                quantity_mean = np.mean(allocated_quantities)
                efficiency = max(0, 1 - (quantity_std / quantity_mean)) if quantity_mean > 0 else 0
            else:
                efficiency = 0.0

            # Calculate stockout risk (inverse of fulfillment)
            stockout_risk = 1.0 - avg_fulfillment

            # Inventory balance score (based on variance in allocation)
            if allocated_quantities:
                cv = (np.std(allocated_quantities) / np.mean(allocated_quantities)) if np.mean(allocated_quantities) > 0 else 0
                inventory_balance = max(0, 1 - cv)
            else:
                inventory_balance = 0.0

            # VM priority compliance (simplified)
            flagship_allocations = [
                alloc for alloc in store_allocations 
                if alloc.get('priority_score', 0) > 0.8
            ]
            vm_compliance = len(flagship_allocations) / len(store_allocations) if store_allocations else 0.0

            # Constraint satisfaction
            constraints_satisfied = []

            min_per_store = constraints.get('min_allocation_per_store', 0)
            max_per_store = constraints.get('max_allocation_per_store', 1000)

            min_satisfied = all(alloc['allocated_quantity'] >= min_per_store for alloc in store_allocations)
            max_satisfied = all(alloc['allocated_quantity'] <= max_per_store for alloc in store_allocations)

            if min_satisfied:
                constraints_satisfied.append("Minimum allocation per store constraint satisfied")
            if max_satisfied:
                constraints_satisfied.append("Maximum allocation per store constraint satisfied")

            return {
                'avg_fulfillment': self._safe_float(avg_fulfillment),
                'allocation_efficiency': self._safe_float(efficiency),
                'stockout_risk': self._safe_float(stockout_risk),
                'inventory_balance': self._safe_float(inventory_balance),
                'vm_compliance': self._safe_float(vm_compliance),
                'constraints_satisfied': constraints_satisfied,
                'warnings': [],
                'suggestions': []
            }

        except Exception as e:
            logger.error(f"Performance calculation failed: {e}")

            return {
                'avg_fulfillment': 0.5,
                'allocation_efficiency': 0.5,
                'stockout_risk': 0.5,
                'inventory_balance': 0.5,
                'vm_compliance': 0.5,
                'constraints_satisfied': [],
                'warnings': [f"Performance calculation failed: {e}"]
            }

    async def _generate_transfer_recommendations(
        self,
        store_allocations: List[Dict[str, Any]],
        demand_forecasts: Dict[str, Dict[str, float]],
        constraints: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """Generate transfer recommendations for inventory rebalancing"""

        try:
            transfer_recommendations = []

            # Group allocations by SKU
            sku_groups = {}
            for allocation in store_allocations:
                sku_id = allocation['sku_id']
                if sku_id not in sku_groups:
                    sku_groups[sku_id] = []
                sku_groups[sku_id].append(allocation)

            # Analyze each SKU for transfer opportunities
            for sku_id, allocations in sku_groups.items():
                if len(allocations) < 2:
                    continue

                # Find over and under allocated stores
                over_allocated = []
                under_allocated = []

                for allocation in allocations:
                    allocated_qty = allocation['allocated_quantity']
                    forecasted_demand = allocation.get('demand_forecast', allocated_qty)

                    if allocated_qty > forecasted_demand * 1.2:  # 20% buffer
                        surplus = allocated_qty - int(forecasted_demand)
                        over_allocated.append({
                            'store_id': allocation['store_id'],
                            'surplus': surplus,
                            'allocation': allocation
                        })
                    elif allocated_qty < forecasted_demand * 0.8:  # 20% shortage
                        shortage = int(forecasted_demand) - allocated_qty
                        under_allocated.append({
                            'store_id': allocation['store_id'],
                            'shortage': shortage,
                            'allocation': allocation
                        })

                # Generate transfer recommendations
                for over_store in over_allocated:
                    for under_store in under_allocated:
                        if over_store['surplus'] <= 0 or under_store['shortage'] <= 0:
                            continue

                        transfer_qty = min(over_store['surplus'], under_store['shortage'])

                        if transfer_qty > 0:
                            transfer_recommendations.append({
                                'sku_id': sku_id,
                                'from_store': over_store['store_id'],
                                'to_store': under_store['store_id'],
                                'recommended_quantity': self._safe_int(transfer_qty),
                                'reason': 'demand_optimization',
                                'expected_benefit': self._safe_float(transfer_qty * 0.1)  # Estimated benefit
                            })

                            # Update surpluses/shortages
                            over_store['surplus'] -= transfer_qty
                            under_store['shortage'] -= transfer_qty

            return transfer_recommendations[:5]  # Limit to top 5 recommendations

        except Exception as e:
            logger.error(f"Transfer recommendation failed: {e}")
            return []

    async def _analyze_alternative_strategies(
        self,
        purchase_orders: List[Dict[str, Any]],
        store_data: Dict[str, Any],
        demand_forecasts: Dict[str, Dict[str, float]],
        constraints: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Analyze alternative allocation strategies for comparison"""

        try:
            strategy_results = {}

            for strategy_name in ['balanced', 'aggressive', 'conservative']:
                if strategy_name == constraints.get('allocation_strategy'):
                    continue  # Skip current strategy

                # Run alternative strategy
                alt_allocations = await self.allocation_strategies[strategy_name](
                    purchase_orders, store_data, demand_forecasts, constraints
                )

                # Calculate metrics
                alt_metrics = await self._calculate_performance_metrics(
                    alt_allocations, demand_forecasts, constraints
                )

                strategy_results[strategy_name] = {
                    'fulfillment_rate': self._safe_float(alt_metrics['avg_fulfillment']),
                    'efficiency_score': self._safe_float(alt_metrics['allocation_efficiency']),
                    'stockout_risk': self._safe_float(alt_metrics['stockout_risk']),
                    'total_allocations': len(alt_allocations)
                }

            return strategy_results

        except Exception as e:
            logger.error(f"Alternative strategy analysis failed: {e}")
            return {}

    # Business rule validation methods
    def _validate_allocation_balance(self, data: Dict[str, Any]) -> bool:
        """Validate allocation balance across stores"""
        constraints = data.get('constraints', {})
        min_per_store = constraints.get('min_allocation_per_store', 1)
        max_per_store = constraints.get('max_allocation_per_store', 1000)

        return min_per_store <= max_per_store and min_per_store >= 0

    def _validate_capacity_constraints(self, data: Dict[str, Any]) -> bool:
        """Validate store capacity constraints"""
        store_data = data.get('store_data', {})
        stores = store_data.get('stores', [])

        return all(store.get('capacity', 0) > 0 for store in stores)

    def _validate_minimum_allocations(self, data: Dict[str, Any]) -> bool:
        """Validate minimum allocation requirements"""
        constraints = data.get('constraints', {})
        min_alloc = constraints.get('min_allocation_per_store', 1)

        return min_alloc >= 0 and min_alloc <= 100  # Reasonable range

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

# Create the pre-allocation agent instance
pre_allocation_agent = PreAllocationAgent()
