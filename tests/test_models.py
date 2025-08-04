"""Unit tests for data models."""

import pytest
from datetime import date, datetime, timedelta
from pydantic import ValidationError

from ai_erp.models.core import (
    Client, Invoice, Task, EmailInsight,
    InvoiceStatus, TaskStatus
)


class TestClient:
    """Test cases for Client model."""
    
    def test_client_creation_valid(self):
        """Test creating a valid client."""
        client = Client(
            name="Test Client",
            email="test@example.com"
        )
        
        assert client.name == "Test Client"
        assert client.email == "test@example.com"
        assert client.health_score == 100.0
        assert client.total_revenue == 0.0
        assert client.last_contact is None
        assert isinstance(client.created_at, datetime)
    
    def test_client_email_validation(self):
        """Test email validation."""
        # Valid email
        client = Client(name="Test", email="valid@example.com")
        assert client.email == "valid@example.com"
        
        # Email should be lowercase
        client = Client(name="Test", email="UPPER@EXAMPLE.COM")
        assert client.email == "upper@example.com"
        
        # Invalid email formats
        with pytest.raises(ValidationError):
            Client(name="Test", email="invalid-email")
        
        with pytest.raises(ValidationError):
            Client(name="Test", email="@example.com")
        
        with pytest.raises(ValidationError):
            Client(name="Test", email="test@")
    
    def test_client_health_score_validation(self):
        """Test health score validation."""
        # Valid health scores
        client = Client(name="Test", email="test@example.com", health_score=50.0)
        assert client.health_score == 50.0
        
        client = Client(name="Test", email="test@example.com", health_score=0.0)
        assert client.health_score == 0.0
        
        client = Client(name="Test", email="test@example.com", health_score=100.0)
        assert client.health_score == 100.0
        
        # Invalid health scores
        with pytest.raises(ValidationError):
            Client(name="Test", email="test@example.com", health_score=-1.0)
        
        with pytest.raises(ValidationError):
            Client(name="Test", email="test@example.com", health_score=101.0)
    
    def test_client_name_validation(self):
        """Test name validation."""
        # Valid name
        client = Client(name="Valid Name", email="test@example.com")
        assert client.name == "Valid Name"
        
        # Empty name should fail
        with pytest.raises(ValidationError):
            Client(name="", email="test@example.com")
    
    def test_client_total_revenue_validation(self):
        """Test total revenue validation."""
        # Valid revenue
        client = Client(name="Test", email="test@example.com", total_revenue=1000.0)
        assert client.total_revenue == 1000.0
        
        # Negative revenue should fail
        with pytest.raises(ValidationError):
            Client(name="Test", email="test@example.com", total_revenue=-100.0)


