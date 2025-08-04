"""Integration tests for database operations and repository patterns."""

import pytest
import tempfile
import os
from datetime import date, datetime, timedelta
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from ai_erp.database.base import Base
from ai_erp.database.repositories import (
    RepositoryManager, ClientRepository, InvoiceRepository, 
    TaskRepository, EmailInsightRepository,
    RepositoryError, NotFoundError, ValidationError
)
from ai_erp.models.core import Client, Invoice, Task, EmailInsight, InvoiceStatus, TaskStatus


@pytest.fixture
def temp_db():
    """Create a temporary database for testing."""
    temp_file = tempfile.NamedTemporaryFile(delete=False, suffix='.db')
    temp_file.close()
    
    db_url = f"sqlite:///{temp_file.name}"
    engine = create_engine(db_url, connect_args={"check_same_thread": False})
    
    # Create tables
    Base.metadata.create_all(bind=engine)
    
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    
    yield SessionLocal, temp_file.name
    
    # Cleanup
    os.unlink(temp_file.name)


@pytest.fixture
def session(temp_db):
    """Create a database session for testing."""
    SessionLocal, _ = temp_db
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture
def repo_manager(session):
    """Create a repository manager for testing."""
    return RepositoryManager(session)


@pytest.fixture
def sample_client():
    """Create a sample client for testing."""
    return Client(
        name="Test Client",
        email="test@example.com",
        health_score=85.0,
        total_revenue=15000.0,
        last_contact=date.today() - timedelta(days=5)
    )


@pytest.fixture
def sample_invoice():
    """Create a sample invoice for testing."""
    return Invoice(
        client_id=1,
        amount=2500.00,
        due_date=date.today() + timedelta(days=30),
        status=InvoiceStatus.SENT
    )


@pytest.fixture
def sample_task():
    """Create a sample task for testing."""
    return Task(
        title="Review client proposal",
        description="Review and provide feedback on the Q4 proposal",
        client_id=1,
        priority_score=75.0,
        due_date=date.today() + timedelta(days=3),
        estimated_hours=2.5
    )


@pytest.fixture
def sample_email_insight():
    """Create a sample email insight for testing."""
    return EmailInsight(
        client_id=1,
        sentiment_score=0.7,
        action_items=["Schedule follow-up meeting", "Send proposal"],
        urgency_level=3
    )


