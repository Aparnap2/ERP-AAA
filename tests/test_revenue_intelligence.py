"""Unit tests for Revenue Intelligence Agent."""

import pytest
from datetime import date, datetime, timedelta
from unittest.mock import Mock, AsyncMock
from typing import List

from ai_erp.agents.revenue_intelligence import (
    RevenueIntelligenceAgent,
    PaymentPrediction,
    FollowUpAction,
    CashFlowForecast,
    RevenueAnalysis
)
from ai_erp.agents.base import AgentConfig, AgentError
from ai_erp.models.core import Invoice, Client, InvoiceStatus


class TestRevenueIntelligenceAgent:
    """Test suite for Revenue Intelligence Agent."""
    
    @pytest.fixture
    def agent_config(self):
        """Create agent configuration for testing."""
        return AgentConfig(
            name="revenue_intelligence",
            enabled=True,
            timeout_seconds=30,
            llm_model="gpt-3.5-turbo"
        )
    
    @pytest.fixture
    def mock_llm_client(self):
        """Create mock LLM client."""
        mock_client = Mock()
        mock_client.generate = AsyncMock()
        return mock_client
    
    @pytest.fixture
    def agent(self, agent_config, mock_llm_client):
        """Create Revenue Intelligence Agent instance."""
        return RevenueIntelligenceAgent(agent_config, mock_llm_client)
    
    @pytest.fixture
    def sample_clients(self):
        """Create sample clients for testing."""
        return [
            Client(
                id=1,
                name="Reliable Corp",
                email="contact@reliable.com",
                health_score=85.0,
                total_revenue=15000.0,
                last_contact=date.today() - timedelta(days=5)
            ),
            Client(
                id=2,
                name="Moderate Inc",
                email="billing@moderate.com",
                health_score=65.0,
                total_revenue=8000.0,
                last_contact=date.today() - timedelta(days=15)
            ),
            Client(
                id=3,
                name="Risky LLC",
                email="finance@risky.com",
                health_score=45.0,
                total_revenue=3000.0,
                last_contact=date.today() - timedelta(days=45)
            )
        ]
    
    @pytest.fixture
    def sample_invoices(self):
        """Create sample invoices for testing."""
        today = date.today()
        return [
            # Current invoice
            Invoice(
                id=1,
                client_id=1,
                amount=2500.0,
                due_date=today + timedelta(days=15),
                status=InvoiceStatus.SENT
            ),
            # 7 days overdue
            Invoice(
                id=2,
                client_id=2,
                amount=1800.0,
                due_date=today - timedelta(days=7),
                status=InvoiceStatus.OVERDUE
            ),
            # 15 days overdue
            Invoice(
                id=3,
                client_id=3,
                amount=3200.0,
                due_date=today - timedelta(days=15),
                status=InvoiceStatus.OVERDUE
            ),
            # 35 days overdue
            Invoice(
                id=4,
                client_id=3,
                amount=1500.0,
                due_date=today - timedelta(days=35),
                status=InvoiceStatus.OVERDUE
            ),
            # Paid invoice (should be excluded from analysis)
            Invoice(
                id=5,
                client_id=1,
                amount=5000.0,
                due_date=today - timedelta(days=10),
                status=InvoiceStatus.PAID,
                paid_date=today - timedelta(days=5)
            )
        ]
    
    def test_agent_initialization(self, agent_config, mock_llm_client):
        """Test agent initialization."""
        agent = RevenueIntelligenceAgent(agent_config, mock_llm_client)
        
        assert agent.name == "revenue_intelligence"
        assert agent.llm == mock_llm_client
        assert agent.config == agent_config
        assert len(agent.follow_up_rules) == 3
        assert 7 in agent.follow_up_rules
        assert 14 in agent.follow_up_rules
        assert 30 in agent.follow_up_rules
    
    def test_get_capabilities(self, agent):
        """Test agent capabilities."""
        capabilities = agent.get_capabilities()
        
        expected_capabilities = [
            "overdue_invoice_detection",
            "payment_prediction",
            "follow_up_action_generation",
            "cash_flow_forecasting",
            "revenue_risk_analysis"
        ]
        
        assert all(cap in capabilities for cap in expected_capabilities)
        assert len(capabilities) == len(expected_capabilities)
    
    def test_validate_context_success(self, agent):
        """Test successful context validation."""
        context = {
            "invoices": [],
            "clients": [],
            "current_date": date.today()
        }
        
        assert agent.validate_context(context) is True
    
    def test_validate_context_missing_keys(self, agent):
        """Test context validation with missing keys."""
        context = {"invoices": []}
        
        with pytest.raises(AgentError) as exc_info:
            agent.validate_context(context)
        
        assert "Missing required context key" in str(exc_info.value)
        assert exc_info.value.error_code == "CONTEXT_VALIDATION_ERROR"
    
    def test_validate_context_invalid_types(self, agent):
        """Test context validation with invalid types."""
        context = {
            "invoices": "not_a_list",
            "clients": [],
            "current_date": date.today()
        }
        
        with pytest.raises(AgentError) as exc_info:
            agent.validate_context(context)
        
        assert "must be a list" in str(exc_info.value)
        assert exc_info.value.error_code == "CONTEXT_TYPE_ERROR"
    
    @pytest.mark.asyncio
    async def test_execute_success(self, agent, sample_invoices, sample_clients):
        """Test successful agent execution."""
        context = {
            "invoices": [inv.dict() for inv in sample_invoices],
            "clients": [cli.dict() for cli in sample_clients],
            "current_date": date.today()
        }
        
        result = await agent.execute(context)
        
        assert "analysis" in result
        assert "summary" in result
        assert "recommendations" in result
        
        # Check summary data
        summary = result["summary"]
        assert summary["total_outstanding"] > 0
        assert summary["total_overdue"] > 0
        assert summary["overdue_count"] == 3  # 3 overdue invoices
        assert summary["follow_up_actions_count"] >= 0
    
    @pytest.mark.asyncio
    async def test_payment_prediction_reliable_client(self, agent, sample_clients):
        """Test payment prediction for reliable client."""
        reliable_client = sample_clients[0]  # health_score=85, high revenue
        invoice = Invoice(
            id=1,
            client_id=reliable_client.id,
            amount=2000.0,
            due_date=date.today() + timedelta(days=30),
            status=InvoiceStatus.SENT
        )
        
        # Analyze payment pattern
        pattern_info = await agent._analyze_client_payment_pattern(
            reliable_client, invoice, date.today()
        )
        
        assert pattern_info["pattern_type"] == "reliable"
        assert pattern_info["avg_delay_days"] <= 5  # Should be low for reliable client
        assert pattern_info["payment_reliability"] >= 0.8
        
        # Test payment prediction
        predicted_date, confidence, days_delay = agent._predict_payment_date(
            invoice, reliable_client, pattern_info, date.today()
        )
        
        assert confidence >= 0.8  # High confidence for reliable client
        assert days_delay <= 5  # Low delay expected
        assert predicted_date >= invoice.due_date
    
    @pytest.mark.asyncio
    async def test_payment_prediction_risky_client(self, agent, sample_clients):
        """Test payment prediction for risky client."""
        risky_client = sample_clients[2]  # health_score=45, low revenue
        invoice = Invoice(
            id=1,
            client_id=risky_client.id,
            amount=2000.0,
            due_date=date.today() + timedelta(days=30),
            status=InvoiceStatus.SENT
        )
        
        # Analyze payment pattern
        pattern_info = await agent._analyze_client_payment_pattern(
            risky_client, invoice, date.today()
        )
        
        assert pattern_info["pattern_type"] == "risky"
        assert pattern_info["avg_delay_days"] >= 10  # Higher delay for risky client
        assert pattern_info["payment_reliability"] <= 0.6
        
        # Test payment prediction
        predicted_date, confidence, days_delay = agent._predict_payment_date(
            invoice, risky_client, pattern_info, date.today()
        )
        
        assert confidence <= 0.6  # Lower confidence for risky client
        assert days_delay >= 10  # Higher delay expected
    
    def test_follow_up_action_generation_7_days(self, agent, sample_clients):
        """Test follow-up action generation for 7-day overdue invoice."""
        client = sample_clients[0]
        invoice = Invoice(
            id=1,
            client_id=client.id,
            amount=1000.0,
            due_date=date.today() - timedelta(days=7),
            status=InvoiceStatus.OVERDUE
        )
        
        actions = agent._generate_follow_up_actions(
            [invoice], {client.id: client}, date.today()
        )
        
        assert len(actions) == 1
        action = actions[0]
        assert action.action_type == "gentle"
        assert action.days_overdue == 7
        assert action.priority_level == 2
        assert "hope you're doing well" in action.recommended_message.lower()
    
    def test_follow_up_action_generation_15_days(self, agent, sample_clients):
        """Test follow-up action generation for 15-day overdue invoice."""
        client = sample_clients[1]
        invoice = Invoice(
            id=1,
            client_id=client.id,
            amount=2000.0,
            due_date=date.today() - timedelta(days=15),
            status=InvoiceStatus.OVERDUE
        )
        
        actions = agent._generate_follow_up_actions(
            [invoice], {client.id: client}, date.today()
        )
        
        assert len(actions) == 1
        action = actions[0]
        assert action.action_type == "formal"
        assert action.days_overdue == 15
        assert action.priority_level == 3
        assert "formal reminder" in action.recommended_message.lower()
    
    def test_follow_up_action_generation_35_days(self, agent, sample_clients):
        """Test follow-up action generation for 35-day overdue invoice."""
        client = sample_clients[2]
        invoice = Invoice(
            id=1,
            client_id=client.id,
            amount=3000.0,
            due_date=date.today() - timedelta(days=35),
            status=InvoiceStatus.OVERDUE
        )
        
        actions = agent._generate_follow_up_actions(
            [invoice], {client.id: client}, date.today()
        )
        
        assert len(actions) == 1
        action = actions[0]
        assert action.action_type == "urgent"
        assert action.days_overdue == 35
        assert action.priority_level == 5
        assert "urgent" in action.recommended_message.lower()
    
    def test_follow_up_action_no_action_needed(self, agent, sample_clients):
        """Test that no follow-up action is generated for recent invoices."""
        client = sample_clients[0]
        invoice = Invoice(
            id=1,
            client_id=client.id,
            amount=1000.0,
            due_date=date.today() - timedelta(days=3),  # Only 3 days overdue
            status=InvoiceStatus.OVERDUE
        )
        
        actions = agent._generate_follow_up_actions(
            [invoice], {client.id: client}, date.today()
        )
        
        assert len(actions) == 0  # No action needed for < 7 days overdue
    
    def test_cash_flow_forecast_generation(self, agent, sample_invoices):
        """Test cash flow forecast generation."""
        # Create sample predictions
        predictions = [
            PaymentPrediction(
                invoice_id=1,
                predicted_payment_date=date.today() + timedelta(days=5),
                confidence_score=0.9,
                days_delay_predicted=2,
                historical_pattern="reliable"
            ),
            PaymentPrediction(
                invoice_id=2,
                predicted_payment_date=date.today() + timedelta(days=10),
                confidence_score=0.7,
                days_delay_predicted=5,
                historical_pattern="moderate"
            )
        ]
        
        forecasts = agent._generate_cash_flow_forecast(
            sample_invoices, predictions, date.today()
        )
        
        assert len(forecasts) == 31  # 30-day forecast + today
        
        # Check forecast for day 5 (should have payment from invoice 1)
        day_5_forecast = next(
            f for f in forecasts 
            if f.forecast_date == date.today() + timedelta(days=5)
        )
        assert day_5_forecast.expected_inflow > 0
        assert day_5_forecast.confidence_level in ["high", "medium", "low"]
    
    def test_at_risk_revenue_calculation(self, agent, sample_invoices, sample_clients):
        """Test at-risk revenue calculation."""
        client_lookup = {client.id: client for client in sample_clients}
        
        at_risk_revenue = agent._calculate_at_risk_revenue(
            sample_invoices, client_lookup
        )
        
        # Should include revenue from clients with health_score < 70
        # Client 2 (health_score=65) and Client 3 (health_score=45)
        assert at_risk_revenue > 0
        
        # Risky client (health_score=45) should contribute more to at-risk revenue
        risky_client_invoices = [
            inv for inv in sample_invoices if inv.client_id == 3
        ]
        expected_risk_contribution = sum(
            inv.amount * ((70 - 45) / 70) for inv in risky_client_invoices
        )
        
        # At-risk revenue should be at least the contribution from risky client
        assert at_risk_revenue >= expected_risk_contribution * 0.9  # Allow for rounding
    
    @pytest.mark.asyncio
    async def test_revenue_analysis_comprehensive(self, agent, sample_invoices, sample_clients):
        """Test comprehensive revenue analysis."""
        client_lookup = {client.id: client for client in sample_clients}
        
        analysis = await agent._perform_revenue_analysis(
            sample_invoices, client_lookup, date.today()
        )
        
        # Verify basic metrics
        assert analysis.total_outstanding > 0
        assert analysis.total_overdue > 0
        assert analysis.overdue_count == 3  # 3 overdue invoices in sample data
        assert analysis.average_days_overdue > 0
        
        # Verify predictions were generated
        assert len(analysis.payment_predictions) == 4  # 4 unpaid invoices
        
        # Verify follow-up actions
        assert len(analysis.follow_up_actions) == 3  # 3 overdue invoices >= 7 days
        
        # Verify cash flow forecast
        assert len(analysis.cash_flow_forecast) == 31  # 30-day forecast
        
        # Verify at-risk revenue
        assert analysis.at_risk_revenue >= 0
    
    @pytest.mark.asyncio
    async def test_ai_recommendations_without_llm(self, agent_config):
        """Test AI recommendations when LLM is not available."""
        agent = RevenueIntelligenceAgent(agent_config, None)  # No LLM client
        
        analysis = RevenueAnalysis(
            total_outstanding=10000.0,
            total_overdue=5000.0,
            overdue_count=8,
            average_days_overdue=20.0,
            at_risk_revenue=3000.0
        )
        
        recommendations = await agent._generate_ai_recommendations(analysis)
        
        # Should get rule-based recommendations even without LLM
        assert len(recommendations) > 0
        assert any("overdue" in rec.lower() for rec in recommendations)
    
    @pytest.mark.asyncio
    async def test_ai_recommendations_with_llm(self, agent):
        """Test AI recommendations with LLM client."""
        # Mock LLM response
        agent.llm.generate.return_value = Mock(
            content="1. Implement automated follow-ups\n2. Offer early payment discounts\n3. Review payment terms"
        )
        
        analysis = RevenueAnalysis(
            total_outstanding=10000.0,
            total_overdue=5000.0,
            overdue_count=8,
            average_days_overdue=20.0,
            at_risk_revenue=3000.0
        )
        
        recommendations = await agent._generate_ai_recommendations(analysis)
        
        # Should include both rule-based and AI recommendations
        assert len(recommendations) > 3
        assert agent.llm.generate.called
    
    def test_follow_up_message_generation_gentle(self, agent, sample_clients):
        """Test gentle follow-up message generation."""
        client = sample_clients[0]
        invoice = Invoice(
            id=123,
            client_id=client.id,
            amount=1500.0,
            due_date=date(2024, 1, 15),
            status=InvoiceStatus.OVERDUE
        )
        
        message = agent._generate_follow_up_message(
            invoice, client, "gentle", 7
        )
        
        assert client.name in message
        assert "123" in message  # Invoice ID
        assert "$1500.00" in message or "$1,500.00" in message
        assert "hope you're doing well" in message.lower()
        assert "January 15, 2024" in message
    
    def test_follow_up_message_generation_formal(self, agent, sample_clients):
        """Test formal follow-up message generation."""
        client = sample_clients[1]
        invoice = Invoice(
            id=456,
            client_id=client.id,
            amount=2500.0,
            due_date=date(2024, 1, 10),
            status=InvoiceStatus.OVERDUE
        )
        
        message = agent._generate_follow_up_message(
            invoice, client, "formal", 15
        )
        
        assert client.name in message
        assert "456" in message
        assert "formal reminder" in message.lower()
        assert "15 days overdue" in message
        assert "January 10, 2024" in message
    
    def test_follow_up_message_generation_urgent(self, agent, sample_clients):
        """Test urgent follow-up message generation."""
        client = sample_clients[2]
        invoice = Invoice(
            id=789,
            client_id=client.id,
            amount=3000.0,
            due_date=date(2024, 1, 1),
            status=InvoiceStatus.OVERDUE
        )
        
        message = agent._generate_follow_up_message(
            invoice, client, "urgent", 35
        )
        
        assert client.name in message
        assert "789" in message
        assert "urgent" in message.lower()
        assert "35 days overdue" in message
        assert "cash flow" in message.lower()
    
    @pytest.mark.asyncio
    async def test_payment_pattern_caching(self, agent, sample_clients):
        """Test that payment patterns are cached properly."""
        client = sample_clients[0]
        invoice = Invoice(
            id=1,
            client_id=client.id,
            amount=1000.0,
            due_date=date.today(),
            status=InvoiceStatus.SENT
        )
        
        # First call should calculate and cache
        pattern1 = await agent._analyze_client_payment_pattern(
            client, invoice, date.today()
        )
        
        # Second call should use cache
        pattern2 = await agent._analyze_client_payment_pattern(
            client, invoice, date.today()
        )
        
        assert pattern1 == pattern2
        assert f"client_{client.id}" in agent._payment_patterns_cache
    
    def test_prediction_date_not_in_past(self, agent, sample_clients):
        """Test that predicted payment dates are never in the past."""
        client = sample_clients[0]
        overdue_invoice = Invoice(
            id=1,
            client_id=client.id,
            amount=1000.0,
            due_date=date.today() - timedelta(days=30),  # 30 days overdue
            status=InvoiceStatus.OVERDUE
        )
        
        pattern_info = {
            "pattern_type": "reliable",
            "avg_delay_days": 2,
            "payment_reliability": 0.9,
            "sample_size": 1
        }
        
        predicted_date, confidence, days_delay = agent._predict_payment_date(
            overdue_invoice, client, pattern_info, date.today()
        )
        
        assert predicted_date >= date.today()
        assert confidence < 0.9  # Should be reduced for overdue invoice
    
    @pytest.mark.asyncio
    async def test_execute_with_string_date(self, agent, sample_invoices, sample_clients):
        """Test execution with string date in context."""
        context = {
            "invoices": [inv.dict() for inv in sample_invoices],
            "clients": [cli.dict() for cli in sample_clients],
            "current_date": date.today().isoformat()  # String date
        }
        
        result = await agent.execute(context)
        
        assert "analysis" in result
        assert "summary" in result
        assert result["summary"]["overdue_count"] == 3