class TestInvoice:
    """Test cases for Invoice model."""
    
    def test_invoice_creation_valid(self):
        """Test creating a valid invoice."""
        invoice = Invoice(
            client_id=1,
            amount=1000.0,
            due_date=date.today() + timedelta(days=30)
        )
        
        assert invoice.client_id == 1
        assert invoice.amount == 1000.0
        assert invoice.status == InvoiceStatus.DRAFT
        assert isinstance(invoice.created_date, date)
        assert isinstance(invoice.created_at, datetime)
    
    def test_invoice_amount_validation(self):
        """Test amount validation."""
        # Valid amount
        invoice = Invoice(client_id=1, amount=100.50, due_date=date.today())
        assert invoice.amount == 100.50
        
        # Zero amount should fail
        with pytest.raises(ValidationError):
            Invoice(client_id=1, amount=0.0, due_date=date.today())
        
        # Negative amount should fail
        with pytest.raises(ValidationError):
            Invoice(client_id=1, amount=-100.0, due_date=date.today())
    
    def test_invoice_status_validation(self):
        """Test status validation."""
        # Valid statuses
        for status in InvoiceStatus:
            invoice = Invoice(
                client_id=1,
                amount=100.0,
                due_date=date.today(),
                status=status
            )
            assert invoice.status == status
    
    def test_invoice_paid_date_validation(self):
        """Test paid date validation logic."""
        today = date.today()
        yesterday = today - timedelta(days=1)
        
        # Paid date cannot be before created date
        with pytest.raises(ValidationError):
            Invoice(
                client_id=1,
                amount=100.0,
                due_date=today,
                created_date=today,
                paid_date=yesterday
            )
    
    def test_invoice_status_paid_date_consistency(self):
        """Test status and paid_date consistency."""
        today = date.today()
        
        # Paid invoice must have paid_date
        with pytest.raises(ValidationError):
            Invoice(
                client_id=1,
                amount=100.0,
                due_date=today,
                status=InvoiceStatus.PAID,
                paid_date=None
            )
        
        # Non-paid invoice cannot have paid_date
        with pytest.raises(ValidationError):
            Invoice(
                client_id=1,
                amount=100.0,
                due_date=today,
                status=InvoiceStatus.DRAFT,
                paid_date=today
            )
    
    def test_invoice_is_overdue_property(self):
        """Test is_overdue property."""
        yesterday = date.today() - timedelta(days=1)
        tomorrow = date.today() + timedelta(days=1)
        
        # Overdue invoice
        invoice = Invoice(
            client_id=1,
            amount=100.0,
            due_date=yesterday,
            status=InvoiceStatus.SENT
        )
        assert invoice.is_overdue is True
        
        # Not overdue (future due date)
        invoice = Invoice(
            client_id=1,
            amount=100.0,
            due_date=tomorrow,
            status=InvoiceStatus.SENT
        )
        assert invoice.is_overdue is False
        
        # Paid invoice is never overdue
        invoice = Invoice(
            client_id=1,
            amount=100.0,
            due_date=yesterday,
            status=InvoiceStatus.PAID,
            paid_date=date.today()
        )
        assert invoice.is_overdue is False
    
    def test_invoice_days_overdue_property(self):
        """Test days_overdue property."""
        yesterday = date.today() - timedelta(days=1)
        two_days_ago = date.today() - timedelta(days=2)
        tomorrow = date.today() + timedelta(days=1)
        
        # Overdue by 1 day
        invoice = Invoice(
            client_id=1,
            amount=100.0,
            due_date=yesterday,
            status=InvoiceStatus.SENT
        )
        assert invoice.days_overdue == 1
        
        # Overdue by 2 days
        invoice = Invoice(
            client_id=1,
            amount=100.0,
            due_date=two_days_ago,
            status=InvoiceStatus.SENT
        )
        assert invoice.days_overdue == 2
        
        # Not overdue
        invoice = Invoice(
            client_id=1,
            amount=100.0,
            due_date=tomorrow,
            status=InvoiceStatus.SENT
        )
        assert invoice.days_overdue == 0


class TestTask:
    """Test cases for Task model."""
    
    def test_task_creation_valid(self):
        """Test creating a valid task."""
        task = Task(title="Test Task")
        
        assert task.title == "Test Task"
        assert task.description is None
        assert task.client_id is None
        assert task.priority_score == 0.0
        assert task.due_date is None
        assert task.status == TaskStatus.TODO
        assert task.created_by == "user"
        assert task.estimated_hours is None
        assert isinstance(task.created_at, datetime)
    
    def test_task_title_validation(self):
        """Test title validation."""
        # Valid title
        task = Task(title="Valid Task Title")
        assert task.title == "Valid Task Title"
        
        # Empty title should fail
        with pytest.raises(ValidationError):
            Task(title="")
        
        # Very long title should fail
        with pytest.raises(ValidationError):
            Task(title="x" * 501)
    
    def test_task_priority_score_validation(self):
        """Test priority score validation."""
        # Valid priority scores
        task = Task(title="Test", priority_score=50.0)
        assert task.priority_score == 50.0
        
        task = Task(title="Test", priority_score=0.0)
        assert task.priority_score == 0.0
        
        task = Task(title="Test", priority_score=100.0)
        assert task.priority_score == 100.0
        
        # Invalid priority scores
        with pytest.raises(ValidationError):
            Task(title="Test", priority_score=-1.0)
        
        with pytest.raises(ValidationError):
            Task(title="Test", priority_score=101.0)
    
    def test_task_estimated_hours_validation(self):
        """Test estimated hours validation."""
        # Valid estimated hours
        task = Task(title="Test", estimated_hours=2.5)
        assert task.estimated_hours == 2.5
        
        # Zero or negative hours should fail
        with pytest.raises(ValidationError):
            Task(title="Test", estimated_hours=0.0)
        
        with pytest.raises(ValidationError):
            Task(title="Test", estimated_hours=-1.0)
    
    def test_task_status_validation(self):
        """Test status validation."""
        # Valid statuses
        for status in TaskStatus:
            task = Task(title="Test", status=status)
            assert task.status == status
    
    def test_task_is_overdue_property(self):
        """Test is_overdue property."""
        yesterday = date.today() - timedelta(days=1)
        tomorrow = date.today() + timedelta(days=1)
        
        # Overdue task
        task = Task(
            title="Test",
            due_date=yesterday,
            status=TaskStatus.TODO
        )
        assert task.is_overdue is True
        
        # Not overdue (future due date)
        task = Task(
            title="Test",
            due_date=tomorrow,
            status=TaskStatus.TODO
        )
        assert task.is_overdue is False
        
        # Completed task is never overdue
        task = Task(
            title="Test",
            due_date=yesterday,
            status=TaskStatus.COMPLETED
        )
        assert task.is_overdue is False
        
        # Task without due date is never overdue
        task = Task(title="Test", status=TaskStatus.TODO)
        assert task.is_overdue is False
    
    def test_task_days_until_due_property(self):
        """Test days_until_due property."""
        yesterday = date.today() - timedelta(days=1)
        tomorrow = date.today() + timedelta(days=1)
        
        # Due tomorrow
        task = Task(title="Test", due_date=tomorrow)
        assert task.days_until_due == 1
        
        # Due yesterday (negative)
        task = Task(title="Test", due_date=yesterday)
        assert task.days_until_due == -1
        
        # No due date
        task = Task(title="Test")
        assert task.days_until_due is None


