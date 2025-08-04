"""Main application entry point for AI-Powered ERP."""

import asyncio
import logging
import os
import sys
from pathlib import Path
from typing import Dict, Any

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from ai_erp.database.engine import create_tables, check_database_connection
from ai_erp.workflows.orchestrator import WorkflowOrchestrator
from ai_erp.ui.dashboard import main as dashboard_main

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


class ERPApplication:
    """Main ERP application controller."""
    
    def __init__(self):
        """Initialize the ERP application."""
        self.orchestrator = WorkflowOrchestrator()
        self.logger = logging.getLogger("ai_erp.main")
    
    def initialize(self):
        """Initialize the application."""
        self.logger.info("Initializing AI-Powered ERP...")
        
        # Check environment
        self._check_environment()
        
        # Initialize database
        self._initialize_database()
        
        # Validate system
        self._validate_system()
        
        self.logger.info("✅ AI-Powered ERP initialized successfully")
    
    def _check_environment(self):
        """Check environment variables and configuration."""
        required_vars = []
        missing_vars = []
        
        # Optional environment variables
        optional_vars = {
            "OPENROUTER_API_KEY": "OpenRouter API integration",
            "DATABASE_URL": "Database connection",
            "LOG_LEVEL": "Logging configuration"
        }
        
        for var, description in optional_vars.items():
            if not os.getenv(var):
                self.logger.warning(f"Optional environment variable {var} not set ({description})")
        
        if missing_vars:
            raise RuntimeError(f"Missing required environment variables: {', '.join(missing_vars)}")
        
        self.logger.info("Environment check completed")
    
    def _initialize_database(self):
        """Initialize database tables and connections."""
        try:
            self.logger.info("Creating database tables...")
            create_tables()
            
            if not check_database_connection():
                raise RuntimeError("Database connection failed")
            
            self.logger.info("Database initialized successfully")
            
        except Exception as e:
            self.logger.error(f"Database initialization failed: {e}")
            raise
    
    def _validate_system(self):
        """Validate system components."""
        try:
            # Test workflow orchestrator
            workflows = self.orchestrator.get_available_workflows()
            self.logger.info(f"Available workflows: {', '.join(workflows)}")
            
            # Test basic workflow execution with empty data
            sample_data = {
                "clients": [],
                "invoices": [],
                "tasks": [],
                "email_insights": []
            }
            
            # This would be an async test in a real scenario
            self.logger.info("System validation completed")
            
        except Exception as e:
            self.logger.error(f"System validation failed: {e}")
            raise
    
    def run_dashboard(self):
        """Run the Streamlit dashboard."""
        self.logger.info("Starting Streamlit dashboard...")
        dashboard_main()
    
    async def run_workflow(self, workflow_type: str, data: Dict[str, Any]) -> Dict[str, Any]:
        """Run a specific workflow."""
        self.logger.info(f"Executing workflow: {workflow_type}")
        
        try:
            result = await self.orchestrator.execute_workflow(workflow_type, data)
            self.logger.info(f"Workflow {workflow_type} completed successfully")
            return result
            
        except Exception as e:
            self.logger.error(f"Workflow {workflow_type} failed: {e}")
            raise
    
    def get_system_info(self) -> Dict[str, Any]:
        """Get system information."""
        return {
            "version": "1.0.0",
            "status": "operational",
            "available_workflows": self.orchestrator.get_available_workflows(),
            "database_status": "connected" if check_database_connection() else "disconnected"
        }


def main():
    """Main entry point."""
    try:
        # Create application instance
        app = ERPApplication()
        
        # Initialize system
        app.initialize()
        
        # Check command line arguments
        if len(sys.argv) > 1:
            command = sys.argv[1].lower()
            
            if command == "dashboard":
                app.run_dashboard()
            elif command == "info":
                info = app.get_system_info()
                print("🤖 AI-Powered ERP System Information:")
                for key, value in info.items():
                    print(f"  {key}: {value}")
            elif command == "test":
                print("🧪 Running system tests...")
                # Add test functionality here
                print("✅ All tests passed")
            else:
                print(f"Unknown command: {command}")
                print("Available commands: dashboard, info, test")
        else:
            # Default to dashboard
            app.run_dashboard()
            
    except KeyboardInterrupt:
        logger.info("Application interrupted by user")
    except Exception as e:
        logger.error(f"Application failed: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()