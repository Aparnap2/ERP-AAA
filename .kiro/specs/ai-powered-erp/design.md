# Design Document

## Overview

The AI-Powered ERP MVP is designed as a local-first, agent-driven business automation system that addresses the core operational challenges faced by small startups and businesses. The system employs four specialized AI agents orchestrated through LangGraph to provide intelligent automation for revenue management, task prioritization, client relationship monitoring, and growth opportunity identification.

The architecture prioritizes data sovereignty through local SQLite storage while leveraging cloud AI services for intelligent processing. The system integrates with minimal external dependencies (Gmail, Google Calendar) using free-tier APIs to maintain cost efficiency while providing powerful automation capabilities.

## Architecture

### System Architecture Diagram

```mermaid
graph TB
    subgraph "Frontend Layer"
        UI[Streamlit Dashboard]
        Chat[AI Chat Interface]
        Setup[Setup Wizard]
    end
    
    subgraph "Application Layer"
        API[FastAPI Backend]
        Auth[OAuth Manager]
        Scheduler[Task Scheduler]
    end
    
    subgraph "AI Agent Layer"
        Orchestrator[LangGraph Orchestrator]
        Revenue[Revenue Intelligence Agent]
        Focus[Focus Assistant Agent]
        Health[Client Health Agent]
        Growth[Growth Spotter Agent]
    end
    
    subgraph "Data Layer"
        DB[(SQLite Database)]
        Cache[Redis Cache]
        Files[Local File Storage]
    end
    
    subgraph "External Services"
        Gmail[Gmail API]
        Calendar[Google Calendar API]
        OpenRouter[OpenRouter API]
        Ollama[Local Ollama]
    end
    
    UI --> API
    Chat --> API
    Setup --> API
    API --> Orchestrator
    API --> Auth
    API --> Scheduler
    
    Orchestrator --> Revenue
    Orchestrator --> Focus
    Orchestrator --> Health
    Orchestrator --> Growth
    
    Revenue --> DB
    Focus --> DB
    Health --> DB
    Growth --> DB
    
    API --> Cache
    API --> Files
    
    Auth --> Gmail
    Auth --> Calendar
    Revenue --> OpenRouter
    Focus --> OpenRouter
    Health --> OpenRouter
    Growth --> OpenRouter
    
    OpenRouter -.-> Ollama
```

### Data Flow Architecture

The system follows an event-driven architecture where data flows through the following pipeline:

1. **Data Ingestion**: External data (emails, calendar events) is ingested through OAuth-authenticated APIs
2. **Data Processing**: Raw data is processed and normalized into standardized Pydantic models
3. **AI Analysis**: Specialized agents analyze processed data to generate insights and recommendations
4. **Action Generation**: AI insights are converted into actionable tasks and recommendations
5. **User Interface**: Results are presented through the Streamlit dashboard with interactive elements

## Components and Interfaces

### Core Data Models

```python
from pydantic import BaseModel, Field
from datetime import datetime, date
from enum import Enum
from typing import Optional, List

class InvoiceStatus(str, Enum):
    DRAFT = "draft"
    SENT = "sent"
    OVERDUE = "overdue"
    PAID = "paid"

class TaskStatus(str, Enum):
    TODO = "todo"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"

class Client(BaseModel):
    id: int
    name: str
    email: str
    health_score: float = Field(ge=0, le=100, default=100.0)
    last_contact: Optional[date] = None
    total_revenue: float = Field(ge=0, default=0.0)
    created_at: datetime = Field(default_factory=datetime.now)
    
class Invoice(BaseModel):
    id: int
    client_id: int
    amount: float = Field(gt=0)
    due_date: date
    status: InvoiceStatus = InvoiceStatus.DRAFT
    created_date: date = Field(default_factory=date.today)
    paid_date: Optional[date] = None
    
class Task(BaseModel):
    id: int
    title: str
    description: Optional[str] = None
    client_id: Optional[int] = None
    priority_score: float = Field(ge=0, le=100, default=0.0)
    due_date: Optional[date] = None
    status: TaskStatus = TaskStatus.TODO
    created_by: str = "user"
    estimated_hours: Optional[float] = None

class EmailInsight(BaseModel):
    id: int
    client_id: int
    sentiment_score: float = Field(ge=-1, le=1)
    action_items: List[str] = []
    urgency_level: int = Field(ge=1, le=5)
    processed_at: datetime = Field(default_factory=datetime.now)
```