class TestEmailInsight:
    """Test cases for EmailInsight model."""
    
    def test_email_insight_creation_valid(self):
        """Test creating a valid email insight."""
        insight = EmailInsight(
            client_id=1,
            sentiment_score=0.5,
            urgency_level=3
        )
        
        assert insight.client_id == 1
        assert insight.sentiment_score == 0.5
        assert insight.urgency_level == 3
        assert insight.action_items == []
        assert isinstance(insight.processed_at, datetime)
    
    def test_email_insight_sentiment_validation(self):
        """Test sentiment score validation."""
        # Valid sentiment scores
        insight = EmailInsight(client_id=1, sentiment_score=0.0, urgency_level=1)
        assert insight.sentiment_score == 0.0
        
        insight = EmailInsight(client_id=1, sentiment_score=1.0, urgency_level=1)
        assert insight.sentiment_score == 1.0
        
        insight = EmailInsight(client_id=1, sentiment_score=-1.0, urgency_level=1)
        assert insight.sentiment_score == -1.0
        
        # Invalid sentiment scores
        with pytest.raises(ValidationError):
            EmailInsight(client_id=1, sentiment_score=1.1, urgency_level=1)
        
        with pytest.raises(ValidationError):
            EmailInsight(client_id=1, sentiment_score=-1.1, urgency_level=1)
    
    def test_email_insight_urgency_validation(self):
        """Test urgency level validation."""
        # Valid urgency levels
        for level in range(1, 6):
            insight = EmailInsight(client_id=1, sentiment_score=0.0, urgency_level=level)
            assert insight.urgency_level == level
        
        # Invalid urgency levels
        with pytest.raises(ValidationError):
            EmailInsight(client_id=1, sentiment_score=0.0, urgency_level=0)
        
        with pytest.raises(ValidationError):
            EmailInsight(client_id=1, sentiment_score=0.0, urgency_level=6)
    
    def test_email_insight_action_items_validation(self):
        """Test action items validation."""
        # Valid action items
        insight = EmailInsight(
            client_id=1,
            sentiment_score=0.0,
            urgency_level=1,
            action_items=["Task 1", "Task 2"]
        )
        assert insight.action_items == ["Task 1", "Task 2"]
        
        # Empty strings should be filtered out
        insight = EmailInsight(
            client_id=1,
            sentiment_score=0.0,
            urgency_level=1,
            action_items=["Task 1", "", "  ", "Task 2"]
        )
        assert insight.action_items == ["Task 1", "Task 2"]
        
        # Too many action items should fail
        with pytest.raises(ValidationError):
            EmailInsight(
                client_id=1,
                sentiment_score=0.0,
                urgency_level=1,
                action_items=[f"Task {i}" for i in range(11)]
            )