"""
Data Integration Layer for retail systems (PLM, ERP, POS).
Provides abstract connectors and data validation workflows.
"""

import asyncio
import pandas as pd
import numpy as np
from typing import Any, Dict, List, Optional, Tuple, Protocol
from datetime import datetime, timedelta
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
import json
import httpx
from pydantic import BaseModel, ValidationError

from loguru import logger

@dataclass
class DataQualityMetrics:
    """Data quality assessment metrics"""
    completeness_score: float
    consistency_score: float
    accuracy_score: float
    timeliness_score: float
    overall_score: float
    issues: List[str] = field(default_factory=list)
    recommendations: List[str] = field(default_factory=list)

@dataclass
class DataSyncResult:
    """Result of data synchronization operation"""
    success: bool
    records_processed: int
    records_created: int
    records_updated: int
    records_failed: int
    sync_duration_seconds: float
    quality_metrics: DataQualityMetrics
    error_details: List[str] = field(default_factory=list)

class DataConnector(ABC):
    """Abstract base class for all data connectors"""
    
    def __init__(self, connector_id: str, config: Dict[str, Any]):
        self.connector_id = connector_id
        self.config = config
        self.is_connected = False
        self.last_sync_time: Optional[datetime] = None
        
    @abstractmethod
    async def connect(self) -> bool:
        """Establish connection to the data source"""
        pass
    
    @abstractmethod
    async def disconnect(self) -> None:
        """Close connection to the data source"""
        pass
    
    @abstractmethod
    async def test_connection(self) -> bool:
        """Test if connection is working"""
        pass
    
    @abstractmethod
    async def sync_data(self, sync_params: Dict[str, Any]) -> DataSyncResult:
        """Synchronize data from the source"""
        pass
    
    @abstractmethod
    async def get_schema(self) -> Dict[str, Any]:
        """Get data schema information"""
        pass

