import os
from typing import Dict, Any

class Config:
    # Database
    DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://user:password@localhost/aura_db")
    
    # Redis for Celery
    REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
    
    # API Settings
    API_HOST = os.getenv("API_HOST", "0.0.0.0")
    API_PORT = int(os.getenv("API_PORT", "8000"))
    
    # ML Settings
    ML_MODEL_PATH = os.getenv("ML_MODEL_PATH", "./models")
    DEFAULT_CLUSTERING_ALGORITHM = "kmeans"
    
    # Data Integration
    PLM_API_URL = os.getenv("PLM_API_URL", "")
    PLM_API_KEY = os.getenv("PLM_API_KEY", "")
    
    ERP_API_URL = os.getenv("ERP_API_URL", "")
    ERP_API_KEY = os.getenv("ERP_API_KEY", "")
    
    POS_API_URL = os.getenv("POS_API_URL", "")
    POS_API_KEY = os.getenv("POS_API_KEY", "")
    
    # Export Settings
    EXPORT_DIRECTORY = os.getenv("EXPORT_DIRECTORY", "./exports")
    
    # Workflow Settings
    APPROVAL_TIMEOUT_HOURS = int(os.getenv("APPROVAL_TIMEOUT_HOURS", "48"))

config = Config()