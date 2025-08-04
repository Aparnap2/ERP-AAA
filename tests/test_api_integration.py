"""Integration tests for the FastAPI backend."""

import pytest
import json
from datetime import date, timedelta
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from ai_erp.api.main import app
from ai_erp.database.base import Base
from ai_erp.database.engine import get_session
from ai_erp.models.core import InvoiceStatus, TaskStatus


# Test database setup
SQLALCHEMY_DATABASE_URL = "sqlite:///./test.db"
engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def override_get_session():
    """Override database session for testing."""
    try:
        db = TestingSessionLocal()
        yield db
    finally:
        db.close()


app.dependency_overrides[get_session] = override_get_session


@pytest.fixture(scope="function")
def test_client():
    """Create test client with fresh database."""
    # Create tables
    Base.metadata.create_all(bind=engine)
    
    client = TestClient(app)
    yield client
    
    # Clean up
    Base.metadata.drop_all(bind=engine)


@pytest.fixture
def auth_headers():
    """Authentication headers for API requests."""
    return {"Authorization": "Bearer dev-api-key-12345"}


@pytest.fixture
def sample_client_data():
    """Sample client data for testing."""
    return {
        "name": "Test Client Corp",
        "email": "test@client.com",
        "health_score": 85.0,
        "total_revenue": 15000.0
    }


@pytest.fixture
def sample_invoice_data():
    """Sample invoice data for testing."""
    return {
        "client_id": 1,
        "amount": 2500.00,
        "due_date": (date.today() + timedelta(days=30)).isoformat(),
        "status": "sent"
    }


@pytest.fixture
def sample_task_data():
    """Sample task data for testing."""
    return {
        "title": "Review client proposal",
        "description": "Review and provide feedback on Q1 proposal",
        "client_id": 1,
        "due_date": (date.today() + timedelta(days=7)).isoformat(),
        "estimated_hours": 2.5
    }


class TestHealthAndRoot:
    """Test health check and root endpoints."""
    
    def test_health_check(self, test_client):
        """Test health check endpoint."""
        response = test_client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] in ["healthy", "unhealthy"]
        assert "database" in data
        assert "version" in data
    
    def test_root_endpoint(self, test_client):
        """Test root endpoint."""
        response = test_client.get("/")
        assert response.status_code == 200
        data = response.json()
        assert data["message"] == "AI-Powered ERP API"
        assert data["version"] == "1.0.0"
        assert data["docs"] == "/docs"


