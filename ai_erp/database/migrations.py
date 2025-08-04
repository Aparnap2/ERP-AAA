"""Database migration system."""

import os
import sqlite3
from typing import List, Dict, Any
from datetime import datetime
import logging

logger = logging.getLogger(__name__)


class Migration:
    """Base migration class."""
    
    def __init__(self, version: str, description: str):
        self.version = version
        self.description = description
        self.timestamp = datetime.now()
    
    def up(self, connection: sqlite3.Connection) -> None:
        """Apply the migration."""
        raise NotImplementedError("Subclasses must implement up() method")
    
    def down(self, connection: sqlite3.Connection) -> None:
        """Rollback the migration."""
        raise NotImplementedError("Subclasses must implement down() method")


class MigrationManager:
    """Manages database migrations with version control and rollback support."""
    
    def __init__(self, db_path: str):
        self.db_path = db_path
        self.migrations: List[Migration] = []
        self._ensure_migration_table()
    
    def _ensure_migration_table(self):
        """Ensure the migration tracking table exists."""
        try:
            with sqlite3.connect(self.db_path, timeout=30) as conn:
                conn.execute("PRAGMA foreign_keys=ON")
                conn.execute("""
                    CREATE TABLE IF NOT EXISTS schema_migrations (
                        version TEXT PRIMARY KEY,
                        description TEXT NOT NULL,
                        applied_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        checksum TEXT,
                        execution_time_ms INTEGER
                    )
                """)
                conn.commit()
                logger.info("Migration table ensured")
        except sqlite3.Error as e:
            logger.error(f"Failed to ensure migration table: {e}")
            raise
    
    def register_migration(self, migration: Migration):
        """Register a migration."""
        self.migrations.append(migration)
        # Sort migrations by version
        self.migrations.sort(key=lambda m: m.version)
    
    def get_applied_migrations(self) -> List[str]:
        """Get list of applied migration versions."""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute("SELECT version FROM schema_migrations ORDER BY version")
            return [row[0] for row in cursor.fetchall()]
    
    def get_pending_migrations(self) -> List[Migration]:
        """Get list of pending migrations."""
        applied = set(self.get_applied_migrations())
        return [m for m in self.migrations if m.version not in applied]
    
    def apply_migration(self, migration: Migration):
        """Apply a single migration with timing and checksum tracking."""
        logger.info(f"Applying migration {migration.version}: {migration.description}")
        
        start_time = datetime.now()
        
        try:
            with sqlite3.connect(self.db_path, timeout=30) as conn:
                conn.execute("PRAGMA foreign_keys=ON")
                conn.execute("BEGIN IMMEDIATE")
                
                try:
                    # Apply the migration
                    migration.up(conn)
                    
                    # Calculate execution time
                    execution_time = int((datetime.now() - start_time).total_seconds() * 1000)
                    
                    # Generate a simple checksum for the migration
                    import hashlib
                    checksum = hashlib.md5(f"{migration.version}{migration.description}".encode()).hexdigest()
                    
                    # Record the migration as applied
                    conn.execute(
                        """INSERT INTO schema_migrations 
                           (version, description, checksum, execution_time_ms) 
                           VALUES (?, ?, ?, ?)""",
                        (migration.version, migration.description, checksum, execution_time)
                    )
                    conn.commit()
                    logger.info(f"Successfully applied migration {migration.version} in {execution_time}ms")
                    
                except Exception as e:
                    conn.rollback()
                    logger.error(f"Failed to apply migration {migration.version}: {e}")
                    raise
                    
        except sqlite3.Error as e:
            logger.error(f"Database error applying migration {migration.version}: {e}")
            raise
    
    def rollback_migration(self, migration: Migration):
        """Rollback a single migration with proper error handling."""
        logger.info(f"Rolling back migration {migration.version}: {migration.description}")
        
        try:
            with sqlite3.connect(self.db_path, timeout=30) as conn:
                conn.execute("PRAGMA foreign_keys=ON")
                conn.execute("BEGIN IMMEDIATE")
                
                try:
                    # Rollback the migration
                    migration.down(conn)
                    
                    # Remove the migration record
                    conn.execute("DELETE FROM schema_migrations WHERE version = ?", (migration.version,))
                    conn.commit()
                    logger.info(f"Successfully rolled back migration {migration.version}")
                    
                except Exception as e:
                    conn.rollback()
                    logger.error(f"Failed to rollback migration {migration.version}: {e}")
                    raise
                    
        except sqlite3.Error as e:
            logger.error(f"Database error rolling back migration {migration.version}: {e}")
            raise
    
    def migrate(self):
        """Apply all pending migrations."""
        pending = self.get_pending_migrations()
        
        if not pending:
            logger.info("No pending migrations")
            return
        
        logger.info(f"Applying {len(pending)} pending migrations")
        
        for migration in pending:
            self.apply_migration(migration)
        
        logger.info("All migrations applied successfully")
    
    def rollback_to(self, target_version: str):
        """Rollback to a specific migration version."""
        applied = self.get_applied_migrations()
        
        # Find migrations to rollback (in reverse order)
        to_rollback = []
        for version in reversed(applied):
            if version == target_version:
                break
            migration = next((m for m in self.migrations if m.version == version), None)
            if migration:
                to_rollback.append(migration)
        
        if not to_rollback:
            logger.info(f"Already at migration version {target_version}")
            return
        
        logger.info(f"Rolling back {len(to_rollback)} migrations to version {target_version}")
        
        for migration in to_rollback:
            self.rollback_migration(migration)
        
        logger.info(f"Successfully rolled back to version {target_version}")
    
    def validate_database_integrity(self) -> Dict[str, Any]:
        """Validate database integrity and return status report."""
        try:
            with sqlite3.connect(self.db_path, timeout=30) as conn:
                conn.execute("PRAGMA foreign_keys=ON")
                
                # Run integrity check
                integrity_result = conn.execute("PRAGMA integrity_check").fetchone()
                integrity_ok = integrity_result[0] == "ok"
                
                # Check foreign key constraints
                fk_violations = conn.execute("PRAGMA foreign_key_check").fetchall()
                
                # Get database statistics
                page_count = conn.execute("PRAGMA page_count").fetchone()[0]
                page_size = conn.execute("PRAGMA page_size").fetchone()[0]
                db_size = page_count * page_size
                
                # Get table information
                tables = conn.execute(
                    "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
                ).fetchall()
                
                table_info = {}
                for (table_name,) in tables:
                    count = conn.execute(f"SELECT COUNT(*) FROM {table_name}").fetchone()[0]
                    table_info[table_name] = count
                
                return {
                    "integrity_ok": integrity_ok,
                    "integrity_result": integrity_result[0],
                    "foreign_key_violations": len(fk_violations),
                    "fk_violations": fk_violations,
                    "database_size_bytes": db_size,
                    "database_size_mb": round(db_size / (1024 * 1024), 2),
                    "table_counts": table_info,
                    "applied_migrations": len(self.get_applied_migrations()),
                    "pending_migrations": len(self.get_pending_migrations())
                }
                
        except sqlite3.Error as e:
            logger.error(f"Database integrity check failed: {e}")
            return {
                "integrity_ok": False,
                "error": str(e)
            }


# Example initial migration
class InitialMigration(Migration):
    """Initial database schema migration."""
    
    def __init__(self):
        super().__init__("001", "Initial database schema")
    
    def up(self, connection: sqlite3.Connection):
        """Create initial schema."""
        # This would typically be handled by SQLAlchemy's create_all()
        # but we include it here for completeness
        pass
    
    def down(self, connection: sqlite3.Connection):
        """Drop initial schema."""
        # Drop all tables
        tables = [
            "agent_executions",
            "email_insights", 
            "tasks",
            "invoices",
            "clients"
        ]
        
        for table in tables:
            connection.execute(f"DROP TABLE IF EXISTS {table}")


def get_migration_manager(db_path: str = None) -> MigrationManager:
    """Get a configured migration manager."""
    if db_path is None:
        db_path = os.getenv("DATABASE_URL", "sqlite:///./ai_erp.db")
        if db_path.startswith("sqlite:///"):
            db_path = db_path[10:]  # Remove sqlite:/// prefix
    
    manager = MigrationManager(db_path)
    
    # Register migrations
    manager.register_migration(InitialMigration())
    
    return manager