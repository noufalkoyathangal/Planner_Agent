"""
Enhanced retail-specific Pydantic schemas for comprehensive data validation.
Includes all entities required for retail planning operations.
"""

from datetime import datetime, date
from typing import Any, Dict, List, Optional, Union
from uuid import UUID
from decimal import Decimal
from enum import Enum

from pydantic import BaseModel, Field, validator, root_validator

# Core Enums
class SeasonType(str, Enum):
    SPRING = "spring"
    SUMMER = "summer"
    FALL = "fall"
    WINTER = "winter"
    HOLIDAY = "holiday"
    ALL_SEASON = "all_season"

class LifecycleStage(str, Enum):
    NEW = "new"
    CORE = "core"
    CARRYOVER = "carryover"
    CLEARANCE = "clearance"
    DISCONTINUED = "discontinued"

class PriceSegment(str, Enum):
    VALUE = "value"
    MID = "mid"
    PREMIUM = "premium"
    LUXURY = "luxury"

class StoreType(str, Enum):
    FLAGSHIP = "flagship"
    PREMIUM = "premium"
    STANDARD = "standard"
    OUTLET = "outlet"
    POPUP = "popup"

class LocationTier(str, Enum):
    TIER1 = "tier1"  # Major metropolitan areas
    TIER2 = "tier2"  # Secondary cities
    TIER3 = "tier3"  # Smaller markets

class VendorRating(str, Enum):
    A_PLUS = "A+"
    A = "A"
    B_PLUS = "B+"
    B = "B"
    C = "C"

class PaymentTerms(str, Enum):
    COD = "COD"
    NET15 = "NET15"
    NET30 = "NET30"
    NET45 = "NET45"
    NET60 = "NET60"

# Base Models
class TimestampedModel(BaseModel):
    """Base model with timestamp fields"""
    created_at: datetime = Field(default_factory=datetime.now)
    updated_at: Optional[datetime] = None
    
    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }

# SKU and Product Models
class SizeInfo(BaseModel):
    """Size information for products"""
    size_type: str = Field(..., description="Type of sizing (e.g., 'apparel', 'shoes', 'one_size')")
    available_sizes: List[str] = Field(..., description="List of available sizes")
    size_curve: Optional[Dict[str, float]] = Field(None, description="Size distribution curve")
    
    @validator('size_curve')
    def validate_size_curve(cls, v):
        if v and abs(sum(v.values()) - 1.0) > 0.01:
            raise ValueError("Size curve percentages must sum to 1.0")
        return v

class ColorInfo(BaseModel):
    """Color information for products"""
    primary_color: str = Field(..., description="Primary color name")
    color_code: Optional[str] = Field(None, description="Color code (hex or other)")
    color_family: str = Field(..., description="Color family (neutral, bright, dark, etc.)")
    seasonal_relevance: List[SeasonType] = Field(default_factory=list)

class FabricInfo(BaseModel):
    """Fabric and material information"""
    composition: Dict[str, float] = Field(..., description="Material composition percentages")
    care_instructions: List[str] = Field(default_factory=list)
    sustainability_rating: Optional[str] = Field(None)
    
    @validator('composition')
    def validate_composition(cls, v):
        if abs(sum(v.values()) - 100.0) > 0.1:
            raise ValueError("Fabric composition must sum to 100%")
        return v

class PricingInfo(BaseModel):
    """Comprehensive pricing information"""
    cost: Decimal = Field(..., gt=0, description="Product cost")
    suggested_retail_price: Decimal = Field(..., gt=0, description="Suggested retail price")
    margin_percentage: float = Field(..., ge=0, le=1, description="Target margin (0-1)")
    price_segment: PriceSegment
    promotional_price: Optional[Decimal] = Field(None, description="Promotional pricing")
    competitive_price_range: Optional[Dict[str, Decimal]] = Field(None, description="Competitor pricing")
    
    @validator('suggested_retail_price')
    def validate_retail_price(cls, v, values):
        if 'cost' in values and v <= values['cost']:
            raise ValueError("Retail price must be greater than cost")
        return v
    
    # @root_validator
    @root_validator(skip_on_failure=True)
    def validate_margin(cls, values):
        cost = values.get('cost')
        retail = values.get('suggested_retail_price')
        margin = values.get('margin_percentage')
        
        if cost and retail and margin:
            calculated_margin = (retail - cost) / retail
            if abs(calculated_margin - margin) > 0.01:
                raise ValueError("Margin percentage doesn't match cost and retail price")
        
        return values

