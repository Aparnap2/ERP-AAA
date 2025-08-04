"""LangGraph workflow state management."""

from typing import Dict, Any, List, Optional, TypedDict
from datetime import datetime
from enum import Enum
from pydantic import BaseModel, Field


class WorkflowStatus(str, Enum):
    """Workflow execution status."""
    PENDING = "pending"
    RUNNING = "running" 
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class AgentResult(BaseModel):
    """Result from individual agent execution."""
    agent_name: str
    status: str
    execution_time_ms: int
    results: Dict[str, Any] = Field(default_factory=dict)
    error_message: Optional[str] = None
    timestamp: datetime = Field(default_factory=datetime.now)


class WorkflowState(TypedDict):
    """LangGraph workflow state - must be TypedDict for LangGraph compatibility."""
    
    # Workflow metadata
    workflow_id: str
    workflow_type: str
    status: str
    started_at: str
    
    # Input data
    invoices: List[Dict[str, Any]]
    clients: List[Dict[str, Any]] 
    tasks: List[Dict[str, Any]]
    email_insights: List[Dict[str, Any]]
    
    # Agent results
    revenue_intelligence: Optional[Dict[str, Any]]
    focus_assistant: Optional[Dict[str, Any]]
    client_health: Optional[Dict[str, Any]]
    growth_spotter: Optional[Dict[str, Any]]
    
    # Workflow outputs
    daily_briefing: Optional[Dict[str, Any]]
    action_items: List[Dict[str, Any]]
    recommendations: List[str]
    
    # Error handling
    errors: List[str]
    warnings: List[str]


def create_initial_state(
    workflow_id: str,
    workflow_type: str,
    invoices: List[Dict[str, Any]] = None,
    clients: List[Dict[str, Any]] = None,
    tasks: List[Dict[str, Any]] = None,
    email_insights: List[Dict[str, Any]] = None
) -> WorkflowState:
    """Create initial workflow state."""
    return WorkflowState(
        workflow_id=workflow_id,
        workflow_type=workflow_type,
        status=WorkflowStatus.PENDING.value,
        started_at=datetime.now().isoformat(),
        
        invoices=invoices or [],
        clients=clients or [],
        tasks=tasks or [],
        email_insights=email_insights or [],
        
        revenue_intelligence=None,
        focus_assistant=None,
        client_health=None,
        growth_spotter=None,
        
        daily_briefing=None,
        action_items=[],
        recommendations=[],
        
        errors=[],
        warnings=[]
    )