class TestClientAPI:
    """Test client management endpoints."""
    
    def test_create_client(self, test_client, auth_headers, sample_client_data):
        """Test creating a new client."""
        response = test_client.post("/api/clients/", json=sample_client_data, headers=auth_headers)
        assert response.status_code == 201
        
        data = response.json()
        assert data["name"] == sample_client_data["name"]
        assert data["email"] == sample_client_data["email"]
        assert data["health_score"] == sample_client_data["health_score"]
        assert data["total_revenue"] == sample_client_data["total_revenue"]
        assert "id" in data
        assert "created_at" in data
    
    def test_create_client_duplicate_email(self, test_client, auth_headers, sample_client_data):
        """Test creating client with duplicate email fails."""
        # Create first client
        test_client.post("/api/clients/", json=sample_client_data, headers=auth_headers)
        
        # Try to create duplicate
        response = test_client.post("/api/clients/", json=sample_client_data, headers=auth_headers)
        assert response.status_code == 400
        assert "already exists" in response.json()["error"]
    
    def test_get_client(self, test_client, auth_headers, sample_client_data):
        """Test getting a specific client."""
        # Create client
        create_response = test_client.post("/api/clients/", json=sample_client_data, headers=auth_headers)
        client_id = create_response.json()["id"]
        
        # Get client
        response = test_client.get(f"/api/clients/{client_id}", headers=auth_headers)
        assert response.status_code == 200
        
        data = response.json()
        assert data["id"] == client_id
        assert data["name"] == sample_client_data["name"]
    
    def test_get_nonexistent_client(self, test_client, auth_headers):
        """Test getting non-existent client returns 404."""
        response = test_client.get("/api/clients/999", headers=auth_headers)
        assert response.status_code == 404
        assert "not found" in response.json()["error"]
    
    def test_list_clients(self, test_client, auth_headers, sample_client_data):
        """Test listing clients."""
        # Create multiple clients
        for i in range(3):
            client_data = sample_client_data.copy()
            client_data["email"] = f"test{i}@client.com"
            client_data["name"] = f"Test Client {i}"
            test_client.post("/api/clients/", json=client_data, headers=auth_headers)
        
        # List clients
        response = test_client.get("/api/clients/", headers=auth_headers)
        assert response.status_code == 200
        
        data = response.json()
        assert data["total"] == 3
        assert len(data["data"]) == 3
        assert data["limit"] == 50
        assert data["offset"] == 0
    
    def test_update_client(self, test_client, auth_headers, sample_client_data):
        """Test updating a client."""
        # Create client
        create_response = test_client.post("/api/clients/", json=sample_client_data, headers=auth_headers)
        client_id = create_response.json()["id"]
        
        # Update client
        update_data = {"name": "Updated Client Name", "health_score": 90.0}
        response = test_client.put(f"/api/clients/{client_id}", json=update_data, headers=auth_headers)
        assert response.status_code == 200
        
        data = response.json()
        assert data["name"] == "Updated Client Name"
        assert data["health_score"] == 90.0
        assert data["email"] == sample_client_data["email"]  # Unchanged
    
    def test_delete_client(self, test_client, auth_headers, sample_client_data):
        """Test deleting a client."""
        # Create client
        create_response = test_client.post("/api/clients/", json=sample_client_data, headers=auth_headers)
        client_id = create_response.json()["id"]
        
        # Delete client
        response = test_client.delete(f"/api/clients/{client_id}", headers=auth_headers)
        assert response.status_code == 204
        
        # Verify client is deleted
        get_response = test_client.get(f"/api/clients/{client_id}", headers=auth_headers)
        assert get_response.status_code == 404
    
    def test_client_stats(self, test_client, auth_headers, sample_client_data):
        """Test client statistics endpoint."""
        # Create clients with different health scores
        for i, health_score in enumerate([95.0, 65.0, 45.0]):
            client_data = sample_client_data.copy()
            client_data["email"] = f"test{i}@client.com"
            client_data["health_score"] = health_score
            client_data["total_revenue"] = 15000.0 if i == 0 else 5000.0
            test_client.post("/api/clients/", json=client_data, headers=auth_headers)
        
        # Get stats
        response = test_client.get("/api/clients/stats/overview", headers=auth_headers)
        assert response.status_code == 200
        
        data = response.json()
        assert data["total_clients"] == 3
        assert data["at_risk_clients"] == 2  # health < 70
        assert data["high_value_clients"] == 1  # revenue >= 10000
        assert isinstance(data["average_health_score"], float)


class TestInvoiceAPI:
    """Test invoice management endpoints."""
    
    def test_create_invoice(self, test_client, auth_headers, sample_client_data, sample_invoice_data):
        """Test creating a new invoice."""
        # Create client first
        client_response = test_client.post("/api/clients/", json=sample_client_data, headers=auth_headers)
        client_id = client_response.json()["id"]
        sample_invoice_data["client_id"] = client_id
        
        # Create invoice
        response = test_client.post("/api/invoices/", json=sample_invoice_data, headers=auth_headers)
        assert response.status_code == 201
        
        data = response.json()
        assert data["client_id"] == client_id
        assert data["amount"] == sample_invoice_data["amount"]
        assert data["status"] == sample_invoice_data["status"]
        assert "id" in data
        assert "is_overdue" in data
        assert "days_overdue" in data
    
    def test_create_invoice_invalid_client(self, test_client, auth_headers, sample_invoice_data):
        """Test creating invoice with invalid client fails."""
        sample_invoice_data["client_id"] = 999
        
        response = test_client.post("/api/invoices/", json=sample_invoice_data, headers=auth_headers)
        assert response.status_code == 404
        assert "not found" in response.json()["error"]
    
    def test_get_overdue_invoices(self, test_client, auth_headers, sample_client_data):
        """Test getting overdue invoices."""
        # Create client
        client_response = test_client.post("/api/clients/", json=sample_client_data, headers=auth_headers)
        client_id = client_response.json()["id"]
        
        # Create overdue invoice
        overdue_invoice = {
            "client_id": client_id,
            "amount": 1000.00,
            "due_date": (date.today() - timedelta(days=5)).isoformat(),
            "status": "sent"
        }
        test_client.post("/api/invoices/", json=overdue_invoice, headers=auth_headers)
        
        # Create current invoice
        current_invoice = {
            "client_id": client_id,
            "amount": 2000.00,
            "due_date": (date.today() + timedelta(days=30)).isoformat(),
            "status": "sent"
        }
        test_client.post("/api/invoices/", json=current_invoice, headers=auth_headers)
        
        # Get overdue invoices
        response = test_client.get("/api/invoices/overdue", headers=auth_headers)
        assert response.status_code == 200
        
        data = response.json()
        assert len(data) == 1
        assert data[0]["amount"] == 1000.00
        assert data[0]["is_overdue"] is True
    
    def test_update_invoice_status(self, test_client, auth_headers, sample_client_data, sample_invoice_data):
        """Test updating invoice status."""
        # Create client and invoice
        client_response = test_client.post("/api/clients/", json=sample_client_data, headers=auth_headers)
        client_id = client_response.json()["id"]
        sample_invoice_data["client_id"] = client_id
        
        invoice_response = test_client.post("/api/invoices/", json=sample_invoice_data, headers=auth_headers)
        invoice_id = invoice_response.json()["id"]
        
        # Update status to paid
        status_update = {
            "status": "paid",
            "paid_date": date.today().isoformat()
        }
        response = test_client.patch(f"/api/invoices/{invoice_id}/status", json=status_update, headers=auth_headers)
        assert response.status_code == 200
        
        data = response.json()
        assert data["status"] == "paid"
        assert data["paid_date"] == date.today().isoformat()
    
    def test_invoice_stats(self, test_client, auth_headers, sample_client_data):
        """Test invoice statistics endpoint."""
        # Create client
        client_response = test_client.post("/api/clients/", json=sample_client_data, headers=auth_headers)
        client_id = client_response.json()["id"]
        
        # Create invoices with different statuses
        invoices = [
            {"amount": 1000.00, "status": "paid", "due_date": (date.today() - timedelta(days=10)).isoformat()},
            {"amount": 2000.00, "status": "sent", "due_date": (date.today() - timedelta(days=5)).isoformat()},  # Overdue
            {"amount": 1500.00, "status": "sent", "due_date": (date.today() + timedelta(days=30)).isoformat()},
        ]
        
        for invoice_data in invoices:
            invoice_data["client_id"] = client_id
            test_client.post("/api/invoices/", json=invoice_data, headers=auth_headers)
        
        # Get stats
        response = test_client.get("/api/invoices/stats/overview", headers=auth_headers)
        assert response.status_code == 200
        
        data = response.json()
        assert data["total_invoices"] == 3
        assert data["overdue_invoices"] == 1
        assert data["total_amount"] == 4500.00
        assert data["overdue_amount"] == 2000.00
        assert data["paid_amount"] == 1000.00


