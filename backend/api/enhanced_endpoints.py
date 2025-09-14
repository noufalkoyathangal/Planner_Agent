"""
Enhanced FastAPI endpoints for complete retail planning functionality.
Provides comprehensive REST API for all retail planning operations.
"""

from datetime import datetime, date
from typing import Any, Dict, List, Optional, Union
from uuid import UUID
import asyncio

from fastapi import APIRouter, HTTPException, Depends, Query, BackgroundTasks, File, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from loguru import logger

# Import our enhanced components
from backend.agents.seed_planner_agent import enhanced_seed_planner_agent
from backend.agents.buy_plan_agent import buy_plan_agent
from backend.agents.pre_allocation_agent import pre_allocation_agent
from backend.core.data_integration import data_integration_manager, PLMConnector, ERPConnector, POSConnector
from backend.core.business_workflows import workflow_engine, WorkflowStatus, UserRole
from backend.core.export_integration import integration_manager
from backend.models.retail_schemas import *

# Create API router
router = APIRouter(prefix="/api/v1", tags=["retail_planning"])

# Request/Response Models
class SeedPlanRequest(BaseModel):
    """Request model for seed plan generation"""
    season: str = Field(..., description="Season for planning")
    categories: List[str] = Field(..., min_items=1, description="Product categories")
    budget: float = Field(..., gt=0, description="Planning budget")
    constraints: Dict[str, Any] = Field(default_factory=dict, description="Planning constraints")
    clustering_algorithm: str = Field("kmeans", description="Store clustering algorithm")
    n_clusters: Optional[int] = Field(None, description="Number of clusters (optional)")
    
class BuyPlanRequest(BaseModel):
    """Request model for buy plan generation"""
    assortment_plan: Dict[str, Any] = Field(..., description="Source assortment plan")
    constraints: Dict[str, Any] = Field(default_factory=dict, description="Purchasing constraints")
    vendor_preferences: Dict[str, Any] = Field(default_factory=dict, description="Vendor preferences")
    
class AllocationRequest(BaseModel):
    """Request model for allocation planning"""
    purchase_orders: List[Dict[str, Any]] = Field(..., description="Purchase orders to allocate")
    store_data: Dict[str, Any] = Field(default_factory=dict, description="Store information")
    launch_calendar: Dict[str, Any] = Field(default_factory=dict, description="Launch schedule")
    constraints: Dict[str, Any] = Field(default_factory=dict, description="Allocation constraints")
    
class WorkflowRequest(BaseModel):
    """Request model for workflow operations"""
    workflow_type: str = Field(..., description="Type of workflow")
    data: Dict[str, Any] = Field(..., description="Workflow data")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Additional metadata")

class ExportRequest(BaseModel):
    """Request model for data export"""
    data_type: str = Field(..., description="Type of data to export")
    format: str = Field("excel", description="Export format (csv, excel, json)")
    include_metadata: bool = Field(True, description="Include metadata in export")
    publish_to_erp: bool = Field(False, description="Publish to ERP system")
    erp_client: Optional[str] = Field(None, description="ERP client name")

# Planning Endpoints

