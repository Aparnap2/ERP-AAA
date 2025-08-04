"""Database package initialization and utilities."""

from .engine import (
    get_engine, get_session, get_session_context,
    create_tables, drop_tables, reset_database,
    check_database_connection, get_database_info
)
from .repositories import (
    RepositoryManager, ClientRepository, InvoiceRepository,
    TaskRepository, EmailInsightRepository,
    RepositoryError, NotFoundError, ValidationError
)
from .migrations import get_migration_manager, Migration, MigrationManager
from .models import ClientORM, InvoiceORM, TaskORM, EmailInsightORM, AgentExecutionORM

__all__ = [
    # Engine and session management
    'get_engine', 'get_session', 'get_session_context',
    'create_tables', 'drop_tables', 'reset_database',
    'check_database_connection', 'get_database_info',
    
    # Repository pattern
    'RepositoryManager', 'ClientRepository', 'InvoiceRepository',
    'TaskRepository', 'EmailInsightRepository',
    'RepositoryError', 'NotFoundError', 'ValidationError',
    
    # Migration system
    'get_migration_manager', 'Migration', 'MigrationManager',
    
    # ORM models
    'ClientORM', 'InvoiceORM', 'TaskORM', 'EmailInsightORM', 'AgentExecutionORM'
]


def initialize_database(reset: bool = False) -> dict:
    """
    Initialize the database with proper setup and migrations.
    
    Args:
        reset: If True, drop and recreate all tables
        
    Returns:
        Dictionary with initialization status and information
    """
    import logging
    logger = logging.getLogger(__name__)
    
    try:
        # Check database connection
        if not check_database_connection():
            raise Exception("Cannot connect to database")
        
        if reset:
            logger.info("Resetting database...")
            reset_database()
        else:
            logger.info("Creating database tables if they don't exist...")
            create_tables()
        
        # Run migrations
        migration_manager = get_migration_manager()
        migration_manager.migrate()
        
        # Validate database integrity
        integrity_report = migration_manager.validate_database_integrity()
        
        # Get database info
        db_info = get_database_info()
        
        result = {
            "success": True,
            "message": "Database initialized successfully",
            "reset": reset,
            "integrity": integrity_report,
            "database_info": db_info
        }
        
        logger.info(f"Database initialization completed: {result['message']}")
        return result
        
    except Exception as e:
        logger.error(f"Database initialization failed: {e}")
        return {
            "success": False,
            "error": str(e),
            "message": "Database initialization failed"
        }


def get_repository_manager():
    """
    Get a repository manager with a new session.
    
    This is a convenience function for getting a repository manager
    with proper session management.
    """
    from contextlib import contextmanager
    
    @contextmanager
    def _get_repo_manager():
        with get_session_context() as session:
            yield RepositoryManager(session)
    
    return _get_repo_manager()


def health_check() -> dict:
    """
    Perform a comprehensive database health check.
    
    Returns:
        Dictionary with health check results
    """
    import logging
    logger = logging.getLogger(__name__)
    
    try:
        # Check basic connection
        connection_ok = check_database_connection()
        
        if not connection_ok:
            return {
                "healthy": False,
                "error": "Database connection failed"
            }
        
        # Get database info
        db_info = get_database_info()
        
        # Check migrations
        migration_manager = get_migration_manager()
        pending_migrations = migration_manager.get_pending_migrations()
        
        # Validate integrity
        integrity_report = migration_manager.validate_database_integrity()
        
        # Test basic operations
        try:
            with get_session_context() as session:
                repo_manager = RepositoryManager(session)
                # Test basic query
                client_count = repo_manager.clients.count()
                
            operations_ok = True
        except Exception as e:
            logger.error(f"Database operations test failed: {e}")
            operations_ok = False
        
        return {
            "healthy": connection_ok and operations_ok and integrity_report.get("integrity_ok", False),
            "connection_ok": connection_ok,
            "operations_ok": operations_ok,
            "pending_migrations": len(pending_migrations),
            "integrity": integrity_report,
            "database_info": db_info
        }
        
    except Exception as e:
        logger.error(f"Database health check failed: {e}")
        return {
            "healthy": False,
            "error": str(e)
        }