class TestTaskAPI:
    """Test task management endpoints."""
    
    def test_create_task(self, test_client, auth_headers, sample_client_data, sample_task_data):
        """Test creating a new task."""
        # Create client first
        client_response = test_client.post("/api/clients/", json=sample_client_data, headers=auth_headers)
        client_id = client_response.json()["id"]
        sample_task_data["client_id"] = client_id
        
        # Create task
        response = test_client.post("/api/tasks/", json=sample_task_data, headers=auth_headers)
        assert response.status_code == 201
        
        data = response.json()
        assert data["title"] == sample_task_data["title"]
        assert data["client_id"] == client_id
        assert data["status"] == "todo"
        assert "id" in data
        assert "is_overdue" in data
        assert "days_until_due" in data
    
    def test_create_task_without_client(self, test_client, auth_headers, sample_task_data):
        """Test creating task without client."""
        sample_task_data.pop("client_id", None)
        
        response = test_client.post("/api/tasks/", json=sample_task_data, headers=auth_headers)
        assert response.status_code == 201
        
        data = response.json()
        assert data["client_id"] is None
        assert data["title"] == sample_task_data["title"]
    
    def test_get_high_priority_tasks(self, test_client, auth_headers, sample_client_data):
        """Test getting high priority tasks."""
        # Create client
        client_response = test_client.post("/api/clients/", json=sample_client_data, headers=auth_headers)
        client_id = client_response.json()["id"]
        
        # Create tasks with different priorities
        tasks = [
            {"title": "High Priority Task 1", "priority_score": 95.0, "client_id": client_id},
            {"title": "Medium Priority Task", "priority_score": 50.0, "client_id": client_id},
            {"title": "High Priority Task 2", "priority_score": 85.0, "client_id": client_id},
            {"title": "Low Priority Task", "priority_score": 20.0, "client_id": client_id},
        ]
        
        for task_data in tasks:
            test_client.post("/api/tasks/", json=task_data, headers=auth_headers)
        
        # Get high priority tasks
        response = test_client.get("/api/tasks/high-priority?limit=2", headers=auth_headers)
        assert response.status_code == 200
        
        data = response.json()
        assert len(data) == 2
        assert data[0]["priority_score"] >= data[1]["priority_score"]  # Sorted by priority
        assert all(task["status"] != "completed" for task in data)
    
    def test_update_task_priority(self, test_client, auth_headers, sample_task_data):
        """Test updating task priority."""
        # Create task
        response = test_client.post("/api/tasks/", json=sample_task_data, headers=auth_headers)
        task_id = response.json()["id"]
        
        # Update priority
        priority_update = {"priority_score": 75.0}
        response = test_client.patch(f"/api/tasks/{task_id}/priority", json=priority_update, headers=auth_headers)
        assert response.status_code == 200
        
        data = response.json()
        assert data["priority_score"] == 75.0
    
    def test_update_task_status(self, test_client, auth_headers, sample_task_data):
        """Test updating task status."""
        # Create task
        response = test_client.post("/api/tasks/", json=sample_task_data, headers=auth_headers)
        task_id = response.json()["id"]
        
        # Update status
        status_update = {"status": "completed"}
        response = test_client.patch(f"/api/tasks/{task_id}/status", json=status_update, headers=auth_headers)
        assert response.status_code == 200
        
        data = response.json()
        assert data["status"] == "completed"
    
    def test_get_overdue_tasks(self, test_client, auth_headers, sample_client_data):
        """Test getting overdue tasks."""
        # Create client
        client_response = test_client.post("/api/clients/", json=sample_client_data, headers=auth_headers)
        client_id = client_response.json()["id"]
        
        # Create overdue task
        overdue_task = {
            "title": "Overdue Task",
            "client_id": client_id,
            "due_date": (date.today() - timedelta(days=3)).isoformat(),
            "status": "todo"
        }
        test_client.post("/api/tasks/", json=overdue_task, headers=auth_headers)
        
        # Create current task
        current_task = {
            "title": "Current Task",
            "client_id": client_id,
            "due_date": (date.today() + timedelta(days=7)).isoformat(),
            "status": "todo"
        }
        test_client.post("/api/tasks/", json=current_task, headers=auth_headers)
        
        # Get overdue tasks
        response = test_client.get("/api/tasks/overdue", headers=auth_headers)
        assert response.status_code == 200
        
        data = response.json()
        assert len(data) == 1
        assert data[0]["title"] == "Overdue Task"
        assert data[0]["is_overdue"] is True