@router.post("/planning/seed-plan", response_model=Dict[str, Any])
async def create_seed_plan(
    request: SeedPlanRequest,
    user_id: str = Query(..., description="User ID"),
    background_tasks: BackgroundTasks = BackgroundTasks()
) -> Dict[str, Any]:
    """
    Generate comprehensive seed assortment plan using ML algorithms.
    
    This endpoint creates a complete assortment plan with:
    - ML-driven store clustering
    - Demand forecasting
    - SKU optimization
    - Financial projections
    - Business constraint validation
    """
    try:
        # Prepare task input for enhanced seed planner
        task_input = {
            "season": request.season,
            "categories": request.categories,
            "budget": request.budget,
            "constraints": {
                **request.constraints,
                "clustering_algorithm": request.clustering_algorithm,
                "n_clusters": request.n_clusters,
                "user_id": user_id
            }
        }
        
        # Execute seed planning
        result = await enhanced_seed_planner_agent.execute_task(
            task_id=f"seed_plan_{datetime.now().strftime('%Y%m%d_%H%M%S')}",
            task_input=task_input
        )
        
        if result.get("success", True):
            # Create workflow for approval process
            workflow_id = await workflow_engine.create_workflow(
                workflow_type="assortment_plan",
                creator_id=user_id,
                data=result,
                metadata={"source": "seed_planner_agent"}
            )
            
            result["workflow_id"] = workflow_id
            result["status"] = "draft"
            result["created_by"] = user_id
            
            logger.info(f"Seed plan created successfully: {result.get('assortment_plan', {}).get('total_skus', 0)} SKUs")
        
        return result
        
    except Exception as e:
        logger.error(f"Seed plan creation failed: {e}")
        raise HTTPException(status_code=500, detail=f"Seed plan creation failed: {str(e)}")

@router.post("/planning/buy-plan", response_model=Dict[str, Any])
async def create_buy_plan(
    request: BuyPlanRequest,
    user_id: str = Query(..., description="User ID")
) -> Dict[str, Any]:
    """
    Generate comprehensive buy plan and purchase orders.
    
    Creates optimized purchase orders with:
    - Vendor allocation optimization
    - MOQ and pack size optimization
    - Financial impact analysis
    - Logistics planning
    """
    try:
        task_input = {
            "assortment_plan": request.assortment_plan,
            "constraints": {**request.constraints, "user_id": user_id},
            "vendor_preferences": request.vendor_preferences
        }
        
        result = await buy_plan_agent.execute_task(
            task_id=f"buy_plan_{datetime.now().strftime('%Y%m%d_%H%M%S')}",
            task_input=task_input
        )
        
        if result.get("success", True):
            # Create workflow for approval
            workflow_id = await workflow_engine.create_workflow(
                workflow_type="buy_plan",
                creator_id=user_id,
                data=result,
                metadata={"source": "buy_plan_agent"}
            )
            
            result["workflow_id"] = workflow_id
            result["status"] = "draft"
            
            logger.info(f"Buy plan created: {result.get('buy_plan', {}).get('total_pos', 0)} purchase orders")
        
        return result
        
    except Exception as e:
        logger.error(f"Buy plan creation failed: {e}")
        raise HTTPException(status_code=500, detail=f"Buy plan creation failed: {str(e)}")

@router.post("/planning/allocation", response_model=Dict[str, Any])
async def create_allocation_plan(
    request: AllocationRequest,
    user_id: str = Query(..., description="User ID")
) -> Dict[str, Any]:
    """
    Generate store allocation plan with multi-objective optimization.
    
    Creates optimal allocations with:
    - Multi-strategy optimization
    - Wave-based scheduling
    - Transfer recommendations
    - Performance metrics
    """
    try:
        task_input = {
            "purchase_orders": request.purchase_orders,
            "store_data": request.store_data,
            "launch_calendar": request.launch_calendar,
            "constraints": {**request.constraints, "user_id": user_id}
        }
        
        result = await pre_allocation_agent.execute_task(
            task_id=f"allocation_{datetime.now().strftime('%Y%m%d_%H%M%S')}",
            task_input=task_input
        )
        
        if result.get("success", True):
            # Create workflow for approval
            workflow_id = await workflow_engine.create_workflow(
                workflow_type="allocation_plan",
                creator_id=user_id,
                data=result,
                metadata={"source": "pre_allocation_agent"}
            )
            
            result["workflow_id"] = workflow_id
            result["status"] = "draft"
            
            logger.info(f"Allocation plan created: {len(result.get('store_allocations', []))} allocations")
        
        return result
        
    except Exception as e:
        logger.error(f"Allocation planning failed: {e}")
        raise HTTPException(status_code=500, detail=f"Allocation planning failed: {str(e)}")

