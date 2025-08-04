# Requirements Document

## Introduction

This document outlines the requirements for an AI-Powered ERP MVP designed specifically for small startups and businesses (1-10 employees). The system addresses three core pain points: cash flow blindness, task chaos, and missed growth opportunities through autonomous AI agents that handle routine business operations. The ERP features a local-first architecture with minimal free-tier integrations, providing intelligent automation while maintaining data control and cost efficiency.

## Requirements

### Requirement 1: Revenue Intelligence System

**User Story:** As a small business owner, I want an AI agent to automatically track my invoices and predict payment delays, so that I can maintain healthy cash flow without manual monitoring.

#### Acceptance Criteria

1. WHEN an invoice is created or imported THEN the system SHALL automatically extract due dates, amounts, and client information
2. WHEN an invoice becomes overdue THEN the system SHALL automatically generate follow-up email drafts and schedule reminder tasks
3. WHEN analyzing payment patterns THEN the system SHALL predict payment dates with historical accuracy and update cash flow forecasts
4. IF an invoice is 7 days overdue THEN the system SHALL create a gentle follow-up task
5. IF an invoice is 14 days overdue THEN the system SHALL escalate to a formal follow-up with payment terms reminder
6. IF an invoice is 30+ days overdue THEN the system SHALL flag for urgent attention and suggest collection actions
7. WHEN generating daily briefings THEN the system SHALL include overdue amounts, predicted cash flow, and recommended actions

### Requirement 2: Intelligent Task Prioritization

**User Story:** As a busy founder, I want an AI agent to analyze all my tasks and communications to create daily priority lists, so that I can focus on high-impact activities instead of being overwhelmed by competing demands.

#### Acceptance Criteria

1. WHEN emails are received THEN the system SHALL automatically extract action items and convert them to tasks
2. WHEN calculating task priority THEN the system SHALL score based on deadline urgency (0-40 points), client value (0-30 points), and client health (0-30 points)
3. WHEN generating daily priorities THEN the system SHALL provide exactly 3 top-priority tasks with time estimates
4. IF a task has a due date within 3 days THEN the system SHALL assign maximum deadline urgency points
5. IF a client has revenue >$10,000 THEN the system SHALL assign high client value points (30 points)
6. WHEN a client's health score drops below 50 THEN the system SHALL prioritize related tasks higher
7. WHEN creating time blocks THEN the system SHALL suggest 2-4 hour focused work sessions for high-priority tasks

### Requirement 3: Client Health Monitoring

**User Story:** As a service provider, I want an AI agent to continuously monitor client relationships and identify at-risk accounts, so that I can proactively address issues before losing clients.

#### Acceptance Criteria

1. WHEN calculating client health scores THEN the system SHALL use contact recency (40 points), email sentiment (30 points), and payment history (30 points)
2. IF no contact occurs for 30+ days THEN the system SHALL deduct 40 points from health score
3. IF email sentiment analysis shows negative sentiment THEN the system SHALL deduct up to 30 points from health score
4. WHEN a client's health score drops below 70 THEN the system SHALL flag as "at-risk" and suggest outreach actions
5. WHEN analyzing email patterns THEN the system SHALL detect response time changes and engagement level shifts
6. IF payment delays increase for a client THEN the system SHALL factor this into health score calculation
7. WHEN generating client reports THEN the system SHALL provide health trends and recommended actions

### Requirement 4: Growth Opportunity Detection

**User Story:** As a business owner, I want an AI agent to analyze client patterns and identify upsell opportunities, so that I can maximize revenue from existing relationships without missing growth signals.

#### Acceptance Criteria

1. WHEN analyzing client data THEN the system SHALL identify usage patterns that indicate readiness for service expansion
2. IF a client's project volume increases by 50%+ THEN the system SHALL suggest upsell conversations
3. WHEN detecting positive sentiment combined with increased engagement THEN the system SHALL flag as upsell opportunity
4. IF a client mentions new projects or team growth in communications THEN the system SHALL create expansion opportunity tasks
5. WHEN analyzing revenue trends THEN the system SHALL identify seasonal patterns and suggest timing for proposals
6. IF similar clients have upgraded services THEN the system SHALL suggest comparable opportunities
7. WHEN generating growth reports THEN the system SHALL provide specific upsell recommendations with confidence scores