class PLMConnector(DataConnector):
    """
    Product Lifecycle Management (PLM) system connector.
    Handles product master data, attributes, and lifecycle information.
    """
    
    def __init__(self, config: Dict[str, Any]):
        super().__init__("PLM", config)
        self.api_base_url = config.get("api_url", "")
        self.api_key = config.get("api_key", "")
        self.client: Optional[httpx.AsyncClient] = None
        
    async def connect(self) -> bool:
        """Connect to PLM system"""
        try:
            self.client = httpx.AsyncClient(
                base_url=self.api_base_url,
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json"
                },
                timeout=30.0
            )
            
            # Test connection
            is_connected = await self.test_connection()
            self.is_connected = is_connected
            
            if is_connected:
                logger.info(f"PLM connector {self.connector_id} connected successfully")
            else:
                logger.error(f"PLM connector {self.connector_id} connection failed")
                
            return is_connected
            
        except Exception as e:
            logger.error(f"PLM connection error: {e}")
            self.is_connected = False
            return False
    
    async def disconnect(self) -> None:
        """Disconnect from PLM system"""
        if self.client:
            await self.client.aclose()
            self.client = None
        self.is_connected = False
        logger.info(f"PLM connector {self.connector_id} disconnected")
    
    async def test_connection(self) -> bool:
        """Test PLM connection"""
        try:
            if not self.client:
                return False
                
            # Try to fetch system status or basic endpoint
            response = await self.client.get("/health")
            return response.status_code == 200
            
        except Exception as e:
            logger.error(f"PLM connection test failed: {e}")
            return False
    
    async def sync_data(self, sync_params: Dict[str, Any]) -> DataSyncResult:
        """Sync product data from PLM"""
        start_time = datetime.now()
        
        try:
            if not self.is_connected:
                await self.connect()
            
            # Extract sync parameters
            sync_type = sync_params.get("sync_type", "full")
            categories = sync_params.get("categories", [])
            last_modified = sync_params.get("last_modified")
            
            # Fetch product data
            products = await self._fetch_products(sync_type, categories, last_modified)
            
            # Validate and process data
            processed_products = []
            validation_errors = []
            
            for product_data in products:
                try:
                    validated_product = self._validate_product_data(product_data)
                    processed_products.append(validated_product)
                except ValidationError as e:
                    validation_errors.append(f"Product {product_data.get('id', 'unknown')}: {e}")
            
            # Calculate data quality metrics
            quality_metrics = self._assess_data_quality(processed_products, validation_errors)
            
            # Simulate database storage (in production, this would save to database)
            records_created = len([p for p in processed_products if p.get('is_new', True)])
            records_updated = len(processed_products) - records_created
            
            sync_duration = (datetime.now() - start_time).total_seconds()
            
            result = DataSyncResult(
                success=True,
                records_processed=len(products),
                records_created=records_created,
                records_updated=records_updated,
                records_failed=len(validation_errors),
                sync_duration_seconds=sync_duration,
                quality_metrics=quality_metrics,
                error_details=validation_errors
            )
            
            self.last_sync_time = datetime.now()
            logger.info(f"PLM sync completed: {len(processed_products)} products processed")
            
            return result
            
        except Exception as e:
            sync_duration = (datetime.now() - start_time).total_seconds()
            logger.error(f"PLM sync failed: {e}")
            
            return DataSyncResult(
                success=False,
                records_processed=0,
                records_created=0,
                records_updated=0,
                records_failed=0,
                sync_duration_seconds=sync_duration,
                quality_metrics=DataQualityMetrics(0, 0, 0, 0, 0),
                error_details=[str(e)]
            )
    
    async def get_schema(self) -> Dict[str, Any]:
        """Get PLM data schema"""
        return {
            "products": {
                "id": {"type": "string", "required": True},
                "name": {"type": "string", "required": True},
                "category": {"type": "string", "required": True},
                "subcategory": {"type": "string", "required": False},
                "brand": {"type": "string", "required": True},
                "cost": {"type": "float", "required": True},
                "suggested_retail_price": {"type": "float", "required": False},
                "color": {"type": "string", "required": False},
                "size_range": {"type": "array", "required": False},
                "fabric_composition": {"type": "string", "required": False},
                "care_instructions": {"type": "string", "required": False},
                "lifecycle_stage": {"type": "string", "required": True},
                "season": {"type": "string", "required": True},
                "created_date": {"type": "datetime", "required": True},
                "last_modified": {"type": "datetime", "required": True}
            }
        }
    
    async def _fetch_products(
        self, 
        sync_type: str, 
        categories: List[str], 
        last_modified: Optional[str]
    ) -> List[Dict[str, Any]]:
        """Fetch products from PLM API"""
        
        # In production, this would make actual API calls
        # For now, generate mock data
        mock_products = self._generate_mock_plm_data(categories)
        
        if sync_type == "incremental" and last_modified:
            # Filter by last modified date
            last_modified_dt = datetime.fromisoformat(last_modified)
            mock_products = [
                p for p in mock_products 
                if datetime.fromisoformat(p["last_modified"]) > last_modified_dt
            ]
        
        return mock_products
    
    def _generate_mock_plm_data(self, categories: List[str]) -> List[Dict[str, Any]]:
        """Generate mock PLM data for testing"""
        
        if not categories:
            categories = ["apparel", "accessories", "shoes"]
        
        products = []
        
        for i, category in enumerate(categories):
            for j in range(20):  # 20 products per category
                product = {
                    "id": f"PLM{category[:3].upper()}{i:02d}{j:03d}",
                    "name": f"{category.title()} Product {j+1}",
                    "category": category,
                    "subcategory": f"{category}_sub_{j%3}",
                    "brand": f"Brand_{j%5}",
                    "cost": round(np.random.uniform(20, 150), 2),
                    "suggested_retail_price": 0,  # Will be calculated
                    "color": np.random.choice(["black", "white", "blue", "red", "green"]),
                    "size_range": ["XS", "S", "M", "L", "XL"] if category == "apparel" else ["ONE SIZE"],
                    "fabric_composition": "Cotton 80%, Polyester 20%" if category == "apparel" else "Mixed materials",
                    "care_instructions": "Machine wash cold",
                    "lifecycle_stage": np.random.choice(["new", "core", "carryover"]),
                    "season": np.random.choice(["spring", "summer", "fall", "winter", "all"]),
                    "created_date": (datetime.now() - timedelta(days=np.random.randint(1, 365))).isoformat(),
                    "last_modified": (datetime.now() - timedelta(days=np.random.randint(1, 30))).isoformat()
                }
                
                # Calculate suggested retail price
                product["suggested_retail_price"] = round(product["cost"] * np.random.uniform(2.2, 3.5), 2)
                
                products.append(product)
        
        return products
    
    def _validate_product_data(self, product_data: Dict[str, Any]) -> Dict[str, Any]:
        """Validate product data against schema"""
        
        schema = self.get_schema()["products"]
        validated_product = product_data.copy()
        
        # Check required fields
        for field, field_schema in schema.items():
            if field_schema["required"] and field not in product_data:
                raise ValidationError(f"Required field '{field}' missing")
        
        # Type validation
        if "cost" in validated_product and validated_product["cost"] <= 0:
            raise ValidationError("Cost must be positive")
            
        if "suggested_retail_price" in validated_product and validated_product["suggested_retail_price"] < validated_product.get("cost", 0):
            raise ValidationError("Retail price cannot be less than cost")
        
        return validated_product
    
    def _assess_data_quality(
        self, 
        products: List[Dict[str, Any]], 
        validation_errors: List[str]
    ) -> DataQualityMetrics:
        """Assess data quality metrics"""
        
        if not products:
            return DataQualityMetrics(0, 0, 0, 0, 0)
        
        # Completeness: percentage of non-null values
        total_fields = len(products) * len(products[0]) if products else 0
        non_null_fields = sum(
            sum(1 for v in product.values() if v is not None and v != "") 
            for product in products
        )
        completeness = non_null_fields / total_fields if total_fields > 0 else 0
        
        # Consistency: percentage of products without validation errors
        consistency = (len(products) - len(validation_errors)) / len(products) if products else 0
        
        # Accuracy: based on data validation rules
        accuracy = 0.9  # Simplified - would check against business rules
        
        # Timeliness: based on last_modified dates
        recent_products = sum(
            1 for p in products 
            if (datetime.now() - datetime.fromisoformat(p["last_modified"])).days <= 30
        )
        timeliness = recent_products / len(products) if products else 0
        
        overall_score = (completeness + consistency + accuracy + timeliness) / 4
        
        # Generate recommendations
        recommendations = []
        if completeness < 0.8:
            recommendations.append("Improve data completeness - many fields are empty")
        if consistency < 0.9:
            recommendations.append("Address data validation errors")
        if timeliness < 0.7:
            recommendations.append("Update product data more frequently")
        
        return DataQualityMetrics(
            completeness_score=completeness,
            consistency_score=consistency,
            accuracy_score=accuracy,
            timeliness_score=timeliness,
            overall_score=overall_score,
            issues=validation_errors,
            recommendations=recommendations
        )