# Workflow Management Endpoints

@router.post("/workflows", response_model=Dict[str, str])
async def create_workflow(
    request: WorkflowRequest,
    user_id: str = Query(..., description="User ID")
) -> Dict[str, str]:
    """Create a new workflow instance"""
    
    try:
        workflow_id = await workflow_engine.create_workflow(
            workflow_type=request.workflow_type,
            creator_id=user_id,
            data=request.data,
            metadata=request.metadata
        )
        
        return {
            "workflow_id": workflow_id,
            "status": "created",
            "message": f"Workflow {workflow_id} created successfully"
        }
        
    except Exception as e:
        logger.error(f"Workflow creation failed: {e}")
        raise HTTPException(status_code=500, detail=f"Workflow creation failed: {str(e)}")

@router.get("/workflows/{workflow_id}", response_model=Dict[str, Any])
async def get_workflow(workflow_id: str) -> Dict[str, Any]:
    """Get workflow details by ID"""
    
    workflow = workflow_engine.get_workflow(workflow_id)
    if not workflow:
        raise HTTPException(status_code=404, detail="Workflow not found")
    
    # Convert workflow to dictionary
    workflow_data = {
        "workflow_id": workflow.workflow_id,
        "workflow_type": workflow.workflow_type,
        "creator_id": workflow.creator_id,
        "created_at": workflow.created_at.isoformat(),
        "status": workflow.status.value,
        "data": workflow.data,
        "metadata": workflow.metadata,
        "versions": [
            {
                "version_id": v.version_id,
                "version_number": v.version_number,
                "created_by": v.created_by,
                "created_at": v.created_at.isoformat(),
                "changes_summary": v.changes_summary
            } for v in workflow.versions
        ],
        "comments": [
            {
                "comment_id": c.comment_id,
                "user_id": c.user_id,
                "user_name": c.user_name,
                "content": c.content,
                "timestamp": c.timestamp.isoformat()
            } for c in workflow.comments
        ],
        "approvals": [
            {
                "approver_id": a.approver_id,
                "approved_at": a.approved_at.isoformat(),
                "comments": a.comments
            } for a in workflow.approvals
        ]
    }
    
    return workflow_data

@router.put("/workflows/{workflow_id}", response_model=Dict[str, Any])
async def update_workflow(
    workflow_id: str,
    data_updates: Dict[str, Any],
    changes_summary: str = Query(..., description="Summary of changes"),
    user_id: str = Query(..., description="User ID")
) -> Dict[str, Any]:
    """Update workflow data"""
    
    success = await workflow_engine.update_workflow(
        workflow_id=workflow_id,
        user_id=user_id,
        data_updates=data_updates,
        changes_summary=changes_summary
    )
    
    if not success:
        raise HTTPException(status_code=400, detail="Failed to update workflow")
    
    return {"success": True, "message": "Workflow updated successfully"}

@router.post("/workflows/{workflow_id}/submit", response_model=Dict[str, Any])
async def submit_workflow(
    workflow_id: str,
    user_id: str = Query(..., description="User ID")
) -> Dict[str, Any]:
    """Submit workflow for review"""
    
    success = await workflow_engine.submit_for_review(workflow_id, user_id)
    
    if not success:
        raise HTTPException(status_code=400, detail="Failed to submit workflow for review")
    
    return {"success": True, "message": "Workflow submitted for review"}

@router.post("/workflows/{workflow_id}/approve", response_model=Dict[str, Any])
async def approve_workflow(
    workflow_id: str,
    user_id: str = Query(..., description="Approver user ID"),
    comments: Optional[str] = Query(None, description="Approval comments")
) -> Dict[str, Any]:
    """Approve workflow"""
    
    success = await workflow_engine.approve_workflow(workflow_id, user_id, comments)
    
    if not success:
        raise HTTPException(status_code=400, detail="Failed to approve workflow")
    
    return {"success": True, "message": "Workflow approved successfully"}