class SKUMaster(TimestampedModel):
    """Complete SKU master data model"""
    sku_id: str = Field(..., description="Unique SKU identifier")
    product_name: str = Field(..., min_length=1, max_length=200)
    
    # Categorization
    category: str = Field(..., description="Primary category")
    subcategory: Optional[str] = Field(None, description="Subcategory")
    brand: str = Field(..., description="Brand name")
    collection: Optional[str] = Field(None, description="Collection or line")
    
    # Product attributes
    description: Optional[str] = Field(None, max_length=1000)
    size_info: SizeInfo
    color_info: ColorInfo
    fabric_info: Optional[FabricInfo] = None
    
    # Lifecycle and seasonality
    lifecycle_stage: LifecycleStage
    seasons: List[SeasonType] = Field(..., min_items=1)
    launch_date: Optional[date] = Field(None)
    discontinue_date: Optional[date] = Field(None)
    
    # Pricing
    pricing: PricingInfo
    
    # Business metrics
    trend_score: float = Field(..., ge=0, le=1, description="Trend relevance score")
    velocity_rating: Optional[str] = Field(None, description="Sales velocity rating")
    newness_factor: float = Field(..., ge=0, le=1, description="How new/innovative the product is")
    
    # Supply chain
    lead_time_days: int = Field(..., ge=0, description="Production lead time")
    minimum_order_quantity: int = Field(..., ge=1, description="Minimum order quantity")
    pack_size: int = Field(..., ge=1, description="Pack size for ordering")
    
    # Compliance and certifications
    certifications: List[str] = Field(default_factory=list)
    restricted_regions: List[str] = Field(default_factory=list)
    
    # Metadata
    tags: List[str] = Field(default_factory=list)
    custom_attributes: Dict[str, Any] = Field(default_factory=dict)
    
    @validator('seasons')
    def validate_seasons(cls, v):
        if SeasonType.ALL_SEASON in v and len(v) > 1:
            raise ValueError("ALL_SEASON cannot be combined with other seasons")
        return v

# Store Models
class StoreCapacity(BaseModel):
    """Store capacity and space information"""
    total_selling_space_sqft: Optional[int] = Field(None, ge=0)
    fixture_count: Dict[str, int] = Field(default_factory=dict, description="Fixture counts by type")
    max_sku_capacity: int = Field(..., ge=0, description="Maximum SKU capacity")
    storage_space_sqft: Optional[int] = Field(None, ge=0)

class Demographics(BaseModel):
    """Store demographic information"""
    primary_age_group: str = Field(..., description="Primary customer age group")
    income_level: str = Field(..., description="Average income level")
    lifestyle_profile: List[str] = Field(default_factory=list)
    demographic_score: float = Field(..., ge=0, le=1, description="Demographic match score")

class StorePerformance(BaseModel):
    """Historical store performance metrics"""
    annual_sales: Optional[Decimal] = Field(None, ge=0)
    monthly_avg_sales: Optional[Decimal] = Field(None, ge=0)
    sales_per_sqft: Optional[Decimal] = Field(None, ge=0)
    average_transaction_value: Optional[Decimal] = Field(None, ge=0)
    conversion_rate: Optional[float] = Field(None, ge=0, le=1)
    performance_rating: Optional[str] = Field(None, description="Performance tier rating")

