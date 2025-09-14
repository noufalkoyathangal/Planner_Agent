from fastapi import FastAPI, Depends
from fastapi.middleware.cors import CORSMiddleware
import asyncio

# Import existing components
from backend.api.routes import router as existing_router

# Import new enhanced components
from backend.api.enhanced_endpoints import router as enhanced_router
from backend.core.data_integration import (
    data_integration_manager, 
    PLMConnector, 
    ERPConnector, 
    POSConnector
)
# from backend.core.business_workflows import workflow_engine, initialize_demo_users
from backend.core.export_integration import integration_manager
from backend.configs import config

app = FastAPI(
    title="AURA - AI Unified Retail Agents",
    description="Complete retail planning system with ML-driven agents",
    version="2.0.0"
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
# app.include_router(existing_router)
app.include_router(enhanced_router)

@app.on_event("startup")
async def startup_event():
    """Initialize system components on startup"""
    
    # Initialize data connectors
    if config.PLM_API_URL:
        plm_connector = PLMConnector({
            "api_url": config.PLM_API_URL,
            "api_key": config.PLM_API_KEY
        })
        data_integration_manager.register_connector(plm_connector)
    
    if config.ERP_API_URL:
        erp_connector = ERPConnector({
            "connection_string": config.ERP_API_URL,
            "database_type": "postgresql"
        })
        data_integration_manager.register_connector(erp_connector)
    
    if config.POS_API_URL:
        pos_connector = POSConnector({
            "api_endpoint": config.POS_API_URL,
            "store_ids": ["store_001", "store_002"]  # Configure as needed
        })
        data_integration_manager.register_connector(pos_connector)
    
    # Connect all data sources
    await data_integration_manager.connect_all()
    
    # Initialize ERP clients for export integration
    if config.ERP_API_URL:
        integration_manager.add_erp_client("primary_erp", {
            "base_url": config.ERP_API_URL,
            "api_key": config.ERP_API_KEY,
            "system_type": "generic"
        })
    
    print("✅ AURA system initialized successfully")

@app.on_event("shutdown")
async def shutdown_event():
    """Clean up on shutdown"""
    await data_integration_manager.disconnect_all()
    print("🔄 AURA system shutdown complete")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app", 
        host=config.API_HOST, 
        port=config.API_PORT, 
        reload=True
    )