### Requirement 5: Unified Dashboard and Daily Briefings

**User Story:** As a time-constrained entrepreneur, I want a single dashboard that provides AI-generated daily briefings and actionable insights, so that I can quickly understand my business status and take appropriate actions.

#### Acceptance Criteria

1. WHEN accessing the dashboard THEN the system SHALL display overdue invoice amounts, at-risk client count, and priority task count
2. WHEN generating daily briefings THEN the system SHALL provide a 3-sentence summary of urgent items, opportunities, and risks
3. WHEN presenting suggested actions THEN the system SHALL provide one-click execution for common tasks like sending follow-ups
4. IF there are overdue invoices THEN the dashboard SHALL prominently display total overdue amount and oldest invoice age
5. WHEN showing client health THEN the system SHALL use color-coded indicators (green >80, yellow 50-80, red <50)
6. IF priority tasks exist THEN the system SHALL display them with estimated time requirements and deadline indicators
7. WHEN users interact with briefing items THEN the system SHALL provide drill-down details and related actions

### Requirement 6: Email Integration and Analysis

**User Story:** As a business owner who manages client relationships via email, I want the system to automatically analyze my Gmail communications and extract actionable insights, so that I don't miss important client signals or action items.

#### Acceptance Criteria

1. WHEN connecting Gmail via OAuth THEN the system SHALL sync emails every 15 minutes without storing sensitive content
2. WHEN processing emails THEN the system SHALL match senders to existing clients and update last contact dates
3. WHEN analyzing email content THEN the system SHALL extract action items using natural language processing
4. IF an email contains meeting requests THEN the system SHALL create calendar-related tasks with appropriate deadlines
5. WHEN detecting sentiment changes THEN the system SHALL update client health scores and flag significant shifts
6. IF emails mention deadlines or deliverables THEN the system SHALL create corresponding tasks with extracted due dates
7. WHEN processing client emails THEN the system SHALL maintain privacy by analyzing patterns without storing full content

### Requirement 7: Local-First Data Architecture

**User Story:** As a privacy-conscious business owner, I want my business data stored locally with minimal external dependencies, so that I maintain control over sensitive information while still benefiting from AI automation.

#### Acceptance Criteria

1. WHEN storing business data THEN the system SHALL use local SQLite database with encrypted sensitive fields
2. WHEN processing AI requests THEN the system SHALL use OpenRouter API with fallback to local Ollama models
3. IF external API calls fail THEN the system SHALL gracefully degrade to local processing capabilities
4. WHEN integrating with external services THEN the system SHALL only use free-tier APIs (Gmail, Google Calendar)
5. IF data export is requested THEN the system SHALL provide complete data export in standard formats (JSON, CSV)
6. WHEN backing up data THEN the system SHALL support local backup and restore functionality
7. WHEN deploying THEN the system SHALL run as a single Docker container with persistent volume mounts

### Requirement 8: Quick Setup and Onboarding

**User Story:** As a non-technical business owner, I want to set up the ERP system in under 10 minutes with minimal configuration, so that I can start benefiting from AI automation immediately.

#### Acceptance Criteria

1. WHEN installing via Docker THEN the system SHALL start with a single command and auto-create necessary databases
2. WHEN connecting integrations THEN the system SHALL provide OAuth flows for Gmail and Google Calendar setup
3. IF existing business data exists THEN the system SHALL support CSV import for clients, invoices, and tasks
4. WHEN first launching THEN the system SHALL provide a guided setup wizard with sample data options
5. IF no historical data exists THEN the system SHALL provide realistic sample data to demonstrate functionality
6. WHEN configuring AI settings THEN the system SHALL work with default OpenRouter settings and provide local model alternatives
7. WHEN setup is complete THEN the system SHALL generate an initial business health report within 5 minutes