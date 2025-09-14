"""
Export and Integration Layer for retail planning data.
Handles CSV/Excel exports, ERP system integration, and external API connectivity.
"""

import asyncio
import csv
import json
import io
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Union, BinaryIO
from pathlib import Path
import tempfile

import pandas as pd
import numpy as np
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils.dataframe import dataframe_to_rows
import httpx

from loguru import logger

class DataExporter:
    """
    Comprehensive data export functionality.
    Supports CSV, Excel, and JSON formats with advanced formatting.
    """
    
    def __init__(self, output_directory: str = "/tmp/exports"):
        # self.output_directory = Path(output_directory)
        # self.output_directory.mkdir(exist_ok=True)
        self.output_directory = Path(tempfile.gettempdir()) / "exports"
        self.output_directory.mkdir(parents=True, exist_ok=True)
        
        # Export format configurations
        self.format_configs = {
            "csv": {"extension": ".csv", "mime_type": "text/csv"},
            "excel": {"extension": ".xlsx", "mime_type": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"},
            "json": {"extension": ".json", "mime_type": "application/json"}
        }
    
    async def export_assortment_plan(
        self,
        plan_data: Dict[str, Any],
        format_type: str = "excel",
        include_metadata: bool = True
    ) -> Dict[str, Any]:
        """Export assortment plan to specified format"""
        
        try:
            export_id = f"assortment_plan_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
            
            if format_type.lower() == "excel":
                return await self._export_assortment_to_excel(plan_data, export_id, include_metadata)
            elif format_type.lower() == "csv":
                return await self._export_assortment_to_csv(plan_data, export_id, include_metadata)
            elif format_type.lower() == "json":
                return await self._export_assortment_to_json(plan_data, export_id, include_metadata)
            else:
                raise ValueError(f"Unsupported format: {format_type}")
                
        except Exception as e:
            logger.error(f"Assortment export failed: {e}")
            return {
                "success": False,
                "error": str(e),
                "export_id": None,
                "file_path": None
            }
    
    async def _export_assortment_to_excel(
        self,
        plan_data: Dict[str, Any],
        export_id: str,
        include_metadata: bool
    ) -> Dict[str, Any]:
        """Export assortment plan to Excel with multiple sheets"""
        
        file_path = self.output_directory / f"{export_id}.xlsx"
        
        # Create workbook
        wb = Workbook()
        
        # Remove default sheet
        wb.remove(wb.active)
        
        # Create sheets
        await self._create_summary_sheet(wb, plan_data)
        await self._create_sku_allocation_sheet(wb, plan_data)
        await self._create_store_summary_sheet(wb, plan_data)
        await self._create_financial_sheet(wb, plan_data)
        
        if include_metadata:
            await self._create_metadata_sheet(wb, plan_data)
        
        # Save workbook
        wb.save(str(file_path))
        
        file_size = file_path.stat().st_size
        
        return {
            "success": True,
            "export_id": export_id,
            "file_path": str(file_path),
            "file_size_bytes": file_size,
            "format": "excel",
            "sheets_created": len(wb.sheetnames),
            "created_at": datetime.now().isoformat()
        }
    
    async def _create_summary_sheet(self, wb: Workbook, plan_data: Dict[str, Any]):
        """Create summary sheet for assortment plan"""
        
        ws = wb.create_sheet("Summary")
        
        # Header styling
        header_font = Font(bold=True, color="FFFFFF")
        header_fill = PatternFill(start_color="366092", end_color="366092", fill_type="solid")
        
        # Title
        ws['A1'] = "Assortment Plan Summary"
        ws['A1'].font = Font(bold=True, size=14)
        ws.merge_cells('A1:D1')
        
        # Basic information
        plan_info = plan_data.get("assortment_plan", {})
        
        row = 3
        summary_data = [
            ("Season", plan_info.get("season", "N/A")),
            ("Total SKUs", plan_info.get("total_skus", 0)),
            ("Budget Allocated", f"${plan_info.get('budget_allocated', 0):,.2f}"),
            ("Budget Utilization", f"{plan_info.get('budget_utilization', 0):.1%}"),
            ("Store Clusters", len(plan_info.get("store_clusters", []))),
            ("Planning Date", plan_info.get("season", "N/A"))
        ]
        
        for label, value in summary_data:
            ws[f'A{row}'] = label
            ws[f'B{row}'] = value
            ws[f'A{row}'].font = Font(bold=True)
            row += 1
        
        # Category breakdown
        ws[f'A{row + 1}'] = "Category Breakdown"
        ws[f'A{row + 1}'].font = Font(bold=True, size=12)
        
        ws[f'A{row + 3}'] = "Category"
        ws[f'B{row + 3}'] = "SKUs Planned"
        ws[f'C{row + 3}'] = "Seasonal Factor"
        
        # Apply header styling
        for col in ['A', 'B', 'C']:
            cell = ws[f'{col}{row + 3}']
            cell.font = header_font
            cell.fill = header_fill
            cell.alignment = Alignment(horizontal='center')
        
        categories = plan_info.get("categories", {})
        current_row = row + 4
        for category, details in categories.items():
            ws[f'A{current_row}'] = category
            ws[f'B{current_row}'] = details.get("skus_planned", 0)
            ws[f'C{current_row}'] = details.get("seasonal_factor", 1.0)
            current_row += 1
        
        # Auto-adjust column widths
        for column in ws.columns:
            max_length = 0
            column_letter = column[0].column_letter
            
            for cell in column:
                try:
                    if len(str(cell.value)) > max_length:
                        max_length = len(str(cell.value))
                except:
                    pass
            
            adjusted_width = min(max_length + 2, 50)
            ws.column_dimensions[column_letter].width = adjusted_width
    
    async def _create_sku_allocation_sheet(self, wb: Workbook, plan_data: Dict[str, Any]):
        """Create SKU allocation sheet"""
        
        ws = wb.create_sheet("SKU Allocations")
        
        # Extract allocation data
        allocations = []
        sku_assignments = plan_data.get("assortment_plan", {}).get("sku_assignments", [])
        
        for store_assignment in sku_assignments:
            store_id = store_assignment.get("store_id", "Unknown")
            for sku_alloc in store_assignment.get("allocated_skus", []):
                allocations.append({
                    "Store ID": store_id,
                    "SKU ID": sku_alloc.get("sku_id", ""),
                    "Quantity": sku_alloc.get("quantity", 0),
                    "Score": sku_alloc.get("score", 0.0)
                })
        
        if allocations:
            df = pd.DataFrame(allocations)
            
            # Write headers
            headers = list(df.columns)
            for idx, header in enumerate(headers, 1):
                cell = ws.cell(row=1, column=idx, value=header)
                cell.font = Font(bold=True, color="FFFFFF")
                cell.fill = PatternFill(start_color="366092", end_color="366092", fill_type="solid")
                cell.alignment = Alignment(horizontal='center')
            
            # Write data
            for r_idx, row in enumerate(df.itertuples(index=False), 2):
                for c_idx, value in enumerate(row, 1):
                    ws.cell(row=r_idx, column=c_idx, value=value)
            
            # Auto-adjust column widths
            for column in ws.columns:
                max_length = 0
                column_letter = column[0].column_letter
                
                for cell in column:
                    try:
                        if len(str(cell.value)) > max_length:
                            max_length = len(str(cell.value))
                    except:
                        pass
                
                adjusted_width = min(max_length + 2, 50)
                ws.column_dimensions[column_letter].width = adjusted_width
    
    async def _create_store_summary_sheet(self, wb: Workbook, plan_data: Dict[str, Any]):
        """Create store summary sheet"""
        
        ws = wb.create_sheet("Store Summary")
        
        # Extract store cluster data
        store_clusters = plan_data.get("assortment_plan", {}).get("store_clusters", [])
        
        if store_clusters:
            # Create DataFrame for store clusters
            cluster_data = []
            for cluster in store_clusters:
                cluster_data.append({
                    "Cluster ID": cluster.get("cluster_id", ""),
                    "Store Count": cluster.get("stores", 0),
                    "SKUs Planned": cluster.get("skus", 0),
                    "Description": cluster.get("description", "")
                })
            
            df = pd.DataFrame(cluster_data)
            
            # Write to worksheet
            for r in dataframe_to_rows(df, index=False, header=True):
                ws.append(r)
            
            # Style headers
            for cell in ws[1]:
                cell.font = Font(bold=True, color="FFFFFF")
                cell.fill = PatternFill(start_color="366092", end_color="366092", fill_type="solid")
                cell.alignment = Alignment(horizontal='center')
        else:
            ws['A1'] = "No store cluster data available"
    
    async def _create_financial_sheet(self, wb: Workbook, plan_data: Dict[str, Any]):
        """Create financial analysis sheet"""
        
        ws = wb.create_sheet("Financial Analysis")
        
        financial_data = plan_data.get("financial_projections", {})
        
        if financial_data:
            ws['A1'] = "Financial Analysis"
            ws['A1'].font = Font(bold=True, size=14)
            
            row = 3
            financial_items = [
                ("Total Cost", f"${financial_data.get('total_cost', 0):,.2f}"),
                ("Total Retail Value", f"${financial_data.get('total_retail_value', 0):,.2f}"),
                ("Projected Margin", f"{financial_data.get('projected_margin', 0):.1%}"),
                ("Budget Utilization", f"{financial_data.get('budget_utilization', 0):.1%}"),
                ("ROI Projection", f"{financial_data.get('roi_projection', 0):.1%}")
            ]
            
            for label, value in financial_items:
                ws[f'A{row}'] = label
                ws[f'B{row}'] = value
                ws[f'A{row}'].font = Font(bold=True)
                row += 1
        else:
            ws['A1'] = "No financial data available"
    
    async def _create_metadata_sheet(self, wb: Workbook, plan_data: Dict[str, Any]):
        """Create metadata sheet"""
        
        ws = wb.create_sheet("Metadata")
        
        ws['A1'] = "Plan Metadata"
        ws['A1'].font = Font(bold=True, size=14)
        
        ml_insights = plan_data.get("ml_insights", {})
        confidence_metrics = plan_data.get("confidence_metrics", {})
        
        row = 3
        metadata_items = [
            ("Clustering Algorithm", ml_insights.get("clustering_algorithm", "N/A")),
            ("Silhouette Score", f"{ml_insights.get('silhouette_score', 0):.3f}"),
            ("Demand Forecast Accuracy", f"{ml_insights.get('demand_forecast_accuracy', 0):.3f}"),
            ("Optimization Score", f"{ml_insights.get('optimization_score', 0):.3f}"),
            ("Overall Confidence", f"{confidence_metrics.get('overall_confidence', 0):.3f}"),
            ("Data Quality Score", f"{confidence_metrics.get('data_quality_score', 0):.3f}")
        ]
        
        for label, value in metadata_items:
            ws[f'A{row}'] = label
            ws[f'B{row}'] = value
            ws[f'A{row}'].font = Font(bold=True)
            row += 1
    
    async def _export_assortment_to_csv(
        self,
        plan_data: Dict[str, Any],
        export_id: str,
        include_metadata: bool
    ) -> Dict[str, Any]:
        """Export assortment plan to CSV format"""
        
        file_path = self.output_directory / f"{export_id}.csv"
        
        # Extract allocation data
        allocations = []
        sku_assignments = plan_data.get("assortment_plan", {}).get("sku_assignments", [])
        
        for store_assignment in sku_assignments:
            store_id = store_assignment.get("store_id", "Unknown")
            for sku_alloc in store_assignment.get("allocated_skus", []):
                allocation = {
                    "store_id": store_id,
                    "sku_id": sku_alloc.get("sku_id", ""),
                    "quantity": sku_alloc.get("quantity", 0),
                    "score": sku_alloc.get("score", 0.0)
                }
                
                if include_metadata:
                    allocation.update({
                        "season": plan_data.get("assortment_plan", {}).get("season", ""),
                        "budget_allocated": plan_data.get("assortment_plan", {}).get("budget_allocated", 0),
                        "confidence_score": plan_data.get("confidence_metrics", {}).get("overall_confidence", 0)
                    })
                
                allocations.append(allocation)
        
        # Write to CSV
        if allocations:
            df = pd.DataFrame(allocations)
            df.to_csv(str(file_path), index=False)
        else:
            # Create empty CSV with headers
            with open(file_path, 'w', newline='') as csvfile:
                writer = csv.writer(csvfile)
                writer.writerow(['store_id', 'sku_id', 'quantity', 'score'])
        
        file_size = file_path.stat().st_size
        
        return {
            "success": True,
            "export_id": export_id,
            "file_path": str(file_path),
            "file_size_bytes": file_size,
            "format": "csv",
            "record_count": len(allocations),
            "created_at": datetime.now().isoformat()
        }
    
    async def _export_assortment_to_json(
        self,
        plan_data: Dict[str, Any],
        export_id: str,
        include_metadata: bool
    ) -> Dict[str, Any]:
        """Export assortment plan to JSON format"""
        
        file_path = self.output_directory / f"{export_id}.json"
        
        # Prepare export data
        export_data = {
            "export_id": export_id,
            "export_timestamp": datetime.now().isoformat(),
            "assortment_plan": plan_data.get("assortment_plan", {})
        }
        
        if include_metadata:
            export_data.update({
                "ml_insights": plan_data.get("ml_insights", {}),
                "confidence_metrics": plan_data.get("confidence_metrics", {}),
                "financial_projections": plan_data.get("financial_projections", {}),
                "strategic_insights": plan_data.get("strategic_insights", [])
            })
        
        # Write to JSON file
        with open(file_path, 'w') as jsonfile:
            json.dump(export_data, jsonfile, indent=2, default=str)
        
        file_size = file_path.stat().st_size
        
        return {
            "success": True,
            "export_id": export_id,
            "file_path": str(file_path),
            "file_size_bytes": file_size,
            "format": "json",
            "created_at": datetime.now().isoformat()
        }
    
    async def export_purchase_orders(
        self,
        po_data: List[Dict[str, Any]],
        format_type: str = "excel"
    ) -> Dict[str, Any]:
        """Export purchase orders to specified format"""
        
        try:
            export_id = f"purchase_orders_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
            
            if format_type.lower() == "excel":
                return await self._export_pos_to_excel(po_data, export_id)
            elif format_type.lower() == "csv":
                return await self._export_pos_to_csv(po_data, export_id)
            else:
                raise ValueError(f"Unsupported format for PO export: {format_type}")
                
        except Exception as e:
            logger.error(f"Purchase order export failed: {e}")
            return {
                "success": False,
                "error": str(e),
                "export_id": None,
                "file_path": None
            }
    
    async def _export_pos_to_excel(self, po_data: List[Dict[str, Any]], export_id: str) -> Dict[str, Any]:
        """Export purchase orders to Excel"""
        
        file_path = self.output_directory / f"{export_id}.xlsx"
        
        # Convert PO data to DataFrame
        po_records = []
        for po in po_data:
            po_records.append({
                "PO ID": po.get("po_id", ""),
                "Vendor ID": po.get("vendor_id", ""),
                "SKU ID": po.get("sku_id", ""),
                "Quantity": po.get("quantity", 0),
                "Unit Cost": po.get("unit_cost", 0),
                "Total Cost": po.get("total_cost", 0),
                "Delivery Date": po.get("delivery_date", ""),
                "Payment Terms": po.get("payment_terms", ""),
                "Special Instructions": po.get("special_instructions", "")
            })
        
        if po_records:
            df = pd.DataFrame(po_records)
            
            # Create workbook and write data
            with pd.ExcelWriter(str(file_path), engine='openpyxl') as writer:
                df.to_excel(writer, sheet_name='Purchase Orders', index=False)
                
                # Style the worksheet
                worksheet = writer.sheets['Purchase Orders']
                
                # Style headers
                for cell in worksheet[1]:
                    cell.font = Font(bold=True, color="FFFFFF")
                    cell.fill = PatternFill(start_color="366092", end_color="366092", fill_type="solid")
                    cell.alignment = Alignment(horizontal='center')
        else:
            # Create empty workbook
            wb = Workbook()
            ws = wb.active
            ws.title = "Purchase Orders"
            ws.append(["PO ID", "Vendor ID", "SKU ID", "Quantity", "Unit Cost", "Total Cost", "Delivery Date", "Payment Terms"])
            wb.save(str(file_path))
        
        file_size = file_path.stat().st_size
        
        return {
            "success": True,
            "export_id": export_id,
            "file_path": str(file_path),
            "file_size_bytes": file_size,
            "format": "excel",
            "record_count": len(po_records),
            "created_at": datetime.now().isoformat()
        }
    
    async def _export_pos_to_csv(self, po_data: List[Dict[str, Any]], export_id: str) -> Dict[str, Any]:
        """Export purchase orders to CSV"""
        
        file_path = self.output_directory / f"{export_id}.csv"
        
        # Convert to DataFrame and save
        po_records = []
        for po in po_data:
            po_records.append({
                "po_id": po.get("po_id", ""),
                "vendor_id": po.get("vendor_id", ""),
                "sku_id": po.get("sku_id", ""),
                "quantity": po.get("quantity", 0),
                "unit_cost": po.get("unit_cost", 0),
                "total_cost": po.get("total_cost", 0),
                "delivery_date": po.get("delivery_date", ""),
                "payment_terms": po.get("payment_terms", ""),
                "special_instructions": po.get("special_instructions", "")
            })
        
        if po_records:
            df = pd.DataFrame(po_records)
            df.to_csv(str(file_path), index=False)
        else:
            # Create empty CSV with headers
            with open(file_path, 'w', newline='') as csvfile:
                writer = csv.writer(csvfile)
                writer.writerow(['po_id', 'vendor_id', 'sku_id', 'quantity', 'unit_cost', 'total_cost', 'delivery_date', 'payment_terms', 'special_instructions'])
        
        file_size = file_path.stat().st_size
        
        return {
            "success": True,
            "export_id": export_id,
            "file_path": str(file_path),
            "file_size_bytes": file_size,
            "format": "csv",
            "record_count": len(po_records),
            "created_at": datetime.now().isoformat()
        }

class ERPIntegrationClient:
    """
    ERP system integration client.
    Handles data publishing to external ERP systems.
    """
    
    def __init__(self, erp_config: Dict[str, Any]):
        self.base_url = erp_config.get("base_url", "")
        self.api_key = erp_config.get("api_key", "")
        self.system_type = erp_config.get("system_type", "generic")
        self.timeout = erp_config.get("timeout", 30)
        
        # Initialize HTTP client
        self.client = httpx.AsyncClient(
            base_url=self.base_url,
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json"
            },
            timeout=self.timeout
        )
    
    async def publish_assortment_plan(self, plan_data: Dict[str, Any]) -> Dict[str, Any]:
        """Publish assortment plan to ERP system"""
        
        try:
            # Transform data for ERP format
            erp_payload = await self._transform_assortment_for_erp(plan_data)
            
            # Send to ERP
            if self.system_type == "sap":
                endpoint = "/api/merchandise/assortment"
            elif self.system_type == "oracle":
                endpoint = "/api/retail/planning/assortment"
            else:
                endpoint = "/api/assortment_plans"
            
            response = await self.client.post(endpoint, json=erp_payload)
            response.raise_for_status()
            
            result = response.json()
            
            return {
                "success": True,
                "erp_transaction_id": result.get("transaction_id", ""),
                "status": result.get("status", "submitted"),
                "message": "Assortment plan published to ERP successfully",
                "published_at": datetime.now().isoformat()
            }
            
        except httpx.HTTPStatusError as e:
            logger.error(f"ERP publishing failed with status {e.response.status_code}: {e.response.text}")
            return {
                "success": False,
                "error": f"HTTP {e.response.status_code}: {e.response.text}",
                "published_at": datetime.now().isoformat()
            }
        except Exception as e:
            logger.error(f"ERP publishing failed: {e}")
            return {
                "success": False,
                "error": str(e),
                "published_at": datetime.now().isoformat()
            }
    
    async def publish_purchase_orders(self, po_data: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Publish purchase orders to ERP system"""
        
        try:
            # Transform PO data for ERP
            erp_payload = await self._transform_pos_for_erp(po_data)
            
            # Send to ERP
            endpoint = "/api/purchasing/purchase_orders" if self.system_type == "generic" else "/api/po/bulk_create"
            
            response = await self.client.post(endpoint, json=erp_payload)
            response.raise_for_status()
            
            result = response.json()
            
            return {
                "success": True,
                "erp_transaction_id": result.get("transaction_id", ""),
                "pos_created": result.get("created_count", len(po_data)),
                "message": "Purchase orders published to ERP successfully",
                "published_at": datetime.now().isoformat()
            }
            
        except Exception as e:
            logger.error(f"PO publishing to ERP failed: {e}")
            return {
                "success": False,
                "error": str(e),
                "published_at": datetime.now().isoformat()
            }
    
    async def _transform_assortment_for_erp(self, plan_data: Dict[str, Any]) -> Dict[str, Any]:
        """Transform assortment plan data for ERP consumption"""
        
        assortment_plan = plan_data.get("assortment_plan", {})
        
        # Basic ERP format transformation
        erp_format = {
            "plan_identifier": f"AURA_{datetime.now().strftime('%Y%m%d_%H%M%S')}",
            "season": assortment_plan.get("season", ""),
            "planning_date": assortment_plan.get("planning_date", ""),
            "total_budget": assortment_plan.get("budget_allocated", 0),
            "categories": assortment_plan.get("categories", []),
            "store_allocations": []
        }
        
        # Transform store assignments
        for assignment in assortment_plan.get("sku_assignments", []):
            store_allocation = {
                "store_id": assignment.get("store_id", ""),
                "items": []
            }
            
            for sku_alloc in assignment.get("allocated_skus", []):
                item = {
                    "sku_id": sku_alloc.get("sku_id", ""),
                    "planned_quantity": sku_alloc.get("quantity", 0),
                    "confidence_score": sku_alloc.get("score", 0.0)
                }
                store_allocation["items"].append(item)
            
            erp_format["store_allocations"].append(store_allocation)
        
        # Add metadata if available
        if "ml_insights" in plan_data:
            erp_format["ai_metadata"] = {
                "clustering_algorithm": plan_data["ml_insights"].get("clustering_algorithm", ""),
                "optimization_score": plan_data["ml_insights"].get("optimization_score", 0.0),
                "confidence_level": plan_data.get("confidence_metrics", {}).get("overall_confidence", 0.0)
            }
        
        return erp_format
    
    async def _transform_pos_for_erp(self, po_data: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Transform purchase order data for ERP consumption"""
        
        erp_format = {
            "batch_identifier": f"AURA_PO_{datetime.now().strftime('%Y%m%d_%H%M%S')}",
            "purchase_orders": []
        }
        
        for po in po_data:
            erp_po = {
                "po_number": po.get("po_id", ""),
                "vendor_code": po.get("vendor_id", ""),
                "po_date": datetime.now().strftime("%Y-%m-%d"),
                "delivery_date": po.get("delivery_date", ""),
                "payment_terms": po.get("payment_terms", ""),
                "line_items": [{
                    "sku_code": po.get("sku_id", ""),
                    "quantity": po.get("quantity", 0),
                    "unit_price": po.get("unit_cost", 0),
                    "line_total": po.get("total_cost", 0)
                }],
                "special_instructions": po.get("special_instructions", ""),
                "total_amount": po.get("total_cost", 0)
            }
            
            erp_format["purchase_orders"].append(erp_po)
        
        return erp_format
    
    async def check_erp_status(self, transaction_id: str) -> Dict[str, Any]:
        """Check status of ERP transaction"""
        
        try:
            response = await self.client.get(f"/api/transactions/{transaction_id}/status")
            response.raise_for_status()
            
            result = response.json()
            
            return {
                "success": True,
                "transaction_id": transaction_id,
                "status": result.get("status", "unknown"),
                "details": result.get("details", {}),
                "checked_at": datetime.now().isoformat()
            }
            
        except Exception as e:
            logger.error(f"ERP status check failed: {e}")
            return {
                "success": False,
                "error": str(e),
                "checked_at": datetime.now().isoformat()
            }
    
    async def close(self):
        """Close the HTTP client"""
        await self.client.aclose()

class IntegrationManager:
    """
    Main integration manager that coordinates exports and ERP publishing.
    """
    
    def __init__(self):
        self.exporter = DataExporter()
        self.erp_clients: Dict[str, ERPIntegrationClient] = {}
    
    def add_erp_client(self, client_name: str, config: Dict[str, Any]):
        """Add ERP integration client"""
        client = ERPIntegrationClient(config)
        self.erp_clients[client_name] = client
        logger.info(f"Added ERP client: {client_name}")
    
    async def export_and_publish(
        self,
        data: Dict[str, Any],
        data_type: str,
        export_format: str = "excel",
        publish_to_erp: bool = False,
        erp_client_name: Optional[str] = None
    ) -> Dict[str, Any]:
        """Export data and optionally publish to ERP"""
        
        result = {
            "export_result": None,
            "erp_result": None,
            "overall_success": False
        }
        
        try:
            # Export data
            if data_type == "assortment_plan":
                export_result = await self.exporter.export_assortment_plan(
                    data, export_format, include_metadata=True
                )
            elif data_type == "purchase_orders":
                export_result = await self.exporter.export_purchase_orders(
                    data, export_format
                )
            else:
                raise ValueError(f"Unsupported data type: {data_type}")
            
            result["export_result"] = export_result
            
            # Publish to ERP if requested
            if publish_to_erp and erp_client_name and erp_client_name in self.erp_clients:
                erp_client = self.erp_clients[erp_client_name]
                
                if data_type == "assortment_plan":
                    erp_result = await erp_client.publish_assortment_plan(data)
                elif data_type == "purchase_orders":
                    erp_result = await erp_client.publish_purchase_orders(data)
                else:
                    erp_result = {"success": False, "error": f"Unsupported data type for ERP: {data_type}"}
                
                result["erp_result"] = erp_result
            
            # Determine overall success
            export_success = export_result.get("success", False)
            erp_success = result["erp_result"].get("success", True) if result["erp_result"] else True
            
            result["overall_success"] = export_success and erp_success
            
            return result
            
        except Exception as e:
            logger.error(f"Export and publish failed: {e}")
            result["error"] = str(e)
            return result
    
    async def cleanup_old_exports(self, days_old: int = 7):
        """Clean up old export files"""
        
        cutoff_date = datetime.now() - timedelta(days=days_old)
        
        cleaned_count = 0
        for file_path in self.exporter.output_directory.iterdir():
            if file_path.is_file():
                file_mtime = datetime.fromtimestamp(file_path.stat().st_mtime)
                if file_mtime < cutoff_date:
                    file_path.unlink()
                    cleaned_count += 1
        
        logger.info(f"Cleaned up {cleaned_count} old export files")
        return cleaned_count

# Global integration manager instance
integration_manager = IntegrationManager()