class TestClientRepository:
    """Test client repository operations."""
    
    def test_create_client(self, repo_manager, sample_client):
        """Test creating a new client."""
        created_client = repo_manager.clients.create(sample_client)
        repo_manager.commit()
        
        assert created_client.id is not None
        assert created_client.name == sample_client.name
        assert created_client.email == sample_client.email
        assert created_client.health_score == sample_client.health_score
    
    def test_get_client_by_id(self, repo_manager, sample_client):
        """Test retrieving a client by ID."""
        created_client = repo_manager.clients.create(sample_client)
        repo_manager.commit()
        
        retrieved_client = repo_manager.clients.get_by_id(created_client.id)
        
        assert retrieved_client is not None
        assert retrieved_client.id == created_client.id
        assert retrieved_client.name == created_client.name
    
    def test_get_client_by_email(self, repo_manager, sample_client):
        """Test retrieving a client by email."""
        created_client = repo_manager.clients.create(sample_client)
        repo_manager.commit()
        
        retrieved_client = repo_manager.clients.get_by_email(sample_client.email)
        
        assert retrieved_client is not None
        assert retrieved_client.email == sample_client.email
        assert retrieved_client.id == created_client.id
    
    def test_update_client(self, repo_manager, sample_client):
        """Test updating a client."""
        created_client = repo_manager.clients.create(sample_client)
        repo_manager.commit()
        
        # Update client data
        updated_data = Client(
            id=created_client.id,
            name="Updated Client Name",
            email=created_client.email,
            health_score=90.0,
            total_revenue=20000.0
        )
        
        updated_client = repo_manager.clients.update(created_client.id, updated_data)
        repo_manager.commit()
        
        assert updated_client.name == "Updated Client Name"
        assert updated_client.health_score == 90.0
        assert updated_client.total_revenue == 20000.0
    
    def test_delete_client(self, repo_manager, sample_client):
        """Test deleting a client."""
        created_client = repo_manager.clients.create(sample_client)
        repo_manager.commit()
        
        deleted = repo_manager.clients.delete(created_client.id)
        repo_manager.commit()
        
        assert deleted is True
        
        retrieved_client = repo_manager.clients.get_by_id(created_client.id)
        assert retrieved_client is None
    
    def test_get_at_risk_clients(self, repo_manager):
        """Test retrieving at-risk clients."""
        # Create clients with different health scores
        healthy_client = Client(name="Healthy Client", email="healthy@example.com", health_score=85.0)
        at_risk_client = Client(name="At Risk Client", email="atrisk@example.com", health_score=65.0)
        critical_client = Client(name="Critical Client", email="critical@example.com", health_score=45.0)
        
        repo_manager.clients.create(healthy_client)
        repo_manager.clients.create(at_risk_client)
        repo_manager.clients.create(critical_client)
        repo_manager.commit()
        
        at_risk_clients = repo_manager.clients.get_at_risk_clients(health_threshold=70.0)
        
        assert len(at_risk_clients) == 2
        assert all(client.health_score < 70.0 for client in at_risk_clients)
        # Should be ordered by health score (ascending)
        assert at_risk_clients[0].health_score <= at_risk_clients[1].health_score
    
    def test_get_high_value_clients(self, repo_manager):
        """Test retrieving high-value clients."""
        # Create clients with different revenue levels
        low_value_client = Client(name="Low Value", email="low@example.com", total_revenue=5000.0)
        high_value_client = Client(name="High Value", email="high@example.com", total_revenue=15000.0)
        premium_client = Client(name="Premium", email="premium@example.com", total_revenue=25000.0)
        
        repo_manager.clients.create(low_value_client)
        repo_manager.clients.create(high_value_client)
        repo_manager.clients.create(premium_client)
        repo_manager.commit()
        
        high_value_clients = repo_manager.clients.get_high_value_clients(revenue_threshold=10000.0)
        
        assert len(high_value_clients) == 2
        assert all(client.total_revenue >= 10000.0 for client in high_value_clients)
        # Should be ordered by revenue (descending)
        assert high_value_clients[0].total_revenue >= high_value_clients[1].total_revenue
    
    def test_update_health_score(self, repo_manager, sample_client):
        """Test updating client health score."""
        created_client = repo_manager.clients.create(sample_client)
        repo_manager.commit()
        
        updated_client = repo_manager.clients.update_health_score(created_client.id, 95.0)
        repo_manager.commit()
        
        assert updated_client.health_score == 95.0
    
    def test_client_not_found_error(self, repo_manager):
        """Test NotFoundError when client doesn't exist."""
        with pytest.raises(NotFoundError):
            repo_manager.clients.get_by_id_or_raise(999)
    
    def test_duplicate_email_error(self, repo_manager, sample_client):
        """Test validation error for duplicate email."""
        repo_manager.clients.create(sample_client)
        repo_manager.commit()
        
        duplicate_client = Client(
            name="Duplicate Client",
            email=sample_client.email,  # Same email
            health_score=75.0
        )
        
        with pytest.raises(ValidationError):
            repo_manager.clients.create(duplicate_client)
            repo_manager.commit()