### AI Agent Interfaces

#### Base Agent Interface

```python
from abc import ABC, abstractmethod
from typing import Dict, Any, List, Optional

class BaseAgent(ABC):
    def __init__(self, config: Dict[str, Any], llm_client):
        self.config = config
        self.llm = llm_client
        self.name = self.__class__.__name__
    
    @abstractmethod
    async def execute(self, context: Dict[str, Any]) -> Dict[str, Any]:
        """Execute the agent's primary workflow"""
        pass
    
    @abstractmethod
    def get_capabilities(self) -> List[str]:
        """Return list of agent capabilities"""
        pass
    
    async def validate_context(self, context: Dict[str, Any]) -> bool:
        """Validate required context data"""
        return True
```

#### Revenue Intelligence Agent

```python
class RevenueIntelligenceAgent(BaseAgent):
    async def execute(self, context: Dict[str, Any]) -> Dict[str, Any]:
        """
        Analyzes invoice data and generates revenue insights
        
        Context Requirements:
        - invoices: List[Invoice]
        - clients: List[Client]
        - current_date: date
        
        Returns:
        - overdue_analysis: Dict with overdue invoice insights
        - payment_predictions: List of predicted payment dates
        - follow_up_actions: List of recommended follow-up actions
        - cash_flow_forecast: 30-day cash flow prediction
        """
        
    def calculate_payment_prediction(self, invoice: Invoice, client: Client) -> date:
        """Predict payment date based on historical patterns"""
        
    def generate_follow_up_actions(self, overdue_invoices: List[Invoice]) -> List[Dict]:
        """Generate follow-up actions for overdue invoices"""
        
    def forecast_cash_flow(self, invoices: List[Invoice]) -> Dict[str, float]:
        """Generate 30-day cash flow forecast"""
```

#### Focus Assistant Agent

```python
class FocusAssistantAgent(BaseAgent):
    async def execute(self, context: Dict[str, Any]) -> Dict[str, Any]:
        """
        Analyzes tasks and generates daily priorities
        
        Context Requirements:
        - tasks: List[Task]
        - clients: List[Client]
        - email_insights: List[EmailInsight]
        
        Returns:
        - daily_priorities: List of top 3 priority tasks
        - time_blocks: Suggested time blocking schedule
        - focus_recommendations: Strategic focus areas
        """
        
    def calculate_task_priority(self, task: Task, client: Optional[Client]) -> float:
        """
        Calculate task priority score (0-100)
        
        Scoring Algorithm:
        - Deadline urgency: 0-40 points
        - Client value: 0-30 points  
        - Client health: 0-30 points
        """
        score = 0.0
        
        # Deadline urgency scoring
        if task.due_date:
            days_until_due = (task.due_date - date.today()).days
            if days_until_due <= 1:
                score += 40
            elif days_until_due <= 3:
                score += 30
            elif days_until_due <= 7:
                score += 20
            elif days_until_due <= 14:
                score += 10
        
        # Client value scoring
        if client:
            if client.total_revenue > 10000:
                score += 30
            elif client.total_revenue > 5000:
                score += 20
            else:
                score += 10
        
        # Client health scoring
        if client:
            if client.health_score < 50:
                score += 30
            elif client.health_score < 70:
                score += 20
            elif client.health_score < 80:
                score += 10
        
        return min(score, 100.0)
```

