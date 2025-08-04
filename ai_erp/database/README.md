# AI ERP Database Layer

This directory contains the complete database layer implementation for the AI-powered ERP system, featuring SQLite with SQLAlchemy ORM, repository patterns, connection pooling, and a migration system.

## Architecture Overview

```
ai_erp/database/
├── __init__.py          # Package initialization and utilities
├── base.py              # SQLAlchemy base configuration
├── engine.py            # Database engine and session management
├── models.py            # SQLAlchemy ORM models
├── repositories.py      # Repository pattern implementation
├── migrations.py        # Database migration system
└── README.md           # This file
```

## Key Features

### 1. SQLAlchemy ORM Models
- **ClientORM**: Client management with health scoring
- **InvoiceORM**: Invoice tracking with status management
- **TaskORM**: Task management with AI-calculated priorities
- **EmailInsightORM**: Email sentiment analysis storage
- **AgentExecutionORM**: AI agent execution tracking

### 2. Repository Pattern
- **BaseRepository**: Generic CRUD operations with error handling
- **ClientRepository**: Client-specific operations (health scoring, risk analysis)
- **InvoiceRepository**: Invoice operations (overdue tracking, status updates)
- **TaskRepository**: Task management (priority scoring, overdue detection)
- **EmailInsightRepository**: Email insight storage and analysis
- **RepositoryManager**: Unified transaction management

### 3. Connection Management
- SQLite with WAL mode for better concurrency
- Connection pooling with automatic cleanup
- Proper transaction handling with rollback support
- Health checks and database monitoring

### 4. Migration System
- Version-controlled schema changes
- Rollback support for migrations
- Database integrity validation
- Execution time tracking

## Usage Examples

### Basic Setup

```python
from ai_erp.database import initialize_database, get_session_context, RepositoryManager

# Initialize database
result = initialize_database(reset=False)
if result["success"]:
    print("Database ready!")

# Use repository manager
with get_session_context() as session:
    repo_manager = RepositoryManager(session)
    
    # Create a client
    client = Client(name="Test Client", email="test@example.com")
    created_client = repo_manager.clients.create(client)
    
    # Session automatically commits on success
```

### Client Operations

```python
with get_session_context() as session:
    repo_manager = RepositoryManager(session)
    
    # Get at-risk clients
    at_risk = repo_manager.clients.get_at_risk_clients(health_threshold=70.0)
    
    # Get high-value clients
    high_value = repo_manager.clients.get_high_value_clients(revenue_threshold=10000.0)
    
    # Update health score
    updated_client = repo_manager.clients.update_health_score(client_id, 85.0)
```

### Invoice Operations

```python
with get_session_context() as session:
    repo_manager = RepositoryManager(session)
    
    # Get overdue invoices
    overdue = repo_manager.invoices.get_overdue_invoices()
    
    # Calculate total overdue amount
    total_overdue = repo_manager.invoices.get_total_overdue_amount()
    
    # Update invoice status
    paid_invoice = repo_manager.invoices.update_status(
        invoice_id, InvoiceStatus.PAID, date.today()
    )
```

### Task Operations

```python
with get_session_context() as session:
    repo_manager = RepositoryManager(session)
    
    # Get high priority tasks
    priorities = repo_manager.tasks.get_high_priority_tasks(limit=5)
    
    # Get overdue tasks
    overdue_tasks = repo_manager.tasks.get_overdue_tasks()
    
    # Update priority score
    updated_task = repo_manager.tasks.update_priority_score(task_id, 95.0)
```

## Database Schema