@router.post("/workflows/{workflow_id}/reject", response_model=Dict[str, Any])
async def reject_workflow(
    workflow_id: str,
    user_id: str = Query(..., description="Rejector user ID"),
    reason: str = Query(..., description="Rejection reason")
) -> Dict[str, Any]:
    """Reject workflow"""
    
    success = await workflow_engine.reject_workflow(workflow_id, user_id, reason)
    
    if not success:
        raise HTTPException(status_code=400, detail="Failed to reject workflow")
    
    return {"success": True, "message": "Workflow rejected"}

@router.post("/workflows/{workflow_id}/publish", response_model=Dict[str, Any])
async def publish_workflow(
    workflow_id: str,
    user_id: str = Query(..., description="Publisher user ID")
) -> Dict[str, Any]:
    """Publish approved workflow"""
    
    success = await workflow_engine.publish_workflow(workflow_id, user_id)
    
    if not success:
        raise HTTPException(status_code=400, detail="Failed to publish workflow")
    
    return {"success": True, "message": "Workflow published successfully"}

@router.post("/workflows/{workflow_id}/comments", response_model=Dict[str, str])
async def add_workflow_comment(
    workflow_id: str,
    content: str = Query(..., description="Comment content"),
    user_id: str = Query(..., description="User ID"),
    parent_comment_id: Optional[str] = Query(None, description="Parent comment ID for replies")
) -> Dict[str, str]:
    """Add comment to workflow"""
    
    comment_id = await workflow_engine.add_comment(workflow_id, user_id, content, parent_comment_id)
    
    if not comment_id:
        raise HTTPException(status_code=400, detail="Failed to add comment")
    
    return {"comment_id": comment_id, "message": "Comment added successfully"}

@router.get("/workflows/{workflow_id}/history", response_model=List[Dict[str, Any]])
async def get_workflow_history(workflow_id: str) -> List[Dict[str, Any]]:
    """Get workflow action history"""
    
    history = workflow_engine.get_workflow_history(workflow_id)
    
    return [
        {
            "action_id": action.action_id,
            "user_id": action.user_id,
            "user_name": action.user_name,
            "action_type": action.action_type.value,
            "timestamp": action.timestamp.isoformat(),
            "description": action.description,
            "previous_status": action.previous_status.value if action.previous_status else None,
            "new_status": action.new_status.value if action.new_status else None,
            "metadata": action.metadata
        } for action in history
    ]

@router.get("/users/{user_id}/workflows", response_model=List[Dict[str, Any]])
async def get_user_workflows(
    user_id: str,
    status_filter: Optional[List[WorkflowStatus]] = Query(None, description="Filter by status")
) -> List[Dict[str, Any]]:
    """Get workflows for a specific user"""
    
    workflows = workflow_engine.get_user_workflows(user_id, status_filter)
    
    return [
        {
            "workflow_id": wf.workflow_id,
            "workflow_type": wf.workflow_type,
            "created_at": wf.created_at.isoformat(),
            "status": wf.status.value,
            "creator_id": wf.creator_id
        } for wf in workflows
    ]

@router.get("/users/{user_id}/pending-approvals", response_model=List[Dict[str, Any]])
async def get_pending_approvals(user_id: str) -> List[Dict[str, Any]]:
    """Get workflows pending approval by user"""
    
    pending = workflow_engine.get_pending_approvals(user_id)
    
    return [
        {
            "workflow_id": wf.workflow_id,
            "workflow_type": wf.workflow_type,
            "creator_id": wf.creator_id,
            "created_at": wf.created_at.isoformat(),
            "status": wf.status.value,
            "required_approvers": len(wf.required_approvers),
            "current_approvals": len(wf.approvals)
        } for wf in pending
    ]

# Data Integration Endpoints

