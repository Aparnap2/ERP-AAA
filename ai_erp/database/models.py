"""SQLAlchemy ORM models."""

from sqlalchemy import (
    Column, Integer, String, Float, Date, DateTime, Text, 
    ForeignKey, CheckConstraint, Index
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from .base import Base


class ClientORM(Base):
    """SQLAlchemy model for clients."""
    
    __tablename__ = "clients"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(255), nullable=False)
    email = Column(String(255), unique=True, nullable=False)
    health_score = Column(Float, default=100.0, nullable=False)
    last_contact = Column(Date, nullable=True)
    total_revenue = Column(Float, default=0.0, nullable=False)
    created_at = Column(DateTime, default=func.now(), nullable=False)
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now())
    
    # Relationships
    invoices = relationship("InvoiceORM", back_populates="client", cascade="all, delete-orphan")
    tasks = relationship("TaskORM", back_populates="client")
    email_insights = relationship("EmailInsightORM", back_populates="client", cascade="all, delete-orphan")
    
    # Constraints
    __table_args__ = (
        CheckConstraint('health_score >= 0 AND health_score <= 100', name='health_score_range'),
        CheckConstraint('total_revenue >= 0', name='total_revenue_positive'),
        Index('ix_clients_email', 'email'),
        Index('ix_clients_health_score', 'health_score'),
    )


class InvoiceORM(Base):
    """SQLAlchemy model for invoices."""
    
    __tablename__ = "invoices"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    client_id = Column(Integer, ForeignKey('clients.id', ondelete='CASCADE'), nullable=False)
    amount = Column(Float, nullable=False)
    due_date = Column(Date, nullable=False)
    status = Column(String(20), default='draft', nullable=False)
    created_date = Column(Date, default=func.current_date(), nullable=False)
    paid_date = Column(Date, nullable=True)
    created_at = Column(DateTime, default=func.now(), nullable=False)
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now())
    
    # Relationships
    client = relationship("ClientORM", back_populates="invoices")
    
    # Constraints
    __table_args__ = (
        CheckConstraint('amount > 0', name='amount_positive'),
        CheckConstraint("status IN ('draft', 'sent', 'overdue', 'paid')", name='status_valid'),
        Index('ix_invoices_client_status', 'client_id', 'status'),
        Index('ix_invoices_due_date', 'due_date'),
        Index('ix_invoices_status', 'status'),
    )


class TaskORM(Base):
    """SQLAlchemy model for tasks."""
    
    __tablename__ = "tasks"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    title = Column(String(500), nullable=False)
    description = Column(Text, nullable=True)
    client_id = Column(Integer, ForeignKey('clients.id', ondelete='SET NULL'), nullable=True)
    priority_score = Column(Float, default=0.0, nullable=False)
    due_date = Column(Date, nullable=True)
    status = Column(String(20), default='todo', nullable=False)
    created_by = Column(String(100), default='user', nullable=False)
    estimated_hours = Column(Float, nullable=True)
    created_at = Column(DateTime, default=func.now(), nullable=False)
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now())
    
    # Relationships
    client = relationship("ClientORM", back_populates="tasks")
    
    # Constraints
    __table_args__ = (
        CheckConstraint('priority_score >= 0 AND priority_score <= 100', name='priority_score_range'),
        CheckConstraint('estimated_hours IS NULL OR estimated_hours > 0', name='estimated_hours_positive'),
        CheckConstraint("status IN ('todo', 'in_progress', 'completed')", name='status_valid'),
        Index('ix_tasks_priority_score', 'priority_score'),
        Index('ix_tasks_due_date', 'due_date'),
        Index('ix_tasks_status', 'status'),
        Index('ix_tasks_client_id', 'client_id'),
    )


class EmailInsightORM(Base):
    """SQLAlchemy model for email insights."""
    
    __tablename__ = "email_insights"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    client_id = Column(Integer, ForeignKey('clients.id', ondelete='CASCADE'), nullable=False)
    sentiment_score = Column(Float, nullable=False)
    action_items = Column(Text, nullable=True)  # JSON string
    urgency_level = Column(Integer, nullable=False)
    processed_at = Column(DateTime, default=func.now(), nullable=False)
    
    # Relationships
    client = relationship("ClientORM", back_populates="email_insights")
    
    # Constraints
    __table_args__ = (
        CheckConstraint('sentiment_score >= -1 AND sentiment_score <= 1', name='sentiment_score_range'),
        CheckConstraint('urgency_level >= 1 AND urgency_level <= 5', name='urgency_level_range'),
        Index('ix_email_insights_client_processed', 'client_id', 'processed_at'),
        Index('ix_email_insights_processed_at', 'processed_at'),
    )


class AgentExecutionORM(Base):
    """SQLAlchemy model for agent execution tracking."""
    
    __tablename__ = "agent_executions"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    agent_name = Column(String(100), nullable=False)
    execution_context = Column(Text, nullable=True)  # JSON string
    results = Column(Text, nullable=True)  # JSON string
    execution_time_ms = Column(Integer, nullable=True)
    status = Column(String(20), nullable=False)
    error_message = Column(Text, nullable=True)
    executed_at = Column(DateTime, default=func.now(), nullable=False)
    
    # Constraints
    __table_args__ = (
        CheckConstraint("status IN ('success', 'error', 'timeout')", name='status_valid'),
        Index('ix_agent_executions_agent_name', 'agent_name'),
        Index('ix_agent_executions_executed_at', 'executed_at'),
        Index('ix_agent_executions_status', 'status'),
    )