#### Client Health Agent

```python
class ClientHealthAgent(BaseAgent):
    async def execute(self, context: Dict[str, Any]) -> Dict[str, Any]:
        """
        Monitors client health and identifies at-risk accounts
        
        Context Requirements:
        - clients: List[Client]
        - email_insights: List[EmailInsight]
        - invoices: List[Invoice]
        
        Returns:
        - health_updates: Updated client health scores
        - at_risk_clients: List of clients requiring attention
        - outreach_recommendations: Suggested client outreach actions
        """
        
    def calculate_health_score(self, client: Client, email_insights: List[EmailInsight], 
                             invoices: List[Invoice]) -> float:
        """
        Calculate client health score (0-100)
        
        Scoring Algorithm:
        - Contact recency: 40 points max
        - Email sentiment: 30 points max
        - Payment history: 30 points max
        """
        score = 100.0
        
        # Contact recency scoring
        if client.last_contact:
            days_since_contact = (date.today() - client.last_contact).days
            if days_since_contact > 30:
                score -= 40
            elif days_since_contact > 14:
                score -= 20
            elif days_since_contact > 7:
                score -= 10
        
        # Email sentiment scoring
        recent_insights = [i for i in email_insights 
                          if i.client_id == client.id and 
                          (datetime.now() - i.processed_at).days <= 30]
        if recent_insights:
            avg_sentiment = sum(i.sentiment_score for i in recent_insights) / len(recent_insights)
            if avg_sentiment < -0.3:
                score -= 30
            elif avg_sentiment < 0:
                score -= 15
        
        # Payment history scoring
        client_invoices = [i for i in invoices if i.client_id == client.id]
        if client_invoices:
            overdue_count = len([i for i in client_invoices if i.status == InvoiceStatus.OVERDUE])
            overdue_ratio = overdue_count / len(client_invoices)
            score -= overdue_ratio * 30
        
        return max(score, 0.0)
```

#### Growth Spotter Agent

```python
class GrowthSpotterAgent(BaseAgent):
    async def execute(self, context: Dict[str, Any]) -> Dict[str, Any]:
        """
        Identifies growth opportunities and upsell potential
        
        Context Requirements:
        - clients: List[Client]
        - invoices: List[Invoice]
        - tasks: List[Task]
        - email_insights: List[EmailInsight]
        
        Returns:
        - upsell_opportunities: List of identified upsell opportunities
        - expansion_signals: Client expansion indicators
        - revenue_forecasts: Growth projections
        """
        
    def identify_upsell_opportunities(self, client: Client, context: Dict) -> Optional[Dict]:
        """Identify upsell opportunities for a specific client"""
        
    def detect_expansion_signals(self, email_insights: List[EmailInsight]) -> List[Dict]:
        """Detect signals indicating client expansion potential"""
```

### Database Schema Design

```sql
-- Core business entities
CREATE TABLE clients (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    email TEXT UNIQUE,
    health_score REAL DEFAULT 100.0 CHECK(health_score >= 0 AND health_score <= 100),
    last_contact DATE,
    total_revenue REAL DEFAULT 0.0 CHECK(total_revenue >= 0),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE invoices (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    client_id INTEGER NOT NULL REFERENCES clients(id) ON DELETE CASCADE,
    amount REAL NOT NULL CHECK(amount > 0),
    due_date DATE NOT NULL,
    status TEXT NOT NULL CHECK(status IN ('draft', 'sent', 'overdue', 'paid')),
    created_date DATE DEFAULT CURRENT_DATE,
    paid_date DATE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE tasks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    description TEXT,
    client_id INTEGER REFERENCES clients(id) ON DELETE SET NULL,
    priority_score REAL DEFAULT 0.0 CHECK(priority_score >= 0 AND priority_score <= 100),
    due_date DATE,
    status TEXT DEFAULT 'todo' CHECK(status IN ('todo', 'in_progress', 'completed')),
    created_by TEXT DEFAULT 'user',
    estimated_hours REAL CHECK(estimated_hours > 0),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- AI-generated insights and analysis
CREATE TABLE email_insights (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    client_id INTEGER NOT NULL REFERENCES clients(id) ON DELETE CASCADE,
    sentiment_score REAL CHECK(sentiment_score >= -1 AND sentiment_score <= 1),
    action_items TEXT, -- JSON array of action items
    urgency_level INTEGER CHECK(urgency_level >= 1 AND urgency_level <= 5),
    processed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE agent_executions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    agent_name TEXT NOT NULL,
    execution_context TEXT, -- JSON context data
    results TEXT, -- JSON results
    execution_time_ms INTEGER,
    status TEXT CHECK(status IN ('success', 'error', 'timeout')),
    error_message TEXT,
    executed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Indexes for performance
CREATE INDEX idx_clients_email ON clients(email);
CREATE INDEX idx_clients_health_score ON clients(health_score);
CREATE INDEX idx_invoices_client_status ON invoices(client_id, status);
CREATE INDEX idx_invoices_due_date ON invoices(due_date);
CREATE INDEX idx_tasks_priority_score ON tasks(priority_score DESC);
CREATE INDEX idx_tasks_due_date ON tasks(due_date);
CREATE INDEX idx_email_insights_client_processed ON email_insights(client_id, processed_at);
```

## Error Handling

### Error Classification

The system implements a comprehensive error handling strategy with the following error categories:

1. **System Errors**: Database connectivity, file system access, configuration issues
2. **Integration Errors**: External API failures, authentication issues, rate limiting
3. **AI Processing Errors**: LLM API failures, parsing errors, timeout issues
4. **Data Validation Errors**: Invalid input data, schema violations, constraint failures
5. **Business Logic Errors**: Invalid business rules, workflow violations

### Error Handling Patterns

```python
from enum import Enum
from typing import Optional, Dict, Any
import logging

class ErrorSeverity(Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"

class ERPError(Exception):
    def __init__(self, message: str, severity: ErrorSeverity, 
                 error_code: str, context: Optional[Dict[str, Any]] = None):
        self.message = message
        self.severity = severity
        self.error_code = error_code
        self.context = context or {}
        super().__init__(message)

class ErrorHandler:
    def __init__(self, logger: logging.Logger):
        self.logger = logger
    
    async def handle_error(self, error: Exception, context: Dict[str, Any]) -> Dict[str, Any]:
        """Centralized error handling with logging and recovery"""
        if isinstance(error, ERPError):
            return await self._handle_erp_error(error, context)
        else:
            return await self._handle_unexpected_error(error, context)
    
    async def _handle_erp_error(self, error: ERPError, context: Dict[str, Any]) -> Dict[str, Any]:
        """Handle known ERP errors with appropriate recovery strategies"""
        self.logger.error(f"ERP Error [{error.error_code}]: {error.message}", 
                         extra={"context": context, "severity": error.severity.value})
        
        # Implement recovery strategies based on error type
        if error.error_code.startswith("AI_"):
            return await self._recover_from_ai_error(error, context)
        elif error.error_code.startswith("DB_"):
            return await self._recover_from_db_error(error, context)
        elif error.error_code.startswith("API_"):
            return await self._recover_from_api_error(error, context)
        
        return {"success": False, "error": error.message, "recoverable": False}
```

### Graceful Degradation

The system implements graceful degradation for external service failures:

- **AI Service Failures**: Fall back to local Ollama models or rule-based processing
- **Gmail API Failures**: Continue with cached data and retry with exponential backoff
- **Database Failures**: Use in-memory caching and queue operations for retry
- **Network Failures**: Operate in offline mode with local data only

## Testing Strategy

### Testing Pyramid

The testing strategy follows a comprehensive pyramid approach:

1. **Unit Tests (70%)**: Test individual components, agents, and business logic
2. **Integration Tests (20%)**: Test component interactions and external integrations
3. **End-to-End Tests (10%)**: Test complete user workflows and system behavior

### Test Categories

#### Unit Tests

```python
import pytest
from unittest.mock import Mock, patch
from datetime import date, timedelta

class TestFocusAssistantAgent:
    @pytest.fixture
    def agent(self):
        config = {"llm_model": "gpt-3.5-turbo"}
        llm_client = Mock()
        return FocusAssistantAgent(config, llm_client)
    
    @pytest.fixture
    def sample_task(self):
        return Task(
            id=1,
            title="Review client proposal",
            client_id=1,
            due_date=date.today() + timedelta(days=2)
        )
    
    @pytest.fixture
    def sample_client(self):
        return Client(
            id=1,
            name="Test Client",
            email="test@example.com",
            total_revenue=15000.0,
            health_score=85.0
        )
    
    def test_calculate_task_priority_urgent_deadline(self, agent, sample_task, sample_client):
        # Test urgent deadline scoring
        sample_task.due_date = date.today() + timedelta(days=1)
        priority = agent.calculate_task_priority(sample_task, sample_client)
        
        # Should get 40 (deadline) + 30 (high value client) + 10 (good health) = 80
        assert priority == 80.0
    
    def test_calculate_task_priority_at_risk_client(self, agent, sample_task, sample_client):
        # Test at-risk client prioritization
        sample_client.health_score = 45.0
        priority = agent.calculate_task_priority(sample_task, sample_client)
        
        # Should get 30 (deadline) + 30 (high value) + 30 (at-risk) = 90
        assert priority == 90.0
```

#### Integration Tests

```python
class TestEmailIntegration:
    @pytest.fixture
    def gmail_service(self):
        # Mock Gmail service for testing
        return Mock()
    
    @pytest.mark.asyncio
    async def test_email_sync_and_processing(self, gmail_service):
        # Test complete email sync and processing workflow
        mock_emails = [
            {
                "id": "msg_1",
                "from": "client@example.com",
                "subject": "Project Update",
                "body": "Please review the attached proposal by Friday."
            }
        ]
        
        gmail_service.users().messages().list().execute.return_value = {
            "messages": [{"id": "msg_1"}]
        }
        
        # Test email processing creates tasks
        processor = EmailProcessor(gmail_service)
        results = await processor.sync_and_process()
        
        assert len(results["tasks_created"]) == 1
        assert "review" in results["tasks_created"][0]["title"].lower()
```

#### End-to-End Tests

```python
class TestCompleteWorkflow:
    @pytest.mark.e2e
    def test_daily_briefing_generation(self, test_client, sample_data):
        # Test complete daily briefing workflow
        
        # Setup test data
        test_client.post("/api/clients", json=sample_data["clients"])
        test_client.post("/api/invoices", json=sample_data["invoices"])
        test_client.post("/api/tasks", json=sample_data["tasks"])
        
        # Trigger daily briefing generation
        response = test_client.post("/api/agents/daily-briefing")
        
        assert response.status_code == 200
        briefing = response.json()
        
        # Verify briefing contains expected sections
        assert "overdue_invoices" in briefing
        assert "priority_tasks" in briefing
        assert "at_risk_clients" in briefing
        assert "recommended_actions" in briefing
```

### Performance Testing

Performance tests ensure the system meets response time requirements:

- **Dashboard Loading**: < 2 seconds
- **AI Agent Responses**: < 5 seconds  
- **Email Sync Operations**: < 30 seconds
- **Database Queries**: < 500ms

### Security Testing

Security tests validate data protection and access control:

- **Authentication Testing**: OAuth flow validation
- **Authorization Testing**: Role-based access control
- **Input Validation**: SQL injection and XSS prevention
- **Data Encryption**: Sensitive field encryption verification