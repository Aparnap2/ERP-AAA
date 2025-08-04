"""Unit tests for database models and functionality."""

import pytest
import tempfile
import os
from datetime import date, datetime, timedelta
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.exc import IntegrityError

from ai_erp.database.base import Base
from ai_erp.database.models import (
    ClientORM, InvoiceORM, TaskORM, EmailInsightORM, AgentExecutionORM
)
from ai_erp.database.migrations import MigrationManager, Migration


@pytest.fixture
def temp_db():
    """Create a temporary database for testing."""
    temp_file = tempfile.NamedTemporaryFile(delete=False, suffix='.db')
    temp_file.close()
    
    engine = create_engine(f"sqlite:///{temp_file.name}")
    Base.metadata.create_all(engine)
    
    SessionLocal = sessionmaker(bind=engine)
    
    yield engine, SessionLocal, temp_file.name
    
    # Cleanup
    os.unlink(temp_file.name)


class TestClientORM:
    """Test cases for ClientORM model."""
    
    def test_client_creation(self, temp_db):
        """Test creating a client in the database."""
        engine, SessionLocal, _ = temp_db
        
        with SessionLocal() as session:
            client = ClientORM(
                name="Test Client",
                email="test@example.com",
                health_score=85.0,
                total_revenue=5000.0
            )
            session.add(client)
            session.commit()
            
            assert client.id is not None
            assert client.name == "Test Client"
            assert client.email == "test@example.com"
            assert client.health_score == 85.0
            assert client.total_revenue == 5000.0
            assert client.created_at is not None
    
    def test_client_email_unique_constraint(self, temp_db):
        """Test email unique constraint."""
        engine, SessionLocal, _ = temp_db
        
        with SessionLocal() as session:
            # Create first client
            client1 = ClientORM(name="Client 1", email="test@example.com")
            session.add(client1)
            session.commit()
            
            # Try to create second client with same email
            client2 = ClientORM(name="Client 2", email="test@example.com")
            session.add(client2)
            
            with pytest.raises(IntegrityError):
                session.commit()
    
    def test_client_health_score_constraint(self, temp_db):
        """Test health score constraint."""
        engine, SessionLocal, _ = temp_db
        
        with SessionLocal() as session:
            # Valid health score
            client = ClientORM(name="Test", email="test@example.com", health_score=50.0)
            session.add(client)
            session.commit()
            
            # Invalid health score (negative)
            client_invalid = ClientORM(name="Test2", email="test2@example.com", health_score=-10.0)
            session.add(client_invalid)
            
            with pytest.raises(IntegrityError):
                session.commit()


class TestInvoiceORM:
    """Test cases for InvoiceORM model."""
    
    def test_invoice_creation_with_client(self, temp_db):
        """Test creating an invoice with client relationship."""
        engine, SessionLocal, _ = temp_db
        
        with SessionLocal() as session:
            # Create client first
            client = ClientORM(name="Test Client", email="test@example.com")
            session.add(client)
            session.flush()  # Get the ID
            
            # Create invoice
            invoice = InvoiceORM(
                client_id=client.id,
                amount=1000.0,
                due_date=date.today() + timedelta(days=30),
                status="sent"
            )
            session.add(invoice)
            session.commit()
            
            assert invoice.id is not None
            assert invoice.client_id == client.id
            assert invoice.amount == 1000.0
            assert invoice.status == "sent"
            assert invoice.client.name == "Test Client"
    
    def test_invoice_amount_constraint(self, temp_db):
        """Test amount positive constraint."""
        engine, SessionLocal, _ = temp_db
        
        with SessionLocal() as session:
            # Create client first
            client = ClientORM(name="Test Client", email="test@example.com")
            session.add(client)
            session.flush()
            
            # Invalid amount (zero)
            invoice = InvoiceORM(
                client_id=client.id,
                amount=0.0,
                due_date=date.today()
            )
            session.add(invoice)
            
            with pytest.raises(IntegrityError):
                session.commit()
    
    def test_invoice_status_constraint(self, temp_db):
        """Test status constraint."""
        engine, SessionLocal, _ = temp_db
        
        with SessionLocal() as session:
            # Create client first
            client = ClientORM(name="Test Client", email="test@example.com")
            session.add(client)
            session.flush()
            
            # Invalid status
            invoice = InvoiceORM(
                client_id=client.id,
                amount=100.0,
                due_date=date.today(),
                status="invalid_status"
            )
            session.add(invoice)
            
            with pytest.raises(IntegrityError):
                session.commit()
    
    def test_invoice_cascade_delete(self, temp_db):
        """Test cascade delete when client is deleted."""
        engine, SessionLocal, _ = temp_db
        
        with SessionLocal() as session:
            # Create client and invoice
            client = ClientORM(name="Test Client", email="test@example.com")
            session.add(client)
            session.flush()
            
            invoice = InvoiceORM(
                client_id=client.id,
                amount=100.0,
                due_date=date.today()
            )
            session.add(invoice)
            session.commit()
            
            invoice_id = invoice.id
            
            # Delete client
            session.delete(client)
            session.commit()
            
            # Invoice should be deleted too
            deleted_invoice = session.get(InvoiceORM, invoice_id)
            assert deleted_invoice is None


class TestTaskORM:
    """Test cases for TaskORM model."""
    
    def test_task_creation(self, temp_db):
        """Test creating a task."""
        engine, SessionLocal, _ = temp_db
        
        with SessionLocal() as session:
            task = TaskORM(
                title="Test Task",
                description="Test description",
                priority_score=75.0,
                due_date=date.today() + timedelta(days=7),
                estimated_hours=2.5
            )
            session.add(task)
            session.commit()
            
            assert task.id is not None
            assert task.title == "Test Task"
            assert task.description == "Test description"
            assert task.priority_score == 75.0
            assert task.estimated_hours == 2.5
    
    def test_task_with_client(self, temp_db):
        """Test creating a task with client relationship."""
        engine, SessionLocal, _ = temp_db
        
        with SessionLocal() as session:
            # Create client first
            client = ClientORM(name="Test Client", email="test@example.com")
            session.add(client)
            session.flush()
            
            # Create task
            task = TaskORM(
                title="Client Task",
                client_id=client.id,
                priority_score=50.0
            )
            session.add(task)
            session.commit()
            
            assert task.client_id == client.id
            assert task.client.name == "Test Client"
    
    def test_task_priority_score_constraint(self, temp_db):
        """Test priority score constraint."""
        engine, SessionLocal, _ = temp_db
        
        with SessionLocal() as session:
            # Invalid priority score (over 100)
            task = TaskORM(title="Test", priority_score=150.0)
            session.add(task)
            
            with pytest.raises(IntegrityError):
                session.commit()
    
    def test_task_client_set_null_on_delete(self, temp_db):
        """Test SET NULL behavior when client is deleted."""
        engine, SessionLocal, _ = temp_db
        
        with SessionLocal() as session:
            # Create client and task
            client = ClientORM(name="Test Client", email="test@example.com")
            session.add(client)
            session.flush()
            
            task = TaskORM(title="Test Task", client_id=client.id)
            session.add(task)
            session.commit()
            
            task_id = task.id
            
            # Delete client
            session.delete(client)
            session.commit()
            
            # Task should still exist but client_id should be NULL
            remaining_task = session.get(TaskORM, task_id)
            assert remaining_task is not None
            assert remaining_task.client_id is None