### Clients Table
```sql
CREATE TABLE clients (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name VARCHAR(255) NOT NULL,
    email VARCHAR(255) UNIQUE NOT NULL,
    health_score FLOAT DEFAULT 100.0 CHECK (health_score >= 0 AND health_score <= 100),
    last_contact DATE,
    total_revenue FLOAT DEFAULT 0.0 CHECK (total_revenue >= 0),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

### Invoices Table
```sql
CREATE TABLE invoices (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    client_id INTEGER NOT NULL REFERENCES clients(id) ON DELETE CASCADE,
    amount FLOAT NOT NULL CHECK (amount > 0),
    due_date DATE NOT NULL,
    status VARCHAR(20) DEFAULT 'draft' CHECK (status IN ('draft', 'sent', 'overdue', 'paid')),
    created_date DATE DEFAULT CURRENT_DATE,
    paid_date DATE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

### Tasks Table
```sql
CREATE TABLE tasks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title VARCHAR(500) NOT NULL,
    description TEXT,
    client_id INTEGER REFERENCES clients(id) ON DELETE SET NULL,
    priority_score FLOAT DEFAULT 0.0 CHECK (priority_score >= 0 AND priority_score <= 100),
    due_date DATE,
    status VARCHAR(20) DEFAULT 'todo' CHECK (status IN ('todo', 'in_progress', 'completed')),
    created_by VARCHAR(100) DEFAULT 'user',
    estimated_hours FLOAT CHECK (estimated_hours IS NULL OR estimated_hours > 0),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

## Performance Optimizations

### Indexing Strategy
- Primary keys on all tables
- Composite indexes on frequently queried combinations
- Partial indexes for status-based queries
- Email uniqueness index for fast client lookups

### SQLite Optimizations
- WAL mode for better concurrency
- Foreign key constraints enabled
- Optimized cache size (64MB)
- Memory-based temporary storage

### Connection Pooling
- Static pool with 20 connections
- 30-second timeout for database locks
- Connection recycling every hour
- Automatic connection health checks

## Error Handling

### Repository Exceptions
- **RepositoryError**: Base exception for database operations
- **NotFoundError**: Entity not found in database
- **ValidationError**: Data integrity violations

### Transaction Management
- Automatic rollback on errors
- Session cleanup in finally blocks
- Proper exception propagation
- Detailed error logging

## Migration System

### Creating Migrations
```python
from ai_erp.database.migrations import Migration

class AddIndexMigration(Migration):
    def __init__(self):
        super().__init__("002", "Add performance indexes")
    
    def up(self, connection):
        connection.execute("CREATE INDEX idx_client_health ON clients(health_score)")
    
    def down(self, connection):
        connection.execute("DROP INDEX idx_client_health")

# Register migration
migration_manager = get_migration_manager()
migration_manager.register_migration(AddIndexMigration())
migration_manager.migrate()
```

### Migration Commands
```python
from ai_erp.database import get_migration_manager

manager = get_migration_manager()

# Apply all pending migrations
manager.migrate()

# Rollback to specific version
manager.rollback_to("001")

# Check database integrity
integrity_report = manager.validate_database_integrity()
```

## Testing

### Manual Testing
```bash
# Run the manual test suite
python3 test_database_manual.py

# Setup sample data
python3 setup_database.py
```

### Integration Tests
```bash
# Run with pytest (when available)
pytest tests/test_database_integration.py -v
```

## Monitoring and Health Checks

### Database Health Check
```python
from ai_erp.database import health_check

health = health_check()
if health["healthy"]:
    print("Database is healthy")
    print(f"Connection OK: {health['connection_ok']}")
    print(f"Operations OK: {health['operations_ok']}")
    print(f"Integrity OK: {health['integrity']['integrity_ok']}")
```

### Database Information
```python
from ai_erp.database import get_database_info

info = get_database_info()
print(f"Database size: {info['file_size_mb']} MB")
print(f"Table counts: {info['table_counts']}")
print(f"Active connections: {info['checked_out_connections']}")
```

## Best Practices

### Repository Usage
1. Always use `get_session_context()` for automatic transaction management
2. Handle exceptions appropriately with try/catch blocks
3. Use repository-specific methods for complex queries
4. Validate data with Pydantic models before database operations

### Performance Tips
1. Use `limit` and `offset` for pagination
2. Leverage indexes for frequently queried fields
3. Use batch operations for bulk data processing
4. Monitor connection pool usage

### Security Considerations
1. All inputs are validated through Pydantic models
2. SQL injection protection through SQLAlchemy ORM
3. Foreign key constraints prevent orphaned records
4. Check constraints ensure data integrity

## Troubleshooting

### Common Issues

**Database Locked Error**
- Increase timeout in connection settings
- Check for long-running transactions
- Ensure proper session cleanup

**Integrity Constraint Violations**
- Validate data with Pydantic models first
- Check foreign key relationships
- Review unique constraints

**Performance Issues**
- Add appropriate indexes
- Use query optimization techniques
- Monitor connection pool usage
- Consider pagination for large result sets

### Debug Mode
Enable SQL debugging by setting environment variable:
```bash
export SQL_DEBUG=true
```

This will log all SQL queries for debugging purposes.