class TestInvoiceRepository:
    """Test invoice repository operations."""
    
    def test_create_invoice(self, repo_manager, sample_client, sample_invoice):
        """Test creating a new invoice."""
        # Create client first
        created_client = repo_manager.clients.create(sample_client)
        repo_manager.commit()
        
        # Update invoice with correct client ID
        sample_invoice.client_id = created_client.id
        created_invoice = repo_manager.invoices.create(sample_invoice)
        repo_manager.commit()
        
        assert created_invoice.id is not None
        assert created_invoice.client_id == created_client.id
        assert created_invoice.amount == sample_invoice.amount
        assert created_invoice.status == sample_invoice.status
    
    def test_get_invoices_by_client(self, repo_manager, sample_client):
        """Test retrieving invoices for a specific client."""
        # Create client
        created_client = repo_manager.clients.create(sample_client)
        repo_manager.commit()
        
        # Create multiple invoices for the client
        invoice1 = Invoice(client_id=created_client.id, amount=1000.0, due_date=date.today() + timedelta(days=30))
        invoice2 = Invoice(client_id=created_client.id, amount=2000.0, due_date=date.today() + timedelta(days=60))
        
        repo_manager.invoices.create(invoice1)
        repo_manager.invoices.create(invoice2)
        repo_manager.commit()
        
        client_invoices = repo_manager.invoices.get_by_client(created_client.id)
        
        assert len(client_invoices) == 2
        assert all(invoice.client_id == created_client.id for invoice in client_invoices)
    
    def test_get_overdue_invoices(self, repo_manager, sample_client):
        """Test retrieving overdue invoices."""
        # Create client
        created_client = repo_manager.clients.create(sample_client)
        repo_manager.commit()
        
        # Create invoices with different due dates
        current_invoice = Invoice(
            client_id=created_client.id, 
            amount=1000.0, 
            due_date=date.today() + timedelta(days=30),
            status=InvoiceStatus.SENT
        )
        overdue_invoice = Invoice(
            client_id=created_client.id, 
            amount=2000.0, 
            due_date=date.today() - timedelta(days=10),
            status=InvoiceStatus.OVERDUE
        )
        paid_overdue_invoice = Invoice(
            client_id=created_client.id, 
            amount=1500.0, 
            due_date=date.today() - timedelta(days=5),
            status=InvoiceStatus.PAID,
            paid_date=date.today() - timedelta(days=2)
        )
        
        repo_manager.invoices.create(current_invoice)
        repo_manager.invoices.create(overdue_invoice)
        repo_manager.invoices.create(paid_overdue_invoice)
        repo_manager.commit()
        
        overdue_invoices = repo_manager.invoices.get_overdue_invoices()
        
        assert len(overdue_invoices) == 1
        assert overdue_invoices[0].status != InvoiceStatus.PAID
        assert overdue_invoices[0].due_date < date.today()
    
    def test_get_total_overdue_amount(self, repo_manager, sample_client):
        """Test calculating total overdue amount."""
        # Create client
        created_client = repo_manager.clients.create(sample_client)
        repo_manager.commit()
        
        # Create overdue invoices
        overdue1 = Invoice(
            client_id=created_client.id, 
            amount=1000.0, 
            due_date=date.today() - timedelta(days=10),
            status=InvoiceStatus.OVERDUE
        )
        overdue2 = Invoice(
            client_id=created_client.id, 
            amount=2500.0, 
            due_date=date.today() - timedelta(days=5),
            status=InvoiceStatus.SENT
        )
        
        repo_manager.invoices.create(overdue1)
        repo_manager.invoices.create(overdue2)
        repo_manager.commit()
        
        total_overdue = repo_manager.invoices.get_total_overdue_amount()
        
        assert total_overdue == 3500.0
    
    def test_update_invoice_status(self, repo_manager, sample_client, sample_invoice):
        """Test updating invoice status."""
        # Create client and invoice
        created_client = repo_manager.clients.create(sample_client)
        repo_manager.commit()
        
        sample_invoice.client_id = created_client.id
        created_invoice = repo_manager.invoices.create(sample_invoice)
        repo_manager.commit()
        
        # Update to paid status
        paid_date = date.today()
        updated_invoice = repo_manager.invoices.update_status(
            created_invoice.id, 
            InvoiceStatus.PAID, 
            paid_date
        )
        repo_manager.commit()
        
        assert updated_invoice.status == InvoiceStatus.PAID
        assert updated_invoice.paid_date == paid_date


