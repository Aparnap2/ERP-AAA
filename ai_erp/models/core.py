"""Core data models for the AI ERP system."""

from pydantic import BaseModel, Field, validator
from datetime import datetime, date
from enum import Enum
from typing import Optional, List
import json


class InvoiceStatus(str, Enum):
    """Invoice status enumeration."""
    DRAFT = "draft"
    SENT = "sent"
    OVERDUE = "overdue"
    PAID = "paid"


class TaskStatus(str, Enum):
    """Task status enumeration."""
    TODO = "todo"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"


class Client(BaseModel):
    """Client data model with health tracking."""
    
    id: Optional[int] = None
    name: str = Field(..., min_length=1, max_length=255)
    email: str = Field(..., regex=r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$')
    health_score: float = Field(default=100.0, ge=0, le=100)
    last_contact: Optional[date] = None
    total_revenue: float = Field(default=0.0, ge=0)
    created_at: datetime = Field(default_factory=datetime.now)
    updated_at: Optional[datetime] = None
    
    @validator('email')
    def validate_email_format(cls, v):
        """Validate email format."""
        if not v or '@' not in v:
            raise ValueError('Invalid email format')
        return v.lower()
    
    @validator('health_score')
    def validate_health_score_range(cls, v):
        """Ensure health score is within valid range."""
        if v < 0 or v > 100:
            raise ValueError('Health score must be between 0 and 100')
        return round(v, 2)
    
    class Config:
        """Pydantic configuration."""
        validate_assignment = True
        use_enum_values = True
        json_encoders = {
            datetime: lambda v: v.isoformat(),
            date: lambda v: v.isoformat()
        }


class Invoice(BaseModel):
    """Invoice data model with status tracking."""
    
    id: Optional[int] = None
    client_id: int = Field(..., gt=0)
    amount: float = Field(..., gt=0)
    due_date: date
    status: InvoiceStatus = InvoiceStatus.DRAFT
    created_date: date = Field(default_factory=date.today)
    paid_date: Optional[date] = None
    created_at: datetime = Field(default_factory=datetime.now)
    updated_at: Optional[datetime] = None
    
    @validator('amount')
    def validate_positive_amount(cls, v):
        """Ensure amount is positive."""
        if v <= 0:
            raise ValueError('Invoice amount must be positive')
        return round(v, 2)
    
    @validator('paid_date')
    def validate_paid_date_logic(cls, v, values):
        """Validate paid date logic."""
        if v and 'created_date' in values:
            if v < values['created_date']:
                raise ValueError('Paid date cannot be before created date')
        return v
    
    @validator('status')
    def validate_status_paid_date_consistency(cls, v, values):
        """Ensure status and paid_date are consistent."""
        if v == InvoiceStatus.PAID and 'paid_date' in values and not values['paid_date']:
            raise ValueError('Paid invoices must have a paid_date')
        if v != InvoiceStatus.PAID and 'paid_date' in values and values['paid_date']:
            raise ValueError('Only paid invoices can have a paid_date')
        return v
    
    @property
    def is_overdue(self) -> bool:
        """Check if invoice is overdue."""
        return self.status != InvoiceStatus.PAID and self.due_date < date.today()
    
    @property
    def days_overdue(self) -> int:
        """Calculate days overdue."""
        if not self.is_overdue:
            return 0
        return (date.today() - self.due_date).days
    
    class Config:
        """Pydantic configuration."""
        validate_assignment = True
        use_enum_values = True
        json_encoders = {
            datetime: lambda v: v.isoformat(),
            date: lambda v: v.isoformat()
        }


class Task(BaseModel):
    """Task data model with AI-calculated priorities."""
    
    id: Optional[int] = None
    title: str = Field(..., min_length=1, max_length=500)
    description: Optional[str] = Field(None, max_length=2000)
    client_id: Optional[int] = Field(None, gt=0)
    priority_score: float = Field(default=0.0, ge=0, le=100)
    due_date: Optional[date] = None
    status: TaskStatus = TaskStatus.TODO
    created_by: str = Field(default="user", max_length=100)
    estimated_hours: Optional[float] = Field(None, gt=0)
    created_at: datetime = Field(default_factory=datetime.now)
    updated_at: Optional[datetime] = None
    
    @validator('priority_score')
    def validate_priority_score_range(cls, v):
        """Ensure priority score is within valid range."""
        if v < 0 or v > 100:
            raise ValueError('Priority score must be between 0 and 100')
        return round(v, 2)
    
    @validator('estimated_hours')
    def validate_estimated_hours(cls, v):
        """Validate estimated hours."""
        if v is not None and v <= 0:
            raise ValueError('Estimated hours must be positive')
        return v
    
    @property
    def is_overdue(self) -> bool:
        """Check if task is overdue."""
        return (self.due_date is not None and 
                self.due_date < date.today() and 
                self.status != TaskStatus.COMPLETED)
    
    @property
    def days_until_due(self) -> Optional[int]:
        """Calculate days until due date."""
        if not self.due_date:
            return None
        return (self.due_date - date.today()).days
    
    class Config:
        """Pydantic configuration."""
        validate_assignment = True
        use_enum_values = True
        json_encoders = {
            datetime: lambda v: v.isoformat(),
            date: lambda v: v.isoformat()
        }


class EmailInsight(BaseModel):
    """Email insight data model for AI analysis."""
    
    id: Optional[int] = None
    client_id: int = Field(..., gt=0)
    sentiment_score: float = Field(..., ge=-1, le=1)
    action_items: List[str] = Field(default_factory=list)
    urgency_level: int = Field(..., ge=1, le=5)
    processed_at: datetime = Field(default_factory=datetime.now)
    
    @validator('sentiment_score')
    def validate_sentiment_range(cls, v):
        """Ensure sentiment score is within valid range."""
        if v < -1 or v > 1:
            raise ValueError('Sentiment score must be between -1 and 1')
        return round(v, 3)
    
    @validator('urgency_level')
    def validate_urgency_level(cls, v):
        """Ensure urgency level is within valid range."""
        if v < 1 or v > 5:
            raise ValueError('Urgency level must be between 1 and 5')
        return v
    
    @validator('action_items')
    def validate_action_items(cls, v):
        """Validate action items list."""
        if len(v) > 10:
            raise ValueError('Maximum 10 action items allowed')
        return [item.strip() for item in v if item.strip()]
    
    class Config:
        """Pydantic configuration."""
        validate_assignment = True
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }