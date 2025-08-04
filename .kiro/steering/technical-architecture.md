---
inclusion: fileMatch
fileMatchPattern: '**/ai-powered-erp/**'
---

# Technical Architecture Guidelines

## System Architecture Overview

```
┌─ Streamlit UI ─┐    ┌─ Agent Orchestrator (LangGraph) ─┐
│ • Chat Interface│    │ • Revenue Intelligence Agent      │
│ • Dashboards   │ ←→ │ • Focus Assistant Agent           │
│ • Settings     │    │ • Growth Spotter Agent            │
└────────────────┘    │ • Integration Manager Agent      │
                      └─────────────────────────────────┘
┌─ Data Layer ────┐                     ┌─ External APIs ─┐
│ • SQLite/JSON   │ ←─────────────────→ │ • Gmail (Free)  │
│ • Pydantic      │                     │ • Google Cal    │
│ • Local Files   │                     │ • Slack         │
└─────────────────┘                     └─────────────────┘
```

## Technology Stack

### Frontend Layer
- **Streamlit**: Rapid prototyping, Python-native UI framework
- **Components**: Custom dashboard widgets, chat interface, data visualization
- **State Management**: Streamlit session state for user interactions

### Backend Layer
- **FastAPI**: RESTful API endpoints for data operations
- **LangGraph**: Agent orchestration and workflow management
- **Pydantic**: Data validation and serialization
- **SQLAlchemy**: Database ORM with migration support

### AI/ML Layer
- **Primary**: OpenRouter API for production AI capabilities
- **Fallback**: Local Ollama/llama.cpp for offline operation
- **Models**: GPT-4 for complex reasoning, GPT-3.5 for simple tasks
- **Embeddings**: Local sentence transformers for semantic search

### Data Layer
- **Primary Storage**: SQLite with WAL mode for concurrent access
- **Configuration**: JSON files for settings and preferences
- **Caching**: Redis-compatible in-memory cache for performance
- **Backup**: Automated local backups with compression

### Integration Layer
- **Gmail API**: OAuth 2.0 authentication, read-only email access
- **Google Calendar API**: Event creation and scheduling
- **Slack Webhooks**: Status updates and notifications
- **CSV/JSON Import**: Bulk data import capabilities

## Agent Architecture Patterns

### Base Agent Interface
```python
from abc import ABC, abstractmethod
from typing import Dict, Any, List

class BaseAgent(ABC):
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.llm = self._initialize_llm()
    
    @abstractmethod
    async def execute(self, context: Dict[str, Any]) -> Dict[str, Any]:
        """Execute agent workflow with given context"""
        pass
    
    @abstractmethod
    def get_capabilities(self) -> List[str]:
        """Return list of agent capabilities"""
        pass
```

### Agent Workflow Patterns
- **Scheduled Agents**: Run on cron-like schedules (daily briefings, weekly reports)
- **Event-Driven Agents**: Triggered by data changes (new emails, invoice updates)
- **Interactive Agents**: Respond to user queries and commands
- **Background Agents**: Continuous monitoring and data processing

### Data Flow Patterns
1. **Input Validation**: All data validated using Pydantic schemas
2. **Context Building**: Agents gather relevant data from multiple sources
3. **AI Processing**: LLM calls with structured prompts and response parsing
4. **Action Generation**: Convert AI insights into actionable recommendations
5. **Result Storage**: Persist results and update relevant data models

## Database Schema Design

### Core Tables
```sql
-- Clients table with health tracking
CREATE TABLE clients (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    email TEXT UNIQUE,
    health_score REAL DEFAULT 100.0,
    last_contact DATE,
    total_revenue REAL DEFAULT 0.0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Invoices with status tracking
CREATE TABLE invoices (
    id INTEGER PRIMARY KEY,
    client_id INTEGER REFERENCES clients(id),
    amount REAL NOT NULL,
    due_date DATE NOT NULL,
    status TEXT CHECK(status IN ('draft', 'sent', 'overdue', 'paid')),
    created_date DATE DEFAULT CURRENT_DATE,
    paid_date DATE
);

-- Tasks with AI-calculated priorities
CREATE TABLE tasks (
    id INTEGER PRIMARY KEY,
    title TEXT NOT NULL,
    client_id INTEGER REFERENCES clients(id),
    priority_score REAL DEFAULT 0.0,
    due_date DATE,
    status TEXT DEFAULT 'todo',
    created_by TEXT DEFAULT 'user'
);
```

### Indexing Strategy
- Primary keys on all tables for fast lookups
- Composite indexes on frequently queried combinations
- Partial indexes for status-based queries
- Full-text search indexes for content fields

## API Design Patterns

### RESTful Endpoints
```python
# Standard CRUD operations
GET    /api/clients          # List clients with pagination
POST   /api/clients          # Create new client
GET    /api/clients/{id}     # Get specific client
PUT    /api/clients/{id}     # Update client
DELETE /api/clients/{id}     # Delete client

# Agent-specific endpoints
POST   /api/agents/revenue/analyze    # Trigger revenue analysis
GET    /api/agents/focus/priorities   # Get daily priorities
POST   /api/agents/growth/opportunities # Find growth opportunities
```

### WebSocket Patterns
- Real-time updates for dashboard metrics
- Agent execution status and progress
- Live chat interface for AI interactions
- Background task completion notifications

## Security Implementation

### Authentication & Authorization
- JWT tokens for API authentication
- OAuth 2.0 for external service integration
- Role-based access control for multi-user scenarios
- Session management with secure cookies

### Data Protection
- Encryption at rest for sensitive fields
- TLS/HTTPS for all external communications
- Input sanitization and validation
- Audit logging for security events

### API Security
- Rate limiting per user/IP address
- Request size limits and timeouts
- CORS configuration for web access
- API key rotation and management

## Performance Optimization

### Caching Strategy
- Application-level caching for expensive computations
- Database query result caching
- AI response caching for repeated queries
- Static asset caching with versioning

### Database Optimization
- Connection pooling for concurrent access
- Query optimization with EXPLAIN analysis
- Batch operations for bulk data processing
- Asynchronous operations for long-running tasks

### Monitoring and Observability
- Application performance monitoring (APM)
- Database performance metrics
- AI model response times and accuracy
- User interaction analytics and feedback