class TestTaskRepository:
    """Test task repository operations."""
    
    def test_create_task(self, repo_manager, sample_client, sample_task):
        """Test creating a new task."""
        # Create client first
        created_client = repo_manager.clients.create(sample_client)
        repo_manager.commit()
        
        # Update task with correct client ID
        sample_task.client_id = created_client.id
        created_task = repo_manager.tasks.create(sample_task)
        repo_manager.commit()
        
        assert created_task.id is not None
        assert created_task.title == sample_task.title
        assert created_task.client_id == created_client.id
        assert created_task.priority_score == sample_task.priority_score
    
    def test_get_high_priority_tasks(self, repo_manager, sample_client):
        """Test retrieving high priority tasks."""
        # Create client
        created_client = repo_manager.clients.create(sample_client)
        repo_manager.commit()
        
        # Create tasks with different priorities
        high_priority_task = Task(
            title="High Priority Task",
            client_id=created_client.id,
            priority_score=90.0,
            status=TaskStatus.TODO
        )
        medium_priority_task = Task(
            title="Medium Priority Task",
            client_id=created_client.id,
            priority_score=60.0,
            status=TaskStatus.TODO
        )
        low_priority_task = Task(
            title="Low Priority Task",
            client_id=created_client.id,
            priority_score=30.0,
            status=TaskStatus.TODO
        )
        completed_high_priority = Task(
            title="Completed High Priority",
            client_id=created_client.id,
            priority_score=95.0,
            status=TaskStatus.COMPLETED
        )
        
        repo_manager.tasks.create(high_priority_task)
        repo_manager.tasks.create(medium_priority_task)
        repo_manager.tasks.create(low_priority_task)
        repo_manager.tasks.create(completed_high_priority)
        repo_manager.commit()
        
        high_priority_tasks = repo_manager.tasks.get_high_priority_tasks(limit=2)
        
        assert len(high_priority_tasks) == 2
        assert all(task.status != TaskStatus.COMPLETED for task in high_priority_tasks)
        # Should be ordered by priority score (descending)
        assert high_priority_tasks[0].priority_score >= high_priority_tasks[1].priority_score
    
    def test_get_overdue_tasks(self, repo_manager, sample_client):
        """Test retrieving overdue tasks."""
        # Create client
        created_client = repo_manager.clients.create(sample_client)
        repo_manager.commit()
        
        # Create tasks with different due dates
        current_task = Task(
            title="Current Task",
            client_id=created_client.id,
            due_date=date.today() + timedelta(days=5),
            status=TaskStatus.TODO
        )
        overdue_task = Task(
            title="Overdue Task",
            client_id=created_client.id,
            due_date=date.today() - timedelta(days=3),
            status=TaskStatus.IN_PROGRESS
        )
        completed_overdue_task = Task(
            title="Completed Overdue Task",
            client_id=created_client.id,
            due_date=date.today() - timedelta(days=1),
            status=TaskStatus.COMPLETED
        )
        
        repo_manager.tasks.create(current_task)
        repo_manager.tasks.create(overdue_task)
        repo_manager.tasks.create(completed_overdue_task)
        repo_manager.commit()
        
        overdue_tasks = repo_manager.tasks.get_overdue_tasks()
        
        assert len(overdue_tasks) == 1
        assert overdue_tasks[0].status != TaskStatus.COMPLETED
        assert overdue_tasks[0].due_date < date.today()
    
    def test_update_priority_score(self, repo_manager, sample_client, sample_task):
        """Test updating task priority score."""
        # Create client and task
        created_client = repo_manager.clients.create(sample_client)
        repo_manager.commit()
        
        sample_task.client_id = created_client.id
        created_task = repo_manager.tasks.create(sample_task)
        repo_manager.commit()
        
        # Update priority score
        updated_task = repo_manager.tasks.update_priority_score(created_task.id, 95.0)
        repo_manager.commit()
        
        assert updated_task.priority_score == 95.0


