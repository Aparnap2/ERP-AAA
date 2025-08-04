"""Unit tests for base agent architecture."""

import pytest
import asyncio
from datetime import datetime
from unittest.mock import Mock, AsyncMock, patch
from typing import Dict, Any, List

from ai_erp.agents.base import (
    BaseAgent,
    AgentConfig,
    AgentExecutionResult,
    AgentStatus,
    AgentError,
    ErrorSeverity
)


class MockAgent(BaseAgent):
    """Mock agent for testing."""
    
    def __init__(self, config: AgentConfig, should_fail: bool = False):
        super().__init__(config)
        self.should_fail = should_fail
        self.execution_calls = []
    
    async def execute(self, context: Dict[str, Any]) -> Dict[str, Any]:
        """Mock execute method."""
        self.execution_calls.append(context)
        
        if self.should_fail:
            raise AgentError(
                "Mock execution failure",
                ErrorSeverity.HIGH,
                "MOCK_ERROR"
            )
        
        return {
            "status": "success",
            "processed_items": len(context.get("items", [])),
            "timestamp": datetime.now().isoformat()
        }
    
    def get_capabilities(self) -> List[str]:
        """Return mock capabilities."""
        return ["mock_processing", "test_execution"]
    
    def validate_context(self, context: Dict[str, Any]) -> bool:
        """Validate mock context."""
        return "items" in context


class TestAgentConfig:
    """Test AgentConfig model."""
    
    def test_agent_config_creation(self):
        """Test creating agent configuration."""
        config = AgentConfig(
            name="test_agent",
            enabled=True,
            timeout_seconds=30,
            llm_model="gpt-3.5-turbo"
        )
        
        assert config.name == "test_agent"
        assert config.enabled is True
        assert config.timeout_seconds == 30
        assert config.llm_model == "gpt-3.5-turbo"
        assert config.temperature == 0.1  # default
        assert config.max_tokens == 1000  # default
    
    def test_agent_config_validation(self):
        """Test agent configuration validation."""
        # Test invalid timeout
        with pytest.raises(ValueError):
            AgentConfig(name="test", timeout_seconds=0)
        
        # Test invalid retry attempts
        with pytest.raises(ValueError):
            AgentConfig(name="test", retry_attempts=-1)
        
        # Test invalid temperature
        with pytest.raises(ValueError):
            AgentConfig(name="test", temperature=3.0)
    
    def test_agent_config_defaults(self):
        """Test agent configuration defaults."""
        config = AgentConfig(name="test")
        
        assert config.enabled is True
        assert config.timeout_seconds == 30
        assert config.retry_attempts == 3
        assert config.log_level == "INFO"
        assert config.temperature == 0.1
        assert config.max_tokens == 1000


class TestAgentError:
    """Test AgentError exception."""
    
    def test_agent_error_creation(self):
        """Test creating agent error."""
        error = AgentError(
            "Test error",
            ErrorSeverity.HIGH,
            "TEST_ERROR",
            {"context": "test"}
        )
        
        assert error.message == "Test error"
        assert error.severity == ErrorSeverity.HIGH
        assert error.error_code == "TEST_ERROR"
        assert error.context == {"context": "test"}
    
    def test_agent_error_defaults(self):
        """Test agent error defaults."""
        error = AgentError("Test error")
        
        assert error.severity == ErrorSeverity.MEDIUM
        assert error.error_code == "AGENT_ERROR"
        assert error.context == {}


class TestAgentExecutionResult:
    """Test AgentExecutionResult model."""
    
    def test_execution_result_creation(self):
        """Test creating execution result."""
        result = AgentExecutionResult(
            agent_name="test_agent",
            status=AgentStatus.SUCCESS,
            execution_time_ms=1500,
            results={"processed": 10}
        )
        
        assert result.agent_name == "test_agent"
        assert result.status == AgentStatus.SUCCESS
        assert result.execution_time_ms == 1500
        assert result.results == {"processed": 10}
        assert result.error_message is None
    
    def test_execution_result_error(self):
        """Test execution result with error."""
        result = AgentExecutionResult(
            agent_name="test_agent",
            status=AgentStatus.ERROR,
            execution_time_ms=500,
            error_message="Test error",
            error_code="TEST_ERROR"
        )
        
        assert result.status == AgentStatus.ERROR
        assert result.error_message == "Test error"
        assert result.error_code == "TEST_ERROR"