class TestAuthentication:
    """Test authentication and authorization."""
    
    def test_no_auth_header(self, test_client, sample_client_data):
        """Test request without authentication fails."""
        response = test_client.post("/api/clients/", json=sample_client_data)
        assert response.status_code == 401
        assert "Authentication required" in response.json()["detail"]
    
    def test_invalid_auth_token(self, test_client, sample_client_data):
        """Test request with invalid token fails."""
        headers = {"Authorization": "Bearer invalid-token"}
        response = test_client.post("/api/clients/", json=sample_client_data, headers=headers)
        assert response.status_code == 401
        assert "Invalid authentication" in response.json()["detail"]
    
    def test_valid_auth_token(self, test_client, auth_headers, sample_client_data):
        """Test request with valid token succeeds."""
        response = test_client.post("/api/clients/", json=sample_client_data, headers=auth_headers)
        assert response.status_code == 201
    
    def test_auth_via_query_param(self, test_client, sample_client_data):
        """Test authentication via query parameter (development mode)."""
        response = test_client.post("/api/clients/?api_key=dev-api-key-12345", json=sample_client_data)
        assert response.status_code == 201


class TestErrorHandling:
    """Test error handling and validation."""
    
    def test_validation_error(self, test_client, auth_headers):
        """Test validation error handling."""
        invalid_client = {
            "name": "",  # Invalid: empty name
            "email": "invalid-email"  # Invalid: bad email format
        }
        
        response = test_client.post("/api/clients/", json=invalid_client, headers=auth_headers)
        assert response.status_code == 422
        assert "Validation failed" in response.json()["error"]
    
    def test_404_error(self, test_client, auth_headers):
        """Test 404 error handling."""
        response = test_client.get("/api/clients/999", headers=auth_headers)
        assert response.status_code == 404
        assert "not found" in response.json()["error"]
    
    def test_business_logic_error(self, test_client, auth_headers, sample_client_data):
        """Test business logic error handling."""
        # Create client and paid invoice
        client_response = test_client.post("/api/clients/", json=sample_client_data, headers=auth_headers)
        client_id = client_response.json()["id"]
        
        invoice_data = {
            "client_id": client_id,
            "amount": 1000.00,
            "due_date": date.today().isoformat(),
            "status": "paid"
        }
        invoice_response = test_client.post("/api/invoices/", json=invoice_data, headers=auth_headers)
        invoice_id = invoice_response.json()["id"]
        
        # Try to delete paid invoice (should fail)
        response = test_client.delete(f"/api/invoices/{invoice_id}", headers=auth_headers)
        assert response.status_code == 400
        assert "Cannot delete paid invoices" in response.json()["error"]


if __name__ == "__main__":
    pytest.main([__file__, "-v"])