"""Unit tests for Client Health Agent."""

import pytest
from datetime import date, datetime, timedelta
from unittest.mock import Mock, AsyncMock

from ai_erp.agents.client_health import ClientHealthAgent, ClientHealthScore, OutreachRecommendation
from ai_erp.agents.base import AgentConfig, AgentError
from ai_erp.models.core import Client, Invoice, EmailInsight, InvoiceStatus


class TestClientHealthAgent:
    """Test suite for Client Health Agent."""
    
    @pytest.fixture
    def agent_config(self):
        """Create agent configuration for testing."""
        return AgentConfig(
            name="ClientHealthAgent",
            enabled=True,
            timeout_seconds=30,
            llm_model="gpt-3.5-turbo"
        )
    
    @pytest.fixture
    def agent(self, agent_config):
        """Create Client Health Agent instance."""
        return ClientHealthAgent(agent_config)
    
    @pytest.fixture
    def sample_client(self):
        """Create sample client for testing."""
        return Client(
            id=1,
            name="Test Client",
            email="test@example.com",
            health_score=85.0,
            last_contact=date.today() - timedelta(days=5),
            total_revenue=15000.0
        )
    
    @pytest.fixture
    def at_risk_client(self):
        """Create at-risk client for testing."""
        return Client(
            id=2,
            name="At Risk Client", 
            email="atrisk@example.com",
            health_score=45.0,
            last_contact=date.today() - timedelta(days=45),
            total_revenue=5000.0
        )
    
    @pytest.fixture
    def sample_invoices(self):
        """Create sample invoices for testing."""
        return [
            Invoice(
                id=1,
                client_id=1,
                amount=1000.0,
                due_date=date.today() - timedelta(days=5),
                status=InvoiceStatus.PAID,
                paid_date=date.today() - timedelta(days=3)
            ),
            Invoice(
                id=2,
                client_id=1,
                amount=2000.0,
                due_date=date.today() + timedelta(days=30),
                status=InvoiceStatus.SENT
            ),
            Invoice(
                id=3,
                client_id=2,
                amount=500.0,
                due_date=date.today() - timedelta(days=15),
                status=InvoiceStatus.OVERDUE
            )
        ]
    
    @pytest.fixture
    def sample_email_insights(self):
        """Create sample email insights for testing."""
        return [
            EmailInsight(
                id=1,
                client_id=1,
                sentiment_score=0.7,
                action_items=["Follow up on proposal"],
                urgency_level=2,
                processed_at=datetime.now() - timedelta(days=2)
            ),
            EmailInsight(
                id=2,
                client_id=2,
                sentiment_score=-0.4,
                action_items=["Address concerns", "Schedule meeting"],
                urgency_level=4,
                processed_at=datetime.now() - timedelta(days=1)
            )
        ]
    
    def test_agent_initialization(self, agent_config):
        """Test agent initialization."""
        agent = ClientHealthAgent(agent_config)
        
        assert agent.name == "ClientHealthAgent"
        assert agent.at_risk_threshold == 70.0
        assert agent.critical_threshold == 50.0
        assert agent.config == agent_config
    
    def test_get_capabilities(self, agent):
        """Test agent capabilities."""
        capabilities = agent.get_capabilities()
        
        expected_capabilities = [
            "client_health_scoring",
            "at_risk_identification",
            "outreach_recommendations", 
            "health_trend_analysis",
            "relationship_monitoring"
        ]
        
        assert all(cap in capabilities for cap in expected_capabilities)
    
    def test_validate_context_success(self, agent, sample_client, sample_invoices, sample_email_insights):
        """Test successful context validation."""
        context = {
            "clients": [sample_client],
            "invoices": sample_invoices,
            "email_insights": sample_email_insights
        }
        
        assert agent.validate_context(context) is True
    
    def test_validate_context_missing_keys(self, agent):
        """Test context validation with missing keys."""
        context = {"clients": []}
        
        with pytest.raises(AgentError) as exc_info:
            agent.validate_context(context)
        
        assert "Missing required context keys" in str(exc_info.value)
        assert exc_info.value.error_code == "CONTEXT_VALIDATION_ERROR"
    
    def test_validate_context_wrong_types(self, agent):
        """Test context validation with wrong data types."""
        context = {
            "clients": "not a list",
            "invoices": [],
            "email_insights": []
        }
        
        with pytest.raises(AgentError) as exc_info:
            agent.validate_context(context)
        
        assert "must be a list" in str(exc_info.value)
        assert exc_info.value.error_code == "CONTEXT_TYPE_ERROR"
    
    def test_calculate_health_score_healthy_client(self, agent, sample_client, sample_invoices, sample_email_insights):
        """Test health score calculation for healthy client."""
        health_score = agent.calculate_health_score(sample_client, sample_email_insights, sample_invoices)
        
        assert isinstance(health_score, ClientHealthScore)
        assert health_score.client_id == sample_client.id
        assert health_score.total_score > 70.0  # Should be healthy
        assert not health_score.is_at_risk
        assert health_score.contact_recency_score > 30.0  # Recent contact
        assert health_score.email_sentiment_score > 25.0  # Positive sentiment
        assert health_score.payment_history_score > 25.0  # Good payment history
    
    def test_calculate_health_score_at_risk_client(self, agent, at_risk_client, sample_invoices, sample_email_insights):
        """Test health score calculation for at-risk client."""
        health_score = agent.calculate_health_score(at_risk_client, sample_email_insights, sample_invoices)
        
        assert isinstance(health_score, ClientHealthScore)
        assert health_score.client_id == at_risk_client.id
        assert health_score.total_score < 70.0  # Should be at-risk
        assert health_score.is_at_risk
        assert len(health_score.risk_factors) > 0
    
    def test_contact_recency_scoring(self, agent, sample_client):
        """Test contact recency scoring algorithm."""
        # Test recent contact (within 7 days)
        sample_client.last_contact = date.today() - timedelta(days=3)
        score, risks = agent._calculate_contact_recency_score(sample_client)
        assert score == 40.0
        assert len(risks) == 0
        
        # Test moderate contact (8-14 days)
        sample_client.last_contact = date.today() - timedelta(days=10)
        score, risks = agent._calculate_contact_recency_score(sample_client)
        assert score == 35.0
        assert len(risks) == 0
        
        # Test infrequent contact (15-30 days)
        sample_client.last_contact = date.today() - timedelta(days=20)
        score, risks = agent._calculate_contact_recency_score(sample_client)
        assert score == 25.0
        assert len(risks) == 1
        assert "Infrequent contact" in risks[0]
        
        # Test limited contact (31-60 days)
        sample_client.last_contact = date.today() - timedelta(days=45)
        score, risks = agent._calculate_contact_recency_score(sample_client)
        assert score == 10.0
        assert len(risks) == 1
        assert "Limited contact" in risks[0]
        
        # Test no recent contact (>60 days)
        sample_client.last_contact = date.today() - timedelta(days=90)
        score, risks = agent._calculate_contact_recency_score(sample_client)
        assert score == 0.0
        assert len(risks) == 1
        assert ">60 days" in risks[0]
        
        # Test no contact history
        sample_client.last_contact = None
        score, risks = agent._calculate_contact_recency_score(sample_client)
        assert score == 0.0
        assert len(risks) == 1
        assert "No contact history" in risks[0]
    
    def test_sentiment_scoring(self, agent):
        """Test email sentiment scoring algorithm."""
        # Test positive sentiment
        positive_insights = [
            EmailInsight(
                id=1, client_id=1, sentiment_score=0.8, action_items=[], urgency_level=1,
                processed_at=datetime.now() - timedelta(days=1)
            )
        ]
        score, risks = agent._calculate_sentiment_score(positive_insights)
        assert score == 30.0
        assert len(risks) == 0
        
        # Test neutral sentiment
        neutral_insights = [
            EmailInsight(
                id=1, client_id=1, sentiment_score=0.05, action_items=[], urgency_level=1,
                processed_at=datetime.now() - timedelta(days=1)
            )
        ]
        score, risks = agent._calculate_sentiment_score(neutral_insights)
        assert score == 25.0
        assert len(risks) == 0
        
        # Test slightly negative sentiment
        slightly_negative_insights = [
            EmailInsight(
                id=1, client_id=1, sentiment_score=-0.2, action_items=[], urgency_level=1,
                processed_at=datetime.now() - timedelta(days=1)
            )
        ]
        score, risks = agent._calculate_sentiment_score(slightly_negative_insights)
        assert score == 15.0
        assert len(risks) == 1
        assert "Slightly negative" in risks[0]
        
        # Test negative sentiment
        negative_insights = [
            EmailInsight(
                id=1, client_id=1, sentiment_score=-0.4, action_items=[], urgency_level=1,
                processed_at=datetime.now() - timedelta(days=1)
            )
        ]
        score, risks = agent._calculate_sentiment_score(negative_insights)
        assert score == 5.0
        assert len(risks) == 1
        assert "Negative email sentiment" in risks[0]
        
        # Test very negative sentiment
        very_negative_insights = [
            EmailInsight(
                id=1, client_id=1, sentiment_score=-0.8, action_items=[], urgency_level=1,
                processed_at=datetime.now() - timedelta(days=1)
            )
        ]
        score, risks = agent._calculate_sentiment_score(very_negative_insights)
        assert score == 0.0
        assert len(risks) == 1
        assert "Very negative" in risks[0]
        
        # Test no insights
        score, risks = agent._calculate_sentiment_score([])
        assert score == 15.0  # Neutral score
        assert len(risks) == 0
    
    def test_payment_history_scoring(self, agent):
        """Test payment history scoring algorithm."""
        client_id = 1
        
        # Test perfect payment history
        good_invoices = [
            Invoice(id=1, client_id=client_id, amount=1000.0, due_date=date.today() - timedelta(days=30),
                   status=InvoiceStatus.PAID, paid_date=date.today() - timedelta(days=32)),
            Invoice(id=2, client_id=client_id, amount=2000.0, due_date=date.today() - timedelta(days=15),
                   status=InvoiceStatus.PAID, paid_date=date.today() - timedelta(days=16))
        ]
        score, risks = agent._calculate_payment_history_score(good_invoices)
        assert score == 30.0
        assert len(risks) == 0
        
        # Test some overdue invoices
        mixed_invoices = [
            Invoice(id=1, client_id=client_id, amount=1000.0, due_date=date.today() - timedelta(days=30),
                   status=InvoiceStatus.PAID, paid_date=date.today() - timedelta(days=32)),
            Invoice(id=2, client_id=client_id, amount=2000.0, due_date=date.today() - timedelta(days=5),
                   status=InvoiceStatus.OVERDUE)
        ]
        score, risks = agent._calculate_payment_history_score(mixed_invoices)
        assert score == 25.0  # Some overdue
        assert len(risks) == 1
        assert "Some overdue" in risks[0]
        
        # Test high overdue ratio
        bad_invoices = [
            Invoice(id=1, client_id=client_id, amount=1000.0, due_date=date.today() - timedelta(days=10),
                   status=InvoiceStatus.OVERDUE),
            Invoice(id=2, client_id=client_id, amount=2000.0, due_date=date.today() - timedelta(days=5),
                   status=InvoiceStatus.OVERDUE)
        ]
        score, risks = agent._calculate_payment_history_score(bad_invoices)
        assert score == 0.0  # High overdue ratio (100%)
        assert len(risks) == 1
        assert "High overdue ratio" in risks[0]
        
        # Test no invoices (new client)
        score, risks = agent._calculate_payment_history_score([])
        assert score == 20.0  # Neutral score for new clients
        assert len(risks) == 0
    
    @pytest.mark.asyncio
    async def test_execute_success(self, agent, sample_client, at_risk_client, sample_invoices, sample_email_insights):
        """Test successful agent execution."""
        context = {
            "clients": [sample_client, at_risk_client],
            "invoices": sample_invoices,
            "email_insights": sample_email_insights
        }
        
        results = await agent.execute(context)
        
        assert "health_updates" in results
        assert "at_risk_clients" in results
        assert "outreach_recommendations" in results
        assert "summary" in results
        
        # Check health updates
        assert len(results["health_updates"]) == 2
        health_update = results["health_updates"][0]
        assert "client_id" in health_update
        assert "total_score" in health_update
        assert "is_at_risk" in health_update
        
        # Check at-risk clients
        assert len(results["at_risk_clients"]) >= 1  # At least the at-risk client
        at_risk = results["at_risk_clients"][0]
        assert "client_id" in at_risk
        assert "client_name" in at_risk
        assert "health_score" in at_risk
        assert "risk_factors" in at_risk
        
        # Check summary
        summary = results["summary"]
        assert summary["total_clients"] == 2
        assert summary["at_risk_count"] >= 1
        assert "average_health_score" in summary
    
    @pytest.mark.asyncio
    async def test_generate_outreach_recommendations(self, agent, at_risk_client, sample_invoices, sample_email_insights):
        """Test outreach recommendation generation."""
        recommendations = await agent.generate_outreach_recommendations(
            at_risk_client, sample_email_insights, sample_invoices
        )
        
        assert len(recommendations) > 0
        
        for rec in recommendations:
            assert isinstance(rec, OutreachRecommendation)
            assert rec.client_id == at_risk_client.id
            assert rec.recommendation_type in [
                "contact_outreach", "relationship_repair", "payment_follow_up", "general_outreach"
            ]
            assert rec.priority in ["high", "medium", "low"]
            assert len(rec.suggested_action) > 0
            assert len(rec.reason) > 0
            assert 0 <= rec.confidence_score <= 1
    
    def test_health_score_clamping(self, agent, sample_client):
        """Test that health scores are properly clamped to 0-100 range."""
        # Create extreme negative conditions
        sample_client.last_contact = None  # No contact history
        
        # Very negative email insights
        negative_insights = [
            EmailInsight(
                id=1, client_id=sample_client.id, sentiment_score=-1.0, 
                action_items=[], urgency_level=5,
                processed_at=datetime.now() - timedelta(days=1)
            )
        ]
        
        # All overdue invoices
        overdue_invoices = [
            Invoice(
                id=1, client_id=sample_client.id, amount=1000.0,
                due_date=date.today() - timedelta(days=60),
                status=InvoiceStatus.OVERDUE
            ),
            Invoice(
                id=2, client_id=sample_client.id, amount=2000.0,
                due_date=date.today() - timedelta(days=45),
                status=InvoiceStatus.OVERDUE
            )
        ]
        
        health_score = agent.calculate_health_score(sample_client, negative_insights, overdue_invoices)
        
        # Score should be clamped to valid range
        assert 0 <= health_score.total_score <= 100
        assert 0 <= health_score.contact_recency_score <= 40
        assert 0 <= health_score.email_sentiment_score <= 30
        assert 0 <= health_score.payment_history_score <= 30
        
        # Should definitely be at-risk
        assert health_score.is_at_risk
        assert len(health_score.risk_factors) > 0
    
    def test_declining_sentiment_trend_detection(self, agent):
        """Test detection of declining sentiment trends."""
        # Create declining sentiment trend
        declining_insights = [
            EmailInsight(
                id=1, client_id=1, sentiment_score=0.5, action_items=[], urgency_level=1,
                processed_at=datetime.now() - timedelta(days=6)
            ),
            EmailInsight(
                id=2, client_id=1, sentiment_score=0.2, action_items=[], urgency_level=2,
                processed_at=datetime.now() - timedelta(days=3)
            ),
            EmailInsight(
                id=3, client_id=1, sentiment_score=-0.1, action_items=[], urgency_level=3,
                processed_at=datetime.now() - timedelta(days=1)
            )
        ]
        
        score, risks = agent._calculate_sentiment_score(declining_insights)
        
        # Should detect declining trend
        assert any("Declining sentiment trend" in risk for risk in risks)
        # Score should be reduced due to trend
        assert score < 25.0  # Base neutral score with trend penalty
    
    @pytest.mark.asyncio
    async def test_execute_with_invalid_context(self, agent):
        """Test agent execution with invalid context."""
        invalid_context = {"clients": "not a list"}
        
        with pytest.raises(AgentError):
            await agent.execute(invalid_context)
    
    def test_severely_overdue_invoice_penalty(self, agent):
        """Test penalty for severely overdue invoices."""
        client_id = 1
        
        # Create invoices with one severely overdue
        invoices_with_severe_overdue = [
            Invoice(
                id=1, client_id=client_id, amount=1000.0,
                due_date=date.today() - timedelta(days=45),  # 45 days overdue
                status=InvoiceStatus.OVERDUE
            ),
            Invoice(
                id=2, client_id=client_id, amount=2000.0,
                due_date=date.today() + timedelta(days=30),
                status=InvoiceStatus.SENT
            )
        ]
        
        score, risks = agent._calculate_payment_history_score(invoices_with_severe_overdue)
        
        # Should have penalty for severely overdue invoice
        assert any(">30 days" in risk for risk in risks)
        # Score should be significantly reduced
        assert score < 15.0  # Base score with severe penalty
    
    def test_late_payment_history_penalty(self, agent):
        """Test penalty for history of late payments."""
        client_id = 1
        
        # Create invoices with late payment history
        late_payment_invoices = [
            Invoice(
                id=1, client_id=client_id, amount=1000.0,
                due_date=date.today() - timedelta(days=50),
                status=InvoiceStatus.PAID,
                paid_date=date.today() - timedelta(days=30)  # 20 days late
            ),
            Invoice(
                id=2, client_id=client_id, amount=2000.0,
                due_date=date.today() - timedelta(days=30),
                status=InvoiceStatus.PAID,
                paid_date=date.today() - timedelta(days=15)  # 15 days late
            )
        ]
        
        score, risks = agent._calculate_payment_history_score(late_payment_invoices)
        
        # Should detect late payment history
        assert any("late payments" in risk for risk in risks)
        # Score should be reduced but not as severely as overdue
        assert score < 30.0 and score > 20.0