class ERPConnector(DataConnector):
    """
    Enterprise Resource Planning (ERP) system connector.
    Handles financial data, inventory levels, and business transactions.
    """
    
    def __init__(self, config: Dict[str, Any]):
        super().__init__("ERP", config)
        self.connection_string = config.get("connection_string", "")
        self.database_type = config.get("database_type", "postgresql")
        
    async def connect(self) -> bool:
        """Connect to ERP system"""
        try:
            # In production, this would establish actual database connection
            logger.info(f"Connecting to ERP system: {self.database_type}")
            
            # Simulate connection
            await asyncio.sleep(0.1)
            self.is_connected = True
            
            logger.info(f"ERP connector {self.connector_id} connected successfully")
            return True
            
        except Exception as e:
            logger.error(f"ERP connection error: {e}")
            self.is_connected = False
            return False
    
    async def disconnect(self) -> None:
        """Disconnect from ERP system"""
        self.is_connected = False
        logger.info(f"ERP connector {self.connector_id} disconnected")
    
    async def test_connection(self) -> bool:
        """Test ERP connection"""
        return self.is_connected
    
    async def sync_data(self, sync_params: Dict[str, Any]) -> DataSyncResult:
        """Sync financial and inventory data from ERP"""
        start_time = datetime.now()
        
        try:
            if not self.is_connected:
                await self.connect()
            
            # Extract sync parameters
            data_types = sync_params.get("data_types", ["inventory", "financial"])
            
            synced_records = []
            
            # Sync different data types
            if "inventory" in data_types:
                inventory_data = await self._fetch_inventory_data()
                synced_records.extend(inventory_data)
            
            if "financial" in data_types:
                financial_data = await self._fetch_financial_data()
                synced_records.extend(financial_data)
            
            if "vendor" in data_types:
                vendor_data = await self._fetch_vendor_data()
                synced_records.extend(vendor_data)
            
            # Validate data
            validation_errors = []
            validated_records = []
            
            for record in synced_records:
                try:
                    validated_record = self._validate_erp_data(record)
                    validated_records.append(validated_record)
                except ValidationError as e:
                    validation_errors.append(f"Record {record.get('id', 'unknown')}: {e}")
            
            # Calculate metrics
            quality_metrics = self._assess_erp_data_quality(validated_records, validation_errors)
            sync_duration = (datetime.now() - start_time).total_seconds()
            
            result = DataSyncResult(
                success=True,
                records_processed=len(synced_records),
                records_created=len([r for r in validated_records if r.get('is_new', True)]),
                records_updated=len(validated_records) - len([r for r in validated_records if r.get('is_new', True)]),
                records_failed=len(validation_errors),
                sync_duration_seconds=sync_duration,
                quality_metrics=quality_metrics,
                error_details=validation_errors
            )
            
            self.last_sync_time = datetime.now()
            logger.info(f"ERP sync completed: {len(validated_records)} records processed")
            
            return result
            
        except Exception as e:
            sync_duration = (datetime.now() - start_time).total_seconds()
            logger.error(f"ERP sync failed: {e}")
            
            return DataSyncResult(
                success=False,
                records_processed=0,
                records_created=0,
                records_updated=0,
                records_failed=0,
                sync_duration_seconds=sync_duration,
                quality_metrics=DataQualityMetrics(0, 0, 0, 0, 0),
                error_details=[str(e)]
            )
    
    async def get_schema(self) -> Dict[str, Any]:
        """Get ERP data schema"""
        return {
            "inventory": {
                "sku_id": {"type": "string", "required": True},
                "location": {"type": "string", "required": True},
                "on_hand_quantity": {"type": "int", "required": True},
                "available_quantity": {"type": "int", "required": True},
                "reserved_quantity": {"type": "int", "required": True},
                "reorder_point": {"type": "int", "required": False},
                "last_counted": {"type": "datetime", "required": False}
            },
            "financial": {
                "account_id": {"type": "string", "required": True},
                "account_name": {"type": "string", "required": True},
                "balance": {"type": "float", "required": True},
                "currency": {"type": "string", "required": True},
                "last_updated": {"type": "datetime", "required": True}
            },
            "vendors": {
                "vendor_id": {"type": "string", "required": True},
                "vendor_name": {"type": "string", "required": True},
                "contact_info": {"type": "object", "required": True},
                "payment_terms": {"type": "string", "required": True},
                "lead_time_days": {"type": "int", "required": True},
                "minimum_order_quantity": {"type": "int", "required": False}
            }
        }
    
    async def _fetch_inventory_data(self) -> List[Dict[str, Any]]:
        """Fetch inventory data from ERP"""
        
        # Generate mock inventory data
        inventory_data = []
        
        for i in range(100):  # 100 inventory records
            record = {
                "id": f"INV{i:06d}",
                "sku_id": f"SKU{i:04d}",
                "location": f"LOC{i%10:02d}",
                "on_hand_quantity": np.random.randint(0, 500),
                "available_quantity": np.random.randint(0, 400),
                "reserved_quantity": np.random.randint(0, 100),
                "reorder_point": np.random.randint(20, 100),
                "last_counted": (datetime.now() - timedelta(days=np.random.randint(1, 30))).isoformat(),
                "record_type": "inventory"
            }
            inventory_data.append(record)
        
        return inventory_data
    
    async def _fetch_financial_data(self) -> List[Dict[str, Any]]:
        """Fetch financial data from ERP"""
        
        # Generate mock financial data
        financial_data = []
        
        accounts = ["CASH", "INVENTORY", "ACCOUNTS_PAYABLE", "REVENUE", "COGS"]
        
        for i, account in enumerate(accounts):
            record = {
                "id": f"FIN{i:06d}",
                "account_id": f"ACC{i:04d}",
                "account_name": account,
                "balance": round(np.random.uniform(-100000, 1000000), 2),
                "currency": "USD",
                "last_updated": datetime.now().isoformat(),
                "record_type": "financial"
            }
            financial_data.append(record)
        
        return financial_data
    
    async def _fetch_vendor_data(self) -> List[Dict[str, Any]]:
        """Fetch vendor data from ERP"""
        
        # Generate mock vendor data
        vendor_data = []
        
        for i in range(20):  # 20 vendors
            record = {
                "id": f"VEN{i:06d}",
                "vendor_id": f"VND{i:03d}",
                "vendor_name": f"Vendor Company {i+1}",
                "contact_info": {
                    "email": f"contact@vendor{i+1}.com",
                    "phone": f"555-0{i:03d}"
                },
                "payment_terms": np.random.choice(["NET30", "NET45", "NET60", "COD"]),
                "lead_time_days": np.random.randint(7, 60),
                "minimum_order_quantity": np.random.randint(50, 1000),
                "record_type": "vendor"
            }
            vendor_data.append(record)
        
        return vendor_data
    
    def _validate_erp_data(self, record: Dict[str, Any]) -> Dict[str, Any]:
        """Validate ERP data record"""
        
        record_type = record.get("record_type", "unknown")
        
        if record_type == "inventory":
            if record["on_hand_quantity"] < 0:
                raise ValidationError("On hand quantity cannot be negative")
            if record["available_quantity"] > record["on_hand_quantity"]:
                raise ValidationError("Available quantity cannot exceed on hand quantity")
        
        elif record_type == "financial":
            if not record.get("currency"):
                raise ValidationError("Currency is required for financial records")
        
        elif record_type == "vendor":
            if record["lead_time_days"] <= 0:
                raise ValidationError("Lead time must be positive")
        
        return record
    
    def _assess_erp_data_quality(
        self, 
        records: List[Dict[str, Any]], 
        validation_errors: List[str]
    ) -> DataQualityMetrics:
        """Assess ERP data quality"""
        
        if not records:
            return DataQualityMetrics(0, 0, 0, 0, 0)
        
        # Simplified quality assessment
        completeness = 0.95  # ERP data is typically complete
        consistency = (len(records) - len(validation_errors)) / len(records) if records else 0
        accuracy = 0.92  # Based on business rules validation
        timeliness = 0.88  # ERP data is usually recent
        
        overall_score = (completeness + consistency + accuracy + timeliness) / 4
        
        return DataQualityMetrics(
            completeness_score=completeness,
            consistency_score=consistency,
            accuracy_score=accuracy,
            timeliness_score=timeliness,
            overall_score=overall_score,
            issues=validation_errors,
            recommendations=[]
        )

