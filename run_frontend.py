# File: run_frontend.py
"""
Frontend runner script for AURA AI Agent Streamlit UI.
Starts the Streamlit application with proper configuration.
"""

import subprocess
import sys
from pathlib import Path

from loguru import logger

from config import settings


def main():
    """Start the Streamlit frontend application"""
    logger.info("Starting AURA AI Agent Frontend (Streamlit)")
    logger.info(f"Frontend will run on http://localhost:{settings.streamlit_port}")

    # Path to the frontend app
    app_path = Path(__file__).parent / "frontend" / "app.py"

    # Streamlit command
    cmd = [
        sys.executable, "-m", "streamlit", "run",
        str(app_path),
        "--server.port", str(settings.streamlit_port),
        "--server.address", "localhost",
        "--server.headless", "false",
        "--browser.gatherUsageStats", "false",
        "--theme.base", "light",
    ]

    try:
        # Run Streamlit
        subprocess.run(cmd, check=True)
    except KeyboardInterrupt:
        logger.info("Frontend shutdown requested")
    except subprocess.CalledProcessError as e:
        logger.error(f"Frontend failed to start: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
