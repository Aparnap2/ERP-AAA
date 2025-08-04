"""Database engine and session management."""

import os
import logging
from contextlib import contextmanager
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.engine import Engine
from sqlalchemy.pool import StaticPool
from typing import Generator
import sqlite3

from .base import Base
from .models import ClientORM, InvoiceORM, TaskORM, EmailInsightORM, AgentExecutionORM

logger = logging.getLogger(__name__)

# Database configuration
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./ai_erp.db")

# Create engine with SQLite optimizations and connection pooling
engine_kwargs = {
    "echo": os.getenv("SQL_DEBUG", "false").lower() == "true",
    "pool_pre_ping": True,
}

# SQLite-specific configuration
if "sqlite" in DATABASE_URL:
    engine_kwargs.update({
        "connect_args": {
            "check_same_thread": False,
            "timeout": 30,  # 30 second timeout for database locks
        },
        "poolclass": StaticPool,
        "pool_size": 20,
        "max_overflow": 0,
        "pool_timeout": 30,
        "pool_recycle": 3600,  # Recycle connections every hour
    })

engine = create_engine(DATABASE_URL, **engine_kwargs)

# Enable WAL mode for SQLite for better concurrency
@event.listens_for(Engine, "connect")
def set_sqlite_pragma(dbapi_connection, connection_record):
    """Set SQLite pragmas for performance and reliability."""
    if isinstance(dbapi_connection, sqlite3.Connection):
        cursor = dbapi_connection.cursor()
        # Enable WAL mode for better concurrency
        cursor.execute("PRAGMA journal_mode=WAL")
        # Enable foreign key constraints
        cursor.execute("PRAGMA foreign_keys=ON")
        # Set synchronous mode for better performance
        cursor.execute("PRAGMA synchronous=NORMAL")
        # Set cache size (negative value means KB)
        cursor.execute("PRAGMA cache_size=-64000")  # 64MB cache
        # Set temp store to memory
        cursor.execute("PRAGMA temp_store=MEMORY")
        cursor.close()

# Create session factory
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_engine():
    """Get the database engine."""
    return engine


def get_session() -> Generator[Session, None, None]:
    """Get a database session with automatic cleanup."""
    session = SessionLocal()
    try:
        yield session
    except Exception as e:
        session.rollback()
        logger.error(f"Database session error: {e}")
        raise
    finally:
        session.close()


@contextmanager
def get_session_context():
    """Get a database session context manager."""
    session = SessionLocal()
    try:
        yield session
        session.commit()
    except Exception as e:
        session.rollback()
        logger.error(f"Database transaction error: {e}")
        raise
    finally:
        session.close()


def create_tables():
    """Create all database tables."""
    try:
        Base.metadata.create_all(bind=engine)
        logger.info("Database tables created successfully")
    except Exception as e:
        logger.error(f"Failed to create database tables: {e}")
        raise


def drop_tables():
    """Drop all database tables."""
    try:
        Base.metadata.drop_all(bind=engine)
        logger.info("Database tables dropped successfully")
    except Exception as e:
        logger.error(f"Failed to drop database tables: {e}")
        raise


def reset_database():
    """Reset the database by dropping and recreating all tables."""
    logger.info("Resetting database...")
    drop_tables()
    create_tables()
    logger.info("Database reset completed")


def check_database_connection() -> bool:
    """Check if database connection is working."""
    try:
        with engine.connect() as conn:
            conn.execute("SELECT 1")
        return True
    except Exception as e:
        logger.error(f"Database connection check failed: {e}")
        return False


def get_database_info() -> dict:
    """Get database information and statistics."""
    try:
        with engine.connect() as conn:
            # Get database file size for SQLite
            if "sqlite" in DATABASE_URL:
                db_path = DATABASE_URL.replace("sqlite:///", "")
                if os.path.exists(db_path):
                    file_size = os.path.getsize(db_path)
                else:
                    file_size = 0
                
                # Get table counts
                table_counts = {}
                for table_name in ["clients", "invoices", "tasks", "email_insights", "agent_executions"]:
                    try:
                        result = conn.execute(f"SELECT COUNT(*) FROM {table_name}").scalar()
                        table_counts[table_name] = result
                    except:
                        table_counts[table_name] = 0
                
                return {
                    "database_url": DATABASE_URL,
                    "file_size_bytes": file_size,
                    "file_size_mb": round(file_size / (1024 * 1024), 2),
                    "table_counts": table_counts,
                    "connection_pool_size": engine.pool.size(),
                    "checked_out_connections": engine.pool.checkedout(),
                }
            else:
                return {
                    "database_url": DATABASE_URL,
                    "connection_pool_size": engine.pool.size(),
                    "checked_out_connections": engine.pool.checkedout(),
                }
    except Exception as e:
        logger.error(f"Failed to get database info: {e}")
        return {"error": str(e)}


# Initialize database on import
if __name__ != "__main__":
    try:
        create_tables()
    except Exception as e:
        logger.warning(f"Failed to initialize database on import: {e}")