class POSConnector(DataConnector):
    """
    Point of Sale (POS) system connector.
    Handles sales transactions, customer data, and store performance metrics.
    """
    
    def __init__(self, config: Dict[str, Any]):
        super().__init__("POS", config)
        self.api_endpoint = config.get("api_endpoint", "")
        self.store_ids = config.get("store_ids", [])
        
    async def connect(self) -> bool:
        """Connect to POS system"""
        try:
            logger.info("Connecting to POS system")
            
            # Simulate connection
            await asyncio.sleep(0.1)
            self.is_connected = True
            
            logger.info(f"POS connector {self.connector_id} connected successfully")
            return True
            
        except Exception as e:
            logger.error(f"POS connection error: {e}")
            self.is_connected = False
            return False
    
    async def disconnect(self) -> None:
        """Disconnect from POS system"""
        self.is_connected = False
        logger.info(f"POS connector {self.connector_id} disconnected")
    
    async def test_connection(self) -> bool:
        """Test POS connection"""
        return self.is_connected
    
    async def sync_data(self, sync_params: Dict[str, Any]) -> DataSyncResult:
        """Sync sales and transaction data from POS"""
        start_time = datetime.now()
        
        try:
            if not self.is_connected:
                await self.connect()
            
            # Extract sync parameters
            date_range = sync_params.get("date_range", {"start": "2024-01-01", "end": datetime.now().strftime("%Y-%m-%d")})
            stores = sync_params.get("stores", self.store_ids)
            
            # Fetch sales data
            sales_data = await self._fetch_sales_data(date_range, stores)
            
            # Validate data
            validation_errors = []
            validated_records = []
            
            for record in sales_data:
                try:
                    validated_record = self._validate_pos_data(record)
                    validated_records.append(validated_record)
                except ValidationError as e:
                    validation_errors.append(f"Transaction {record.get('transaction_id', 'unknown')}: {e}")
            
            # Calculate metrics
            quality_metrics = self._assess_pos_data_quality(validated_records, validation_errors)
            sync_duration = (datetime.now() - start_time).total_seconds()
            
            result = DataSyncResult(
                success=True,
                records_processed=len(sales_data),
                records_created=len(validated_records),
                records_updated=0,  # POS data is typically append-only
                records_failed=len(validation_errors),
                sync_duration_seconds=sync_duration,
                quality_metrics=quality_metrics,
                error_details=validation_errors
            )
            
            self.last_sync_time = datetime.now()
            logger.info(f"POS sync completed: {len(validated_records)} transactions processed")
            
            return result
            
        except Exception as e:
            sync_duration = (datetime.now() - start_time).total_seconds()
            logger.error(f"POS sync failed: {e}")
            
            return DataSyncResult(
                success=False,
                records_processed=0,
                records_created=0,
                records_updated=0,
                records_failed=0,
                sync_duration_seconds=sync_duration,
                quality_metrics=DataQualityMetrics(0, 0, 0, 0, 0),
                error_details=[str(e)]
            )
    
    async def get_schema(self) -> Dict[str, Any]:
        """Get POS data schema"""
        return {
            "transactions": {
                "transaction_id": {"type": "string", "required": True},
                "store_id": {"type": "string", "required": True},
                "sku_id": {"type": "string", "required": True},
                "quantity": {"type": "int", "required": True},
                "unit_price": {"type": "float", "required": True},
                "total_price": {"type": "float", "required": True},
                "discount_amount": {"type": "float", "required": False},
                "tax_amount": {"type": "float", "required": False},
                "transaction_date": {"type": "datetime", "required": True},
                "customer_id": {"type": "string", "required": False},
                "payment_method": {"type": "string", "required": True}
            }
        }
    
    async def _fetch_sales_data(
        self, 
        date_range: Dict[str, str], 
        stores: List[str]
    ) -> List[Dict[str, Any]]:
        """Fetch sales transaction data"""
        
        # Generate mock sales data
        sales_data = []
        
        start_date = datetime.fromisoformat(date_range["start"])
        end_date = datetime.fromisoformat(date_range["end"])
        date_range_days = (end_date - start_date).days
        
        if not stores:
            stores = [f"store_{i:03d}" for i in range(10)]
        
        # Generate transactions
        for i in range(500):  # 500 transactions
            transaction_date = start_date + timedelta(days=np.random.randint(0, max(1, date_range_days)))
            store_id = np.random.choice(stores)
            
            record = {
                "transaction_id": f"TXN{i:08d}",
                "store_id": store_id,
                "sku_id": f"SKU{np.random.randint(1, 100):04d}",
                "quantity": np.random.randint(1, 5),
                "unit_price": round(np.random.uniform(10, 200), 2),
                "total_price": 0,  # Will be calculated
                "discount_amount": round(np.random.uniform(0, 20), 2) if np.random.random() < 0.3 else 0,
                "tax_amount": 0,  # Will be calculated
                "transaction_date": transaction_date.isoformat(),
                "customer_id": f"CUST{np.random.randint(1, 1000):06d}" if np.random.random() < 0.7 else None,
                "payment_method": np.random.choice(["CREDIT", "DEBIT", "CASH", "MOBILE"])
            }
            
            # Calculate totals
            subtotal = record["unit_price"] * record["quantity"] - record["discount_amount"]
            record["tax_amount"] = round(subtotal * 0.08, 2)  # 8% tax
            record["total_price"] = round(subtotal + record["tax_amount"], 2)
            
            sales_data.append(record)
        
        return sales_data
    
    def _validate_pos_data(self, record: Dict[str, Any]) -> Dict[str, Any]:
        """Validate POS transaction data"""
        
        if record["quantity"] <= 0:
            raise ValidationError("Quantity must be positive")
        
        if record["unit_price"] <= 0:
            raise ValidationError("Unit price must be positive")
        
        if record["total_price"] <= 0:
            raise ValidationError("Total price must be positive")
        
        # Check calculation consistency
        expected_subtotal = record["unit_price"] * record["quantity"] - record.get("discount_amount", 0)
        expected_total = expected_subtotal + record.get("tax_amount", 0)
        
        if abs(record["total_price"] - expected_total) > 0.01:  # Allow small rounding differences
            raise ValidationError(f"Total price calculation error: expected {expected_total}, got {record['total_price']}")
        
        return record
    
    def _assess_pos_data_quality(
        self, 
        records: List[Dict[str, Any]], 
        validation_errors: List[str]
    ) -> DataQualityMetrics:
        """Assess POS data quality"""
        
        if not records:
            return DataQualityMetrics(0, 0, 0, 0, 0)
        
        # POS data quality assessment
        completeness = 0.98  # POS data is typically very complete
        consistency = (len(records) - len(validation_errors)) / len(records) if records else 0
        accuracy = 0.96  # High accuracy due to automated capture
        timeliness = 0.99  # Real-time or near real-time data
        
        overall_score = (completeness + consistency + accuracy + timeliness) / 4
        
        return DataQualityMetrics(
            completeness_score=completeness,
            consistency_score=consistency,
            accuracy_score=accuracy,
            timeliness_score=timeliness,
            overall_score=overall_score,
            issues=validation_errors,
            recommendations=[]
        )

