---
inclusion: fileMatch
fileMatchPattern: '**/ai-powered-erp/**'
---

# AI-Powered ERP Development Standards

## Architecture Principles

### Local-First Design
- All business data must be stored locally using SQLite
- External API calls should be minimal and use free tiers only
- System must function offline for core features
- Data export capabilities are mandatory for user control

### AI Agent Patterns
- Each agent should have a single, well-defined responsibility
- Agent workflows must be deterministic and testable
- All AI scoring algorithms must use explicit numerical ranges
- Fallback logic required for when AI services are unavailable

### Integration Standards
- Use OAuth 2.0 for all external service connections
- Implement rate limiting and error handling for all API calls
- Store only metadata from external services, not full content
- Provide clear data retention and privacy policies

## Code Quality Standards

### Python Development
- Use Pydantic models for all data structures
- Implement comprehensive type hints throughout
- Follow dataclass patterns for configuration objects
- Use dependency injection for testability

### Database Design
- Use SQLAlchemy ORM with explicit table definitions
- Implement proper indexing for performance
- Use database migrations for schema changes
- Encrypt sensitive fields at rest

### Testing Requirements
- Unit tests for all agent logic and scoring algorithms
- Integration tests for external API interactions
- End-to-end tests for critical user workflows
- Mock external services in test environments

## Security Guidelines

### Data Protection
- Encrypt API keys and sensitive configuration
- Use environment variables for all secrets
- Implement proper session management
- Log security events without exposing sensitive data

### API Security
- Validate all input data using Pydantic schemas
- Implement rate limiting on all endpoints
- Use HTTPS for all external communications
- Sanitize all user inputs before processing

## Performance Standards

### Response Times
- Dashboard loading: < 2 seconds
- AI agent responses: < 5 seconds
- Email sync operations: < 30 seconds
- Database queries: < 500ms for standard operations

### Resource Usage
- Memory usage: < 512MB for typical workloads
- CPU usage: < 50% during normal operations
- Storage growth: < 100MB per month for typical business
- Network usage: Minimize API calls through intelligent caching

## User Experience Guidelines

### Interface Design
- Use Streamlit components consistently
- Provide clear loading indicators for AI operations
- Implement proper error messages with actionable guidance
- Ensure mobile-responsive design for dashboard views

### AI Transparency
- Always explain AI scoring and recommendations
- Provide confidence levels for predictions
- Allow users to override AI suggestions
- Show data sources for all insights

## Deployment Standards

### Docker Configuration
- Single container deployment with health checks
- Persistent volume mounts for data storage
- Environment-based configuration management
- Graceful shutdown handling for data integrity

### Monitoring and Logging
- Structured logging using Python logging module
- Health check endpoints for system monitoring
- Error tracking and alerting capabilities
- Performance metrics collection and reporting