class TestBaseAgent:
    """Test BaseAgent abstract class."""
    
    @pytest.fixture
    def agent_config(self):
        """Create test agent configuration."""
        return AgentConfig(
            name="test_agent",
            timeout_seconds=10,
            llm_model="gpt-3.5-turbo"
        )
    
    @pytest.fixture
    def mock_agent(self, agent_config):
        """Create mock agent for testing."""
        return MockAgent(agent_config)
    
    @pytest.fixture
    def failing_agent(self, agent_config):
        """Create failing mock agent for testing."""
        return MockAgent(agent_config, should_fail=True)
    
    def test_agent_initialization(self, mock_agent):
        """Test agent initialization."""
        assert mock_agent.name == "test_agent"
        assert mock_agent.status == AgentStatus.IDLE
        assert mock_agent.config.name == "test_agent"
        assert mock_agent._execution_count == 0
        assert mock_agent._error_count == 0
    
    @pytest.mark.asyncio
    async def test_successful_execution(self, mock_agent):
        """Test successful agent execution."""
        context = {"items": [1, 2, 3]}
        
        result = await mock_agent.run(context)
        
        assert result.status == AgentStatus.SUCCESS
        assert result.agent_name == "test_agent"
        assert result.execution_time_ms > 0
        assert result.results["processed_items"] == 3
        assert result.error_message is None
        
        # Check agent state
        assert mock_agent.status == AgentStatus.SUCCESS
        assert mock_agent._execution_count == 1
        assert mock_agent._error_count == 0
    
    @pytest.mark.asyncio
    async def test_failed_execution(self, failing_agent):
        """Test failed agent execution."""
        context = {"items": [1, 2, 3]}
        
        result = await failing_agent.run(context)
        
        assert result.status == AgentStatus.ERROR
        assert result.agent_name == "test_agent"
        assert result.execution_time_ms > 0
        assert result.error_message == "Mock execution failure"
        assert result.error_code == "MOCK_ERROR"
        
        # Check agent state
        assert failing_agent.status == AgentStatus.ERROR
        assert failing_agent._execution_count == 1
        assert failing_agent._error_count == 1
    
    @pytest.mark.asyncio
    async def test_context_validation_failure(self, mock_agent):
        """Test execution with invalid context."""
        context = {"invalid": "context"}  # Missing 'items' key
        
        result = await mock_agent.run(context)
        
        assert result.status == AgentStatus.ERROR
        assert "Context validation failed" in result.error_message
        assert result.error_code == "CONTEXT_VALIDATION_ERROR"
    
    def test_get_metrics(self, mock_agent):
        """Test getting agent metrics."""
        # Initial metrics
        metrics = mock_agent.get_metrics()
        
        assert metrics["execution_count"] == 0
        assert metrics["total_execution_time_ms"] == 0
        assert metrics["average_execution_time_ms"] == 0
        assert metrics["error_count"] == 0
        assert metrics["error_rate"] == 0
        assert metrics["current_status"] == "idle"
    
    @pytest.mark.asyncio
    async def test_metrics_update(self, mock_agent):
        """Test metrics update after execution."""
        context = {"items": [1, 2, 3]}
        
        # Execute agent
        await mock_agent.run(context)
        
        # Check updated metrics
        metrics = mock_agent.get_metrics()
        
        assert metrics["execution_count"] == 1
        assert metrics["total_execution_time_ms"] > 0
        assert metrics["average_execution_time_ms"] > 0
        assert metrics["last_execution_time_ms"] > 0
        assert metrics["error_count"] == 0
        assert metrics["error_rate"] == 0
        assert metrics["current_status"] == "success"
    
    @pytest.mark.asyncio
    async def test_error_metrics(self, failing_agent):
        """Test error metrics tracking."""
        context = {"items": [1, 2, 3]}
        
        # Execute failing agent
        await failing_agent.run(context)
        
        # Check error metrics
        metrics = failing_agent.get_metrics()
        
        assert metrics["execution_count"] == 1
        assert metrics["error_count"] == 1
        assert metrics["error_rate"] == 1.0
        assert metrics["current_status"] == "error"
    
    def test_reset_metrics(self, mock_agent):
        """Test resetting agent metrics."""
        # Simulate some executions
        mock_agent._execution_count = 5
        mock_agent._error_count = 2
        mock_agent._total_execution_time = 1000
        mock_agent._last_execution_time = 200
        
        # Reset metrics
        mock_agent.reset_metrics()
        
        # Check reset values
        metrics = mock_agent.get_metrics()
        assert metrics["execution_count"] == 0
        assert metrics["error_count"] == 0
        assert metrics["total_execution_time_ms"] == 0
        assert metrics["last_execution_time_ms"] is None
    
    def test_agent_string_representation(self, mock_agent):
        """Test agent string representations."""
        str_repr = str(mock_agent)
        assert "MockAgent" in str_repr
        assert "test_agent" in str_repr
        assert "idle" in str_repr
        
        repr_str = repr(mock_agent)
        assert "MockAgent" in repr_str
        assert "test_agent" in repr_str
        assert "executions=0" in repr_str
        assert "errors=0" in repr_str
    
    def test_get_capabilities(self, mock_agent):
        """Test getting agent capabilities."""
        capabilities = mock_agent.get_capabilities()
        
        assert isinstance(capabilities, list)
        assert "mock_processing" in capabilities
        assert "test_execution" in capabilities
    
    @pytest.mark.asyncio
    async def test_multiple_executions(self, mock_agent):
        """Test multiple agent executions."""
        contexts = [
            {"items": [1, 2]},
            {"items": [3, 4, 5]},
            {"items": [6]}
        ]
        
        results = []
        for context in contexts:
            result = await mock_agent.run(context)
            results.append(result)
        
        # Check all executions succeeded
        assert all(r.status == AgentStatus.SUCCESS for r in results)
        assert len(mock_agent.execution_calls) == 3
        
        # Check metrics
        metrics = mock_agent.get_metrics()
        assert metrics["execution_count"] == 3
        assert metrics["error_count"] == 0
        assert metrics["error_rate"] == 0.0
    
    @pytest.mark.asyncio
    async def test_mixed_success_failure(self, agent_config):
        """Test agent with mixed success and failure."""
        # Create agent that fails on second execution
        class ConditionalFailAgent(MockAgent):
            def __init__(self, config):
                super().__init__(config)
                self.call_count = 0
            
            async def execute(self, context):
                self.call_count += 1
                if self.call_count == 2:
                    raise AgentError("Second call fails", ErrorSeverity.MEDIUM, "SECOND_FAIL")
                return await super().execute(context)
        
        agent = ConditionalFailAgent(agent_config)
        context = {"items": [1, 2, 3]}
        
        # First execution - success
        result1 = await agent.run(context)
        assert result1.status == AgentStatus.SUCCESS
        
        # Second execution - failure
        result2 = await agent.run(context)
        assert result2.status == AgentStatus.ERROR
        assert result2.error_code == "SECOND_FAIL"
        
        # Third execution - success
        result3 = await agent.run(context)
        assert result3.status == AgentStatus.SUCCESS
        
        # Check final metrics
        metrics = agent.get_metrics()
        assert metrics["execution_count"] == 3
        assert metrics["error_count"] == 1
        assert metrics["error_rate"] == 1/3