class StoreMaster(TimestampedModel):
    """Complete store master data model"""
    store_id: str = Field(..., description="Unique store identifier")
    store_name: str = Field(..., min_length=1, max_length=200)
    
    # Classification
    store_type: StoreType
    location_tier: LocationTier
    region: str = Field(..., description="Geographic region")
    district: Optional[str] = Field(None, description="District or area")
    
    # Location details
    address: str = Field(..., min_length=1)
    city: str = Field(..., min_length=1)
    state_province: str = Field(..., min_length=1)
    postal_code: str = Field(..., min_length=1)
    country: str = Field(..., min_length=1)
    coordinates: Optional[Dict[str, float]] = Field(None, description="Lat/Long coordinates")
    
    # Store characteristics
    capacity: StoreCapacity
    demographics: Demographics
    performance: StorePerformance
    
    # Operational info
    opening_date: date
    manager_id: Optional[str] = Field(None, description="Store manager identifier")
    operating_hours: Optional[Dict[str, str]] = Field(None)
    seasonal_patterns: Optional[Dict[str, float]] = Field(None)
    
    # VM and merchandising
    vm_priority_level: str = Field("standard", description="Visual merchandising priority")
    display_guidelines: List[str] = Field(default_factory=list)
    fixture_constraints: Dict[str, Any] = Field(default_factory=dict)
    
    # Status
    is_active: bool = Field(True)
    special_attributes: List[str] = Field(default_factory=list)
    
    # Metadata
    tags: List[str] = Field(default_factory=list)
    custom_attributes: Dict[str, Any] = Field(default_factory=dict)

# Vendor Models
class VendorContact(BaseModel):
    """Vendor contact information"""
    primary_contact_name: str
    email: str = Field(..., pattern=r'^[^@]+@[^@]+\.[^@]+$')
    phone: Optional[str] = Field(None)
    secondary_contacts: List[Dict[str, str]] = Field(default_factory=list)

class VendorCapabilities(BaseModel):
    """Vendor production capabilities"""
    max_monthly_capacity: int = Field(..., ge=0)
    lead_time_days_min: int = Field(..., ge=0)
    lead_time_days_max: int = Field(..., ge=0)
    minimum_order_quantity: int = Field(..., ge=1)
    supported_categories: List[str] = Field(..., min_items=1)
    quality_certifications: List[str] = Field(default_factory=list)
    sustainability_certifications: List[str] = Field(default_factory=list)

class VendorFinancial(BaseModel):
    """Vendor financial information"""
    payment_terms: PaymentTerms
    credit_limit: Optional[Decimal] = Field(None, ge=0)
    currency: str = Field("USD", description="Primary currency")
    discount_terms: Optional[str] = Field(None)
    
class VendorPerformance(BaseModel):
    """Vendor performance metrics"""
    on_time_delivery_rate: float = Field(..., ge=0, le=1)
    quality_rating: VendorRating
    responsiveness_rating: VendorRating
    cost_competitiveness: VendorRating
    overall_rating: VendorRating
    last_review_date: Optional[date] = Field(None)

class VendorMaster(TimestampedModel):
    """Complete vendor master data model"""
    vendor_id: str = Field(..., description="Unique vendor identifier")
    vendor_name: str = Field(..., min_length=1, max_length=200)
    
    # Basic info
    legal_name: str = Field(..., min_length=1)
    tax_id: Optional[str] = Field(None)
    
    # Location
    address: str = Field(..., min_length=1)
    city: str = Field(..., min_length=1)
    state_province: str = Field(..., min_length=1)
    postal_code: str = Field(..., min_length=1)
    country: str = Field(..., min_length=1)
    
    # Contact information
    contact_info: VendorContact
    
    # Business details
    capabilities: VendorCapabilities
    financial_info: VendorFinancial
    performance: VendorPerformance
    
    # Status and classification
    vendor_type: str = Field(..., description="Type of vendor (manufacturer, distributor, etc.)")
    is_active: bool = Field(True)
    is_preferred: bool = Field(False)
    risk_level: str = Field("medium", description="Risk assessment level")
    
    # Compliance
    compliance_status: str = Field("compliant", description="Compliance status")
    audit_date: Optional[date] = Field(None)
    certifications: List[str] = Field(default_factory=list)
    
    # Contract info
    contract_start_date: Optional[date] = Field(None)
    contract_end_date: Optional[date] = Field(None)
    
    # Metadata
    tags: List[str] = Field(default_factory=list)
    custom_attributes: Dict[str, Any] = Field(default_factory=dict)

