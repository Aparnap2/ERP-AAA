"""Pydantic schemas for API request/response validation."""

from pydantic import BaseModel, Field, validator
from datetime import datetime, date
from typing import Optional, List
from enum import Enum

from ..models.core import InvoiceStatus, TaskStatus


# Base schemas
class BaseResponse(BaseModel):
    """Base response schema."""
    success: bool = True
    message: Optional[str] = None


class PaginationParams(BaseModel):
    """Pagination parameters."""
    limit: int = Field(default=50, ge=1, le=100)
    offset: int = Field(default=0, ge=0)


class PaginatedResponse(BaseResponse):
    """Paginated response schema."""
    total: int
    limit: int
    offset: int
    has_more: bool


# Client schemas
class ClientCreate(BaseModel):
    """Schema for creating a client."""
    name: str = Field(..., min_length=1, max_length=255)
    email: str = Field(..., regex=r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$')
    health_score: Optional[float] = Field(default=100.0, ge=0, le=100)
    last_contact: Optional[date] = None
    total_revenue: Optional[float] = Field(default=0.0, ge=0)
    
    @validator('email')
    def validate_email_format(cls, v):
        """Validate and normalize email."""
        return v.lower().strip()
    
    class Config:
        schema_extra = {
            "example": {
                "name": "Acme Corporation",
                "email": "contact@acme.com",
                "health_score": 85.0,
                "total_revenue": 15000.0
            }
        }


class ClientUpdate(BaseModel):
    """Schema for updating a client."""
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    email: Optional[str] = Field(None, regex=r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$')
    health_score: Optional[float] = Field(None, ge=0, le=100)
    last_contact: Optional[date] = None
    total_revenue: Optional[float] = Field(None, ge=0)
    
    @validator('email')
    def validate_email_format(cls, v):
        """Validate and normalize email."""
        if v:
            return v.lower().strip()
        return v


class ClientResponse(BaseModel):
    """Schema for client response."""
    id: int
    name: str
    email: str
    health_score: float
    last_contact: Optional[date]
    total_revenue: float
    created_at: datetime
    updated_at: Optional[datetime]
    
    class Config:
        from_attributes = True
        json_encoders = {
            datetime: lambda v: v.isoformat(),
            date: lambda v: v.isoformat()
        }


class ClientListResponse(PaginatedResponse):
    """Schema for client list response."""
    data: List[ClientResponse]


# Invoice schemas
class InvoiceCreate(BaseModel):
    """Schema for creating an invoice."""
    client_id: int = Field(..., gt=0)
    amount: float = Field(..., gt=0)
    due_date: date
    status: Optional[InvoiceStatus] = InvoiceStatus.DRAFT
    created_date: Optional[date] = Field(default_factory=date.today)
    
    @validator('amount')
    def validate_amount(cls, v):
        """Validate amount is positive and reasonable."""
        if v <= 0:
            raise ValueError('Amount must be positive')
        if v > 1000000:  # 1M limit for safety
            raise ValueError('Amount exceeds maximum limit')
        return round(v, 2)
    
    class Config:
        schema_extra = {
            "example": {
                "client_id": 1,
                "amount": 2500.00,
                "due_date": "2024-02-15",
                "status": "sent"
            }
        }


class InvoiceUpdate(BaseModel):
    """Schema for updating an invoice."""
    client_id: Optional[int] = Field(None, gt=0)
    amount: Optional[float] = Field(None, gt=0)
    due_date: Optional[date] = None
    status: Optional[InvoiceStatus] = None
    paid_date: Optional[date] = None
    
    @validator('amount')
    def validate_amount(cls, v):
        """Validate amount if provided."""
        if v is not None:
            if v <= 0:
                raise ValueError('Amount must be positive')
            if v > 1000000:
                raise ValueError('Amount exceeds maximum limit')
            return round(v, 2)
        return v


class InvoiceStatusUpdate(BaseModel):
    """Schema for updating invoice status."""
    status: InvoiceStatus
    paid_date: Optional[date] = None
    
    @validator('paid_date')
    def validate_paid_date(cls, v, values):
        """Validate paid date logic."""
        if values.get('status') == InvoiceStatus.PAID and not v:
            raise ValueError('Paid date required when marking invoice as paid')
        if values.get('status') != InvoiceStatus.PAID and v:
            raise ValueError('Paid date only allowed for paid invoices')
        return v


class InvoiceResponse(BaseModel):
    """Schema for invoice response."""
    id: int
    client_id: int
    amount: float
    due_date: date
    status: InvoiceStatus
    created_date: date
    paid_date: Optional[date]
    created_at: datetime
    updated_at: Optional[datetime]
    is_overdue: bool
    days_overdue: int
    
    class Config:
        from_attributes = True
        json_encoders = {
            datetime: lambda v: v.isoformat(),
            date: lambda v: v.isoformat()
        }


class InvoiceListResponse(PaginatedResponse):
    """Schema for invoice list response."""
    data: List[InvoiceResponse]


# Task schemas
class TaskCreate(BaseModel):
    """Schema for creating a task."""
    title: str = Field(..., min_length=1, max_length=500)
    description: Optional[str] = Field(None, max_length=2000)
    client_id: Optional[int] = Field(None, gt=0)
    priority_score: Optional[float] = Field(default=0.0, ge=0, le=100)
    due_date: Optional[date] = None
    status: Optional[TaskStatus] = TaskStatus.TODO
    created_by: Optional[str] = Field(default="user", max_length=100)
    estimated_hours: Optional[float] = Field(None, gt=0)
    
    class Config:
        schema_extra = {
            "example": {
                "title": "Review client proposal",
                "description": "Review and provide feedback on the Q1 proposal",
                "client_id": 1,
                "due_date": "2024-02-10",
                "estimated_hours": 2.5
            }
        }


class TaskUpdate(BaseModel):
    """Schema for updating a task."""
    title: Optional[str] = Field(None, min_length=1, max_length=500)
    description: Optional[str] = Field(None, max_length=2000)
    client_id: Optional[int] = Field(None, gt=0)
    priority_score: Optional[float] = Field(None, ge=0, le=100)
    due_date: Optional[date] = None
    status: Optional[TaskStatus] = None
    estimated_hours: Optional[float] = Field(None, gt=0)


class TaskStatusUpdate(BaseModel):
    """Schema for updating task status."""
    status: TaskStatus


class TaskPriorityUpdate(BaseModel):
    """Schema for updating task priority."""
    priority_score: float = Field(..., ge=0, le=100)


class TaskResponse(BaseModel):
    """Schema for task response."""
    id: int
    title: str
    description: Optional[str]
    client_id: Optional[int]
    priority_score: float
    due_date: Optional[date]
    status: TaskStatus
    created_by: str
    estimated_hours: Optional[float]
    created_at: datetime
    updated_at: Optional[datetime]
    is_overdue: bool
    days_until_due: Optional[int]
    
    class Config:
        from_attributes = True
        json_encoders = {
            datetime: lambda v: v.isoformat(),
            date: lambda v: v.isoformat()
        }


class TaskListResponse(PaginatedResponse):
    """Schema for task list response."""
    data: List[TaskResponse]


# Filter schemas
class ClientFilter(BaseModel):
    """Schema for client filtering."""
    health_score_min: Optional[float] = Field(None, ge=0, le=100)
    health_score_max: Optional[float] = Field(None, ge=0, le=100)
    revenue_min: Optional[float] = Field(None, ge=0)
    revenue_max: Optional[float] = Field(None, ge=0)
    has_contact_since: Optional[date] = None


class InvoiceFilter(BaseModel):
    """Schema for invoice filtering."""
    client_id: Optional[int] = Field(None, gt=0)
    status: Optional[InvoiceStatus] = None
    amount_min: Optional[float] = Field(None, ge=0)
    amount_max: Optional[float] = Field(None, ge=0)
    due_date_from: Optional[date] = None
    due_date_to: Optional[date] = None
    overdue_only: Optional[bool] = False


class TaskFilter(BaseModel):
    """Schema for task filtering."""
    client_id: Optional[int] = Field(None, gt=0)
    status: Optional[TaskStatus] = None
    priority_min: Optional[float] = Field(None, ge=0, le=100)
    priority_max: Optional[float] = Field(None, ge=0, le=100)
    due_date_from: Optional[date] = None
    due_date_to: Optional[date] = None
    overdue_only: Optional[bool] = False
    created_by: Optional[str] = None


# Statistics schemas
class ClientStats(BaseModel):
    """Client statistics schema."""
    total_clients: int
    at_risk_clients: int
    high_value_clients: int
    average_health_score: float


class InvoiceStats(BaseModel):
    """Invoice statistics schema."""
    total_invoices: int
    overdue_invoices: int
    total_amount: float
    overdue_amount: float
    paid_amount: float


class TaskStats(BaseModel):
    """Task statistics schema."""
    total_tasks: int
    completed_tasks: int
    overdue_tasks: int
    high_priority_tasks: int
    average_priority_score: float


class DashboardStats(BaseModel):
    """Dashboard statistics schema."""
    clients: ClientStats
    invoices: InvoiceStats
    tasks: TaskStats


# Error schemas
class ErrorResponse(BaseModel):
    """Error response schema."""
    success: bool = False
    error: str
    error_code: str
    details: Optional[dict] = None