@router.post("/data/sync", response_model=Dict[str, Any])
async def sync_data_sources(
    sync_params: Dict[str, Any] = {},
    background_tasks: BackgroundTasks = BackgroundTasks()
) -> Dict[str, Any]:
    """Synchronize data from all connected sources"""
    
    try:
        # Add to background tasks for async processing
        background_tasks.add_task(
            _sync_data_background,
            sync_params
        )
        
        return {
            "success": True,
            "message": "Data sync initiated",
            "sync_id": f"sync_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        }
        
    except Exception as e:
        logger.error(f"Data sync initiation failed: {e}")
        raise HTTPException(status_code=500, detail=f"Data sync failed: {str(e)}")

async def _sync_data_background(sync_params: Dict[str, Any]):
    """Background task for data synchronization"""
    
    try:
        results = await data_integration_manager.sync_all_data(sync_params)
        
        # Log results
        for connector_id, result in results.items():
            if result.success:
                logger.info(f"{connector_id} sync completed: {result.records_processed} records")
            else:
                logger.error(f"{connector_id} sync failed: {result.error_details}")
        
    except Exception as e:
        logger.error(f"Background data sync failed: {e}")

@router.get("/data/connectors/status", response_model=Dict[str, Any])
async def get_connector_status() -> Dict[str, Any]:
    """Get status of all data connectors"""
    
    return data_integration_manager.get_connector_status()

@router.get("/data/quality", response_model=Dict[str, Any])
async def get_data_quality_metrics() -> Dict[str, Any]:
    """Get overall data quality metrics"""
    
    return data_integration_manager.get_overall_data_quality()

# Export and Integration Endpoints

@router.post("/export", response_model=Dict[str, Any])
async def export_data(
    export_request: ExportRequest,
    data: Dict[str, Any],
    background_tasks: BackgroundTasks = BackgroundTasks()
) -> Dict[str, Any]:
    """Export data to various formats and optionally publish to ERP"""
    
    try:
        result = await integration_manager.export_and_publish(
            data=data,
            data_type=export_request.data_type,
            export_format=export_request.format,
            publish_to_erp=export_request.publish_to_erp,
            erp_client_name=export_request.erp_client
        )
        
        return {
            "success": result["overall_success"],
            "export_result": result["export_result"],
            "erp_result": result["erp_result"],
            "message": "Export completed successfully" if result["overall_success"] else "Export completed with issues"
        }
        
    except Exception as e:
        logger.error(f"Data export failed: {e}")
        raise HTTPException(status_code=500, detail=f"Export failed: {str(e)}")

@router.get("/export/{export_id}/download")
async def download_export(export_id: str):
    """Download exported file"""
    
    try:
        # Find the export file
        export_path = integration_manager.exporter.output_directory / f"{export_id}.xlsx"
        
        if not export_path.exists():
            # Try other formats
            for ext in ['.csv', '.json']:
                export_path = integration_manager.exporter.output_directory / f"{export_id}{ext}"
                if export_path.exists():
                    break
        
        if not export_path.exists():
            raise HTTPException(status_code=404, detail="Export file not found")
        
        # Determine media type
        if export_path.suffix == '.xlsx':
            media_type = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        elif export_path.suffix == '.csv':
            media_type = 'text/csv'
        elif export_path.suffix == '.json':
            media_type = 'application/json'
        else:
            media_type = 'application/octet-stream'
        
        return FileResponse(
            path=str(export_path),
            media_type=media_type,
            filename=export_path.name
        )
        
    except Exception as e:
        logger.error(f"File download failed: {e}")
        raise HTTPException(status_code=500, detail=f"Download failed: {str(e)}")

# Health and Status Endpoints

@router.get("/health", response_model=Dict[str, Any])
async def health_check() -> Dict[str, Any]:
    """Comprehensive health check"""
    
    health_status = {
        "status": "healthy",
        "timestamp": datetime.now().isoformat(),
        "services": {},
        "overall_healthy": True
    }
    
    try:
        # Check agents
        agent_healths = {
            "seed_planner": await enhanced_seed_planner_agent.health_check(),
            "buy_planner": await buy_plan_agent.health_check(),
            "pre_allocator": await pre_allocation_agent.health_check()
        }
        
        health_status["services"]["agents"] = agent_healths
        
        # Check data connectors
        connector_status = data_integration_manager.get_connector_status()
        health_status["services"]["data_connectors"] = connector_status
        
        # Check workflow engine
        health_status["services"]["workflow_engine"] = {
            "active_workflows": len(workflow_engine.workflows),
            "registered_users": len(workflow_engine.users)
        }
        
        # Determine overall health
        agent_healthy = all(agent_healths.values())
        connectors_healthy = all(
            status["connected"] for status in connector_status.values()
        ) if connector_status else True
        
        health_status["overall_healthy"] = agent_healthy and connectors_healthy
        
        if not health_status["overall_healthy"]:
            health_status["status"] = "degraded"
        
        return health_status
        
    except Exception as e:
        logger.error(f"Health check failed: {e}")
        return {
            "status": "unhealthy",
            "timestamp": datetime.now().isoformat(),
            "error": str(e),
            "overall_healthy": False
        }

@router.get("/metrics", response_model=Dict[str, Any])
async def get_system_metrics() -> Dict[str, Any]:
    """Get system performance metrics"""
    
    try:
        return {
            "workflows": {
                "total": len(workflow_engine.workflows),
                "by_status": {
                    status.value: len([
                        wf for wf in workflow_engine.workflows.values() 
                        if wf.status == status
                    ]) for status in WorkflowStatus
                }
            },
            "actions": {
                "total": len(workflow_engine.actions_history),
                "recent_24h": len([
                    action for action in workflow_engine.actions_history
                    if (datetime.now() - action.timestamp).days < 1
                ])
            },
            "data_quality": data_integration_manager.get_overall_data_quality(),
            "timestamp": datetime.now().isoformat()
        }
        
    except Exception as e:
        logger.error(f"Metrics collection failed: {e}")
        raise HTTPException(status_code=500, detail=f"Metrics collection failed: {str(e)}")

# File Upload Endpoints

@router.post("/upload/data", response_model=Dict[str, Any])
async def upload_data_file(
    file: UploadFile = File(...),
    data_type: str = Query(..., description="Type of data being uploaded"),
    background_tasks: BackgroundTasks = BackgroundTasks()
) -> Dict[str, Any]:
    """Upload and process data files"""
    
    try:
        # Validate file type
        allowed_types = ['text/csv', 'application/json', 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet']
        if file.content_type not in allowed_types:
            raise HTTPException(status_code=400, detail="Unsupported file type")
        
        # Process file in background
        background_tasks.add_task(
            _process_uploaded_file,
            file, data_type
        )
        
        return {
            "success": True,
            "message": "File upload initiated",
            "file_name": file.filename,
            "content_type": file.content_type,
            "upload_id": f"upload_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        }
        
    except Exception as e:
        logger.error(f"File upload failed: {e}")
        raise HTTPException(status_code=500, detail=f"Upload failed: {str(e)}")

async def _process_uploaded_file(file: UploadFile, data_type: str):
    """Background task for processing uploaded files"""
    
    try:
        # Read file content
        content = await file.read()
        
        # Process based on data type
        if data_type == "sku_master":
            # Process SKU master data
            logger.info(f"Processing SKU master file: {file.filename}")
            # Implementation would parse and validate SKU data
            
        elif data_type == "store_master":
            # Process store master data
            logger.info(f"Processing store master file: {file.filename}")
            # Implementation would parse and validate store data
            
        # Log completion
        logger.info(f"File processing completed: {file.filename}")
        
    except Exception as e:
        logger.error(f"File processing failed: {e}")