# Planning Models
class AssortmentPlanItem(BaseModel):
    """Individual item in assortment plan"""
    sku_id: str
    store_id: str
    planned_quantity: int = Field(..., ge=0)
    planned_sales: Optional[Decimal] = Field(None, ge=0)
    planned_margin: Optional[float] = Field(None, ge=0, le=1)
    confidence_score: float = Field(..., ge=0, le=1)
    allocation_reason: Optional[str] = Field(None)
    constraints_applied: List[str] = Field(default_factory=list)

class AssortmentPlan(TimestampedModel):
    """Complete assortment plan"""
    plan_id: str = Field(..., description="Unique plan identifier")
    plan_name: str = Field(..., min_length=1, max_length=200)
    
    # Planning parameters
    season: SeasonType
    categories: List[str] = Field(..., min_items=1)
    planning_horizon_weeks: int = Field(..., ge=1, le=52)
    
    # Financial parameters
    total_budget: Decimal = Field(..., gt=0)
    budget_allocated: Decimal = Field(..., ge=0)
    target_margin: float = Field(..., ge=0, le=1)
    
    # Plan items
    items: List[AssortmentPlanItem] = Field(..., min_items=1)
    
    # Metrics
    total_skus: int = Field(..., ge=0)
    total_stores_covered: int = Field(..., ge=0)
    budget_utilization: float = Field(..., ge=0, le=1)
    
    # ML insights
    clustering_algorithm: Optional[str] = Field(None)
    demand_forecast_accuracy: Optional[float] = Field(None, ge=0, le=1)
    optimization_score: Optional[float] = Field(None, ge=0, le=1)
    
    # Status
    status: str = Field("draft", description="Plan status")
    approved_by: Optional[str] = Field(None)
    approved_at: Optional[datetime] = Field(None)
    
    # Metadata
    tags: List[str] = Field(default_factory=list)
    notes: Optional[str] = Field(None, max_length=2000)
    
    @validator('budget_allocated')
    def validate_budget_allocation(cls, v, values):
        if 'total_budget' in values and v > values['total_budget']:
            raise ValueError("Allocated budget cannot exceed total budget")
        return v

class PurchaseOrderItem(BaseModel):
    """Individual item in purchase order"""
    sku_id: str
    quantity: int = Field(..., ge=1)
    unit_cost: Decimal = Field(..., gt=0)
    total_cost: Decimal = Field(..., gt=0)
    requested_delivery_date: date
    special_instructions: Optional[str] = Field(None, max_length=500)
    
    @validator('total_cost')
    def validate_total_cost(cls, v, values):
        if 'quantity' in values and 'unit_cost' in values:
            expected_total = values['quantity'] * values['unit_cost']
            if abs(v - expected_total) > Decimal('0.01'):
                raise ValueError("Total cost must equal quantity × unit cost")
        return v