class TestEmailInsightORM:
    """Test cases for EmailInsightORM model."""
    
    def test_email_insight_creation(self, temp_db):
        """Test creating an email insight."""
        engine, SessionLocal, _ = temp_db
        
        with SessionLocal() as session:
            # Create client first
            client = ClientORM(name="Test Client", email="test@example.com")
            session.add(client)
            session.flush()
            
            # Create email insight
            insight = EmailInsightORM(
                client_id=client.id,
                sentiment_score=0.75,
                action_items='["Task 1", "Task 2"]',
                urgency_level=4
            )
            session.add(insight)
            session.commit()
            
            assert insight.id is not None
            assert insight.client_id == client.id
            assert insight.sentiment_score == 0.75
            assert insight.urgency_level == 4
            assert insight.client.name == "Test Client"
    
    def test_email_insight_sentiment_constraint(self, temp_db):
        """Test sentiment score constraint."""
        engine, SessionLocal, _ = temp_db
        
        with SessionLocal() as session:
            # Create client first
            client = ClientORM(name="Test Client", email="test@example.com")
            session.add(client)
            session.flush()
            
            # Invalid sentiment score (over 1.0)
            insight = EmailInsightORM(
                client_id=client.id,
                sentiment_score=1.5,
                urgency_level=1
            )
            session.add(insight)
            
            with pytest.raises(IntegrityError):
                session.commit()


class TestAgentExecutionORM:
    """Test cases for AgentExecutionORM model."""
    
    def test_agent_execution_creation(self, temp_db):
        """Test creating an agent execution record."""
        engine, SessionLocal, _ = temp_db
        
        with SessionLocal() as session:
            execution = AgentExecutionORM(
                agent_name="TestAgent",
                execution_context='{"test": "data"}',
                results='{"success": true}',
                execution_time_ms=1500,
                status="success"
            )
            session.add(execution)
            session.commit()
            
            assert execution.id is not None
            assert execution.agent_name == "TestAgent"
            assert execution.execution_time_ms == 1500
            assert execution.status == "success"
    
    def test_agent_execution_status_constraint(self, temp_db):
        """Test status constraint."""
        engine, SessionLocal, _ = temp_db
        
        with SessionLocal() as session:
            # Invalid status
            execution = AgentExecutionORM(
                agent_name="TestAgent",
                status="invalid_status"
            )
            session.add(execution)
            
            with pytest.raises(IntegrityError):
                session.commit()


class TestMigrationSystem:
    """Test cases for migration system."""
    
    def test_migration_manager_creation(self):
        """Test creating a migration manager."""
        with tempfile.NamedTemporaryFile(delete=False, suffix='.db') as temp_file:
            temp_path = temp_file.name
        
        try:
            manager = MigrationManager(temp_path)
            
            # Migration table should be created
            import sqlite3
            with sqlite3.connect(temp_path) as conn:
                cursor = conn.execute(
                    "SELECT name FROM sqlite_master WHERE type='table' AND name='schema_migrations'"
                )
                assert cursor.fetchone() is not None
        
        finally:
            os.unlink(temp_path)
    
    def test_migration_registration_and_execution(self):
        """Test registering and executing migrations."""
        with tempfile.NamedTemporaryFile(delete=False, suffix='.db') as temp_file:
            temp_path = temp_file.name
        
        try:
            manager = MigrationManager(temp_path)
            
            # Create a test migration
            class TestMigration(Migration):
                def __init__(self):
                    super().__init__("001_test", "Test migration")
                
                def up(self, connection):
                    connection.execute("CREATE TABLE test_table (id INTEGER PRIMARY KEY)")
                
                def down(self, connection):
                    connection.execute("DROP TABLE test_table")
            
            # Register and apply migration
            test_migration = TestMigration()
            manager.register_migration(test_migration)
            
            # Should have pending migration
            pending = manager.get_pending_migrations()
            assert len(pending) == 1
            assert pending[0].version == "001_test"
            
            # Apply migration
            manager.migrate()
            
            # Should have no pending migrations
            pending = manager.get_pending_migrations()
            assert len(pending) == 0
            
            # Should have applied migration
            applied = manager.get_applied_migrations()
            assert "001_test" in applied
            
            # Test table should exist
            import sqlite3
            with sqlite3.connect(temp_path) as conn:
                cursor = conn.execute(
                    "SELECT name FROM sqlite_master WHERE type='table' AND name='test_table'"
                )
                assert cursor.fetchone() is not None
        
        finally:
            os.unlink(temp_path)