class TestEmailInsightRepository:
    """Test email insight repository operations."""
    
    def test_create_email_insight(self, repo_manager, sample_client, sample_email_insight):
        """Test creating a new email insight."""
        # Create client first
        created_client = repo_manager.clients.create(sample_client)
        repo_manager.commit()
        
        # Update insight with correct client ID
        sample_email_insight.client_id = created_client.id
        created_insight = repo_manager.email_insights.create(sample_email_insight)
        repo_manager.commit()
        
        assert created_insight.id is not None
        assert created_insight.client_id == created_client.id
        assert created_insight.sentiment_score == sample_email_insight.sentiment_score
        assert created_insight.action_items == sample_email_insight.action_items
    
    def test_get_insights_by_client(self, repo_manager, sample_client):
        """Test retrieving email insights for a specific client."""
        # Create client
        created_client = repo_manager.clients.create(sample_client)
        repo_manager.commit()
        
        # Create multiple insights for the client
        insight1 = EmailInsight(
            client_id=created_client.id,
            sentiment_score=0.8,
            action_items=["Follow up on proposal"],
            urgency_level=4
        )
        insight2 = EmailInsight(
            client_id=created_client.id,
            sentiment_score=0.3,
            action_items=["Address concerns", "Schedule meeting"],
            urgency_level=2
        )
        
        repo_manager.email_insights.create(insight1)
        repo_manager.email_insights.create(insight2)
        repo_manager.commit()
        
        client_insights = repo_manager.email_insights.get_by_client(created_client.id)
        
        assert len(client_insights) == 2
        assert all(insight.client_id == created_client.id for insight in client_insights)
    
    def test_get_average_sentiment_by_client(self, repo_manager, sample_client):
        """Test calculating average sentiment for a client."""
        # Create client
        created_client = repo_manager.clients.create(sample_client)
        repo_manager.commit()
        
        # Create insights with different sentiment scores
        insight1 = EmailInsight(
            client_id=created_client.id,
            sentiment_score=0.8,
            action_items=[],
            urgency_level=3
        )
        insight2 = EmailInsight(
            client_id=created_client.id,
            sentiment_score=0.4,
            action_items=[],
            urgency_level=2
        )
        insight3 = EmailInsight(
            client_id=created_client.id,
            sentiment_score=0.6,
            action_items=[],
            urgency_level=3
        )
        
        repo_manager.email_insights.create(insight1)
        repo_manager.email_insights.create(insight2)
        repo_manager.email_insights.create(insight3)
        repo_manager.commit()
        
        avg_sentiment = repo_manager.email_insights.get_average_sentiment_by_client(created_client.id)
        
        assert avg_sentiment is not None
        assert abs(avg_sentiment - 0.6) < 0.01  # (0.8 + 0.4 + 0.6) / 3 = 0.6


class TestRepositoryManager:
    """Test repository manager functionality."""
    
    def test_transaction_commit(self, repo_manager, sample_client):
        """Test successful transaction commit."""
        created_client = repo_manager.clients.create(sample_client)
        repo_manager.commit()
        
        # Verify data persists after commit
        retrieved_client = repo_manager.clients.get_by_id(created_client.id)
        assert retrieved_client is not None
        assert retrieved_client.name == sample_client.name
    
    def test_transaction_rollback(self, repo_manager, sample_client):
        """Test transaction rollback on error."""
        created_client = repo_manager.clients.create(sample_client)
        
        # Don't commit, then rollback
        repo_manager.rollback()
        
        # Data should not persist after rollback
        retrieved_client = repo_manager.clients.get_by_id(created_client.id)
        assert retrieved_client is None
    
    def test_repository_error_handling(self, repo_manager):
        """Test repository error handling."""
        # Test getting non-existent client
        non_existent_client = repo_manager.clients.get_by_id(999)
        assert non_existent_client is None
        
        # Test error when updating non-existent client
        with pytest.raises(NotFoundError):
            sample_client = Client(name="Test", email="test@example.com")
            repo_manager.clients.update(999, sample_client)


class TestDatabaseIntegrity:
    """Test database integrity and constraints."""
    
    def test_foreign_key_constraints(self, repo_manager, sample_client):
        """Test foreign key constraint enforcement."""
        # Try to create invoice without valid client
        invalid_invoice = Invoice(
            client_id=999,  # Non-existent client
            amount=1000.0,
            due_date=date.today() + timedelta(days=30)
        )
        
        with pytest.raises((ValidationError, RepositoryError)):
            repo_manager.invoices.create(invalid_invoice)
            repo_manager.commit()
    
    def test_check_constraints(self, repo_manager):
        """Test check constraint enforcement."""
        # Try to create client with invalid health score
        invalid_client = Client(
            name="Invalid Client",
            email="invalid@example.com",
            health_score=150.0  # Invalid: > 100
        )
        
        # This should be caught by Pydantic validation before reaching the database
        with pytest.raises(ValueError):
            Client(
                name="Invalid Client",
                email="invalid@example.com",
                health_score=150.0
            )
    
    def test_unique_constraints(self, repo_manager, sample_client):
        """Test unique constraint enforcement."""
        # Create first client
        repo_manager.clients.create(sample_client)
        repo_manager.commit()
        
        # Try to create second client with same email
        duplicate_client = Client(
            name="Duplicate Client",
            email=sample_client.email,  # Same email
            health_score=75.0
        )
        
        with pytest.raises(ValidationError):
            repo_manager.clients.create(duplicate_client)
            repo_manager.commit()