class PurchaseOrder(TimestampedModel):
    """Complete purchase order"""
    po_id: str = Field(..., description="Unique PO identifier")
    vendor_id: str = Field(..., description="Vendor identifier")
    
    # Order details
    po_date: date = Field(default_factory=date.today)
    requested_delivery_date: date
    payment_terms: PaymentTerms
    
    # Items
    items: List[PurchaseOrderItem] = Field(..., min_items=1)
    
    # Totals
    subtotal: Decimal = Field(..., gt=0)
    tax_amount: Decimal = Field(..., ge=0)
    total_amount: Decimal = Field(..., gt=0)
    
    # Status
    status: str = Field("draft", description="PO status")
    approved_by: Optional[str] = Field(None)
    approved_at: Optional[datetime] = Field(None)
    
    # Logistics
    shipping_address: str = Field(..., min_length=1)
    shipping_method: Optional[str] = Field(None)
    tracking_number: Optional[str] = Field(None)
    
    # Metadata
    notes: Optional[str] = Field(None, max_length=2000)
    reference_numbers: Dict[str, str] = Field(default_factory=dict)
    
    @validator('total_amount')
    def validate_total_amount(cls, v, values):
        if 'subtotal' in values and 'tax_amount' in values:
            expected_total = values['subtotal'] + values['tax_amount']
            if abs(v - expected_total) > Decimal('0.01'):
                raise ValueError("Total amount must equal subtotal + tax")
        return v

class AllocationItem(BaseModel):
    """Individual allocation item"""
    store_id: str
    sku_id: str
    allocated_quantity: int = Field(..., ge=0)
    demand_forecast: float = Field(..., ge=0)
    priority_score: float = Field(..., ge=0, le=1)
    allocation_method: str = Field(..., description="Method used for allocation")
    wave_id: Optional[str] = Field(None, description="Allocation wave identifier")

class AllocationPlan(TimestampedModel):
    """Store allocation plan"""
    allocation_id: str = Field(..., description="Unique allocation identifier")
    plan_name: str = Field(..., min_length=1, max_length=200)
    
    # Source information
    source_po_ids: List[str] = Field(..., min_items=1, description="Source purchase orders")
    
    # Strategy
    allocation_strategy: str = Field(..., description="Allocation strategy used")
    optimization_objectives: List[str] = Field(..., min_items=1)
    
    # Allocations
    allocations: List[AllocationItem] = Field(..., min_items=1)
    
    # Metrics
    total_units_allocated: int = Field(..., ge=0)
    stores_covered: int = Field(..., ge=0)
    average_fulfillment_rate: float = Field(..., ge=0, le=1)
    
    # Wave information
    total_waves: int = Field(..., ge=1)
    wave_schedule: List[Dict[str, Any]] = Field(default_factory=list)
    
    # Status
    status: str = Field("draft", description="Allocation status")
    approved_by: Optional[str] = Field(None)
    approved_at: Optional[datetime] = Field(None)
    
    # Metadata
    notes: Optional[str] = Field(None, max_length=2000)
    performance_metrics: Dict[str, float] = Field(default_factory=dict)

# Response Models for API
class PlanningResponse(BaseModel):
    """Response for planning operations"""
    success: bool
    plan_id: str
    message: str
    execution_time_seconds: float
    confidence_score: Optional[float] = Field(None, ge=0, le=1)
    warnings: List[str] = Field(default_factory=list)
    recommendations: List[str] = Field(default_factory=list)

class ValidationResult(BaseModel):
    """Data validation result"""
    is_valid: bool
    errors: List[str] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)
    quality_score: float = Field(..., ge=0, le=1)

class BulkOperationResult(BaseModel):
    """Result of bulk operations"""
    total_records: int = Field(..., ge=0)
    successful_records: int = Field(..., ge=0)
    failed_records: int = Field(..., ge=0)
    errors: List[str] = Field(default_factory=list)
    processing_time_seconds: float = Field(..., ge=0)

# Export Models
class ExportRequest(BaseModel):
    """Request for data export"""
    export_format: str = Field(..., pattern=r'^(csv|excel|json)$')
    entity_type: str = Field(..., description="Type of entity to export")
    filters: Dict[str, Any] = Field(default_factory=dict)
    columns: Optional[List[str]] = Field(None, description="Specific columns to export")
    include_metadata: bool = Field(False)

class ExportResult(BaseModel):
    """Result of export operation"""
    export_id: str
    file_url: str
    file_size_bytes: int
    record_count: int
    export_format: str
    created_at: datetime = Field(default_factory=datetime.now)
    expires_at: Optional[datetime] = Field(None)