class DataIntegrationManager:
    """
    Manager for coordinating data integration across multiple systems.
    Handles connector lifecycle, data validation, and synchronization workflows.
    """
    
    def __init__(self):
        self.connectors: Dict[str, DataConnector] = {}
        self.sync_history: List[Dict[str, Any]] = []
        
    def register_connector(self, connector: DataConnector) -> None:
        """Register a data connector"""
        self.connectors[connector.connector_id] = connector
        logger.info(f"Registered connector: {connector.connector_id}")
    
    async def connect_all(self) -> Dict[str, bool]:
        """Connect all registered connectors"""
        results = {}
        
        for connector_id, connector in self.connectors.items():
            try:
                success = await connector.connect()
                results[connector_id] = success
            except Exception as e:
                logger.error(f"Failed to connect {connector_id}: {e}")
                results[connector_id] = False
        
        return results
    
    async def disconnect_all(self) -> None:
        """Disconnect all connectors"""
        for connector in self.connectors.values():
            try:
                await connector.disconnect()
            except Exception as e:
                logger.error(f"Error disconnecting {connector.connector_id}: {e}")
    
    async def sync_all_data(self, sync_params: Dict[str, Any]) -> Dict[str, DataSyncResult]:
        """Synchronize data from all connected systems"""
        results = {}
        
        for connector_id, connector in self.connectors.items():
            if not connector.is_connected:
                await connector.connect()
            
            if connector.is_connected:
                try:
                    connector_params = sync_params.get(connector_id, {})
                    sync_result = await connector.sync_data(connector_params)
                    results[connector_id] = sync_result
                    
                    # Store sync history
                    self.sync_history.append({
                        "connector_id": connector_id,
                        "sync_time": datetime.now().isoformat(),
                        "success": sync_result.success,
                        "records_processed": sync_result.records_processed
                    })
                    
                except Exception as e:
                    logger.error(f"Sync failed for {connector_id}: {e}")
                    results[connector_id] = DataSyncResult(
                        success=False,
                        records_processed=0,
                        records_created=0,
                        records_updated=0,
                        records_failed=0,
                        sync_duration_seconds=0,
                        quality_metrics=DataQualityMetrics(0, 0, 0, 0, 0),
                        error_details=[str(e)]
                    )
        
        return results
    
    def get_connector_status(self) -> Dict[str, Dict[str, Any]]:
        """Get status of all connectors"""
        status = {}
        
        for connector_id, connector in self.connectors.items():
            status[connector_id] = {
                "connected": connector.is_connected,
                "last_sync": connector.last_sync_time.isoformat() if connector.last_sync_time else None,
                "connector_type": type(connector).__name__
            }
        
        return status
    
    def get_overall_data_quality(self) -> Dict[str, float]:
        """Get overall data quality metrics across all systems"""
        
        recent_syncs = [
            entry for entry in self.sync_history 
            if datetime.fromisoformat(entry["sync_time"]) > datetime.now() - timedelta(hours=24)
        ]
        
        if not recent_syncs:
            return {"overall_quality": 0.0, "sync_success_rate": 0.0}
        
        success_rate = sum(1 for sync in recent_syncs if sync["success"]) / len(recent_syncs)
        
        return {
            "overall_quality": 0.85,  # Simplified - would calculate from actual quality metrics
            "sync_success_rate": success_rate,
            "total_recent_syncs": len(recent_syncs)
        }

# Global data integration manager instance
data_integration_manager = DataIntegrationManager()
