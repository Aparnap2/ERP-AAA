"""Unit tests for agent orchestrator."""

import pytest
import asyncio
from datetime import datetime
from unittest.mock import Mock, AsyncMock, patch
from typing import Dict, Any, List

from ai_erp.agents.orchestrator import (
    AgentOrchestrator,
    WorkflowNode,
    WorkflowState,
    WorkflowStatus
)
from ai_erp.agents.base import (
    BaseAgent,
    AgentConfig,
    AgentExecutionResult,
    AgentStatus,
    AgentError,
    ErrorSeverity
)
from ai_erp.agents.llm_client import LLMConfig


class MockTestAgent(BaseAgent):
    """Mock agent for orchestrator testing."""
    
    def __init__(self, name: str, should_fail: bool = False, execution_delay: float = 0.1):
        config = AgentConfig(name=name)
        super().__init__(config)
        self.should_fail = should_fail
        self.execution_delay = execution_delay
        self.execution_calls = []
    
    async def execute(self, context: Dict[str, Any]) -> Dict[str, Any]:
        """Mock execute method."""
        await asyncio.sleep(self.execution_delay)
        self.execution_calls.append(context)
        
        if self.should_fail:
            raise AgentError(
                f"Mock failure in {self.name}",
                ErrorSeverity.HIGH,
                "MOCK_FAILURE"
            )
        
        return {
            "agent": self.name,
            "processed": True,
            "context_keys": list(context.keys())
        }
    
    def get_capabilities(self) -> List[str]:
        """Return mock capabilities."""
        return [f"{self.name}_capability"]
    
    def validate_context(self, context: Dict[str, Any]) -> bool:
        """Validate mock context."""
        return True


class TestWorkflowState:
    """Test WorkflowState model."""
    
    def test_workflow_state_creation(self):
        """Test creating workflow state."""
        state = WorkflowState(
            workflow_id="test_workflow_001",
            context={"key": "value"},
            results={"step1": "completed"}
        )
        
        assert state.workflow_id == "test_workflow_001"
        assert state.status == WorkflowStatus.PENDING
        assert state.context == {"key": "value"}
        assert state.results == {"step1": "completed"}
        assert state.agent_results == {}
        assert state.errors == []
        assert state.started_at is None
        assert state.completed_at is None
    
    def test_workflow_state_defaults(self):
        """Test workflow state defaults."""
        state = WorkflowState(workflow_id="test")
        
        assert state.status == WorkflowStatus.PENDING
        assert state.context == {}
        assert state.results == {}
        assert state.agent_results == {}
        assert state.errors == []


class TestWorkflowNode:
    """Test WorkflowNode model."""
    
    def test_workflow_node_creation(self):
        """Test creating workflow node."""
        agent = MockTestAgent("test_agent")
        
        node = WorkflowNode(
            name="test_node",
            agent=agent,
            dependencies=["dep1", "dep2"],
            critical=True
        )
        
        assert node.name == "test_node"
        assert node.agent == agent
        assert node.dependencies == ["dep1", "dep2"]
        assert node.condition is None
        assert node.retry_on_failure is True
        assert node.critical is True
    
    def test_workflow_node_defaults(self):
        """Test workflow node defaults."""
        agent = MockTestAgent("test_agent")
        node = WorkflowNode(name="test_node", agent=agent)
        
        assert node.dependencies == []
        assert node.condition is None
        assert node.retry_on_failure is True
        assert node.critical is False


class TestAgentOrchestrator:
    """Test AgentOrchestrator."""
    
    @pytest.fixture
    def llm_config(self):
        """Create test LLM configuration."""
        return LLMConfig(
            primary_provider="openrouter",
            openrouter_api_key="test-key"
        )
    
    @pytest.fixture
    def orchestrator(self, llm_config):
        """Create agent orchestrator."""
        return AgentOrchestrator(llm_config)
    
    @pytest.fixture
    def test_agents(self):
        """Create test agents."""
        return {
            "agent1": MockTestAgent("agent1"),
            "agent2": MockTestAgent("agent2"),
            "agent3": MockTestAgent("agent3"),
            "failing_agent": MockTestAgent("failing_agent", should_fail=True)
        }
    
    def test_orchestrator_initialization(self, orchestrator):
        """Test orchestrator initialization."""
        assert orchestrator._agents == {}
        assert orchestrator._workflows == {}
        assert orchestrator._workflow_nodes == {}
        assert orchestrator._active_workflows == {}
    
    def test_register_agent(self, orchestrator, test_agents):
        """Test registering agents."""
        agent = test_agents["agent1"]
        orchestrator.register_agent(agent)
        
        assert "agent1" in orchestrator._agents
        assert orchestrator._agents["agent1"] == agent
    
    def test_create_simple_workflow(self, orchestrator, test_agents):
        """Test creating a simple workflow."""
        # Register agents
        orchestrator.register_agent(test_agents["agent1"])
        orchestrator.register_agent(test_agents["agent2"])
        
        # Create workflow nodes
        nodes = [
            WorkflowNode(name="step1", agent=test_agents["agent1"]),
            WorkflowNode(name="step2", agent=test_agents["agent2"], dependencies=["step1"])
        ]
        
        # Create workflow
        workflow = orchestrator.create_workflow("test_workflow", nodes)
        
        assert "test_workflow" in orchestrator._workflows
        assert "test_workflow" in orchestrator._workflow_nodes
        assert len(orchestrator._workflow_nodes["test_workflow"]) == 2
    
    def test_create_workflow_validation_duplicate_names(self, orchestrator, test_agents):
        """Test workflow validation with duplicate node names."""
        nodes = [
            WorkflowNode(name="step1", agent=test_agents["agent1"]),
            WorkflowNode(name="step1", agent=test_agents["agent2"])  # Duplicate name
        ]
        
        with pytest.raises(ValueError) as exc_info:
            orchestrator.create_workflow("test_workflow", nodes)
        
        assert "Duplicate node names" in str(exc_info.value)
    
    def test_create_workflow_validation_missing_dependency(self, orchestrator, test_agents):
        """Test workflow validation with missing dependency."""
        nodes = [
            WorkflowNode(name="step1", agent=test_agents["agent1"], dependencies=["missing_step"])
        ]
        
        with pytest.raises(ValueError) as exc_info:
            orchestrator.create_workflow("test_workflow", nodes)
        
        assert "depends on non-existent node" in str(exc_info.value)
    
    def test_create_workflow_validation_circular_dependency(self, orchestrator, test_agents):
        """Test workflow validation with circular dependency."""
        nodes = [
            WorkflowNode(name="step1", agent=test_agents["agent1"], dependencies=["step2"]),
            WorkflowNode(name="step2", agent=test_agents["agent2"], dependencies=["step1"])
        ]
        
        with pytest.raises(ValueError) as exc_info:
            orchestrator.create_workflow("test_workflow", nodes)
        
        assert "Circular dependency detected" in str(exc_info.value)
    
    @pytest.mark.asyncio
    async def test_execute_simple_workflow(self, orchestrator, test_agents):
        """Test executing a simple workflow."""
        # Register agents
        orchestrator.register_agent(test_agents["agent1"])
        orchestrator.register_agent(test_agents["agent2"])
        
        # Create workflow
        nodes = [
            WorkflowNode(name="step1", agent=test_agents["agent1"]),
            WorkflowNode(name="step2", agent=test_agents["agent2"], dependencies=["step1"])
        ]
        orchestrator.create_workflow("test_workflow", nodes)
        
        # Execute workflow
        context = {"input": "test_data"}
        result = await orchestrator.execute_workflow("test_workflow", context)
        
        assert result.status == WorkflowStatus.COMPLETED
        assert result.workflow_id.startswith("test_workflow_")
        assert len(result.agent_results) == 2
        assert "step1" in result.agent_results
        assert "step2" in result.agent_results
        assert result.agent_results["step1"].status == AgentStatus.SUCCESS
        assert result.agent_results["step2"].status == AgentStatus.SUCCESS
        assert result.started_at is not None
        assert result.completed_at is not None
    
    @pytest.mark.asyncio
    async def test_execute_workflow_with_failure(self, orchestrator, test_agents):
        """Test executing workflow with agent failure."""
        # Register agents
        orchestrator.register_agent(test_agents["agent1"])
        orchestrator.register_agent(test_agents["failing_agent"])
        
        # Create workflow with critical failing node
        nodes = [
            WorkflowNode(name="step1", agent=test_agents["agent1"]),
            WorkflowNode(
                name="step2", 
                agent=test_agents["failing_agent"], 
                dependencies=["step1"],
                critical=True
            )
        ]
        orchestrator.create_workflow("test_workflow", nodes)
        
        # Execute workflow
        context = {"input": "test_data"}
        result = await orchestrator.execute_workflow("test_workflow", context)
        
        assert result.status == WorkflowStatus.FAILED
        assert len(result.errors) > 0
        assert "step1" in result.agent_results
        assert result.agent_results["step1"].status == AgentStatus.SUCCESS
        assert "step2" in result.agent_results
        assert result.agent_results["step2"].status == AgentStatus.ERROR
    
    @pytest.mark.asyncio
    async def test_execute_workflow_non_critical_failure(self, orchestrator, test_agents):
        """Test executing workflow with non-critical failure."""
        # Register agents
        orchestrator.register_agent(test_agents["agent1"])
        orchestrator.register_agent(test_agents["failing_agent"])
        orchestrator.register_agent(test_agents["agent3"])
        
        # Create workflow with non-critical failing node
        nodes = [
            WorkflowNode(name="step1", agent=test_agents["agent1"]),
            WorkflowNode(
                name="step2", 
                agent=test_agents["failing_agent"], 
                dependencies=["step1"],
                critical=False  # Non-critical
            ),
            WorkflowNode(name="step3", agent=test_agents["agent3"], dependencies=["step1"])
        ]
        orchestrator.create_workflow("test_workflow", nodes)
        
        # Execute workflow
        context = {"input": "test_data"}
        result = await orchestrator.execute_workflow("test_workflow", context)
        
        # Workflow should complete despite non-critical failure
        assert result.status == WorkflowStatus.COMPLETED
        assert len(result.errors) > 0  # Error recorded but workflow continues
        assert result.agent_results["step1"].status == AgentStatus.SUCCESS
        assert result.agent_results["step2"].status == AgentStatus.ERROR
        assert result.agent_results["step3"].status == AgentStatus.SUCCESS
    
    @pytest.mark.asyncio
    async def test_execute_workflow_with_condition(self, orchestrator, test_agents):
        """Test executing workflow with conditional node."""
        # Register agents
        orchestrator.register_agent(test_agents["agent1"])
        orchestrator.register_agent(test_agents["agent2"])
        
        # Create workflow with conditional node
        def skip_condition(state: WorkflowState) -> bool:
            return state.context.get("skip_step2", False)
        
        nodes = [
            WorkflowNode(name="step1", agent=test_agents["agent1"]),
            WorkflowNode(
                name="step2", 
                agent=test_agents["agent2"], 
                dependencies=["step1"],
                condition=skip_condition
            )
        ]
        orchestrator.create_workflow("test_workflow", nodes)
        
        # Execute workflow with condition to skip step2
        context = {"input": "test_data", "skip_step2": True}
        result = await orchestrator.execute_workflow("test_workflow", context)
        
        assert result.status == WorkflowStatus.COMPLETED
        assert "step1" in result.agent_results
        assert result.agent_results["step1"].status == AgentStatus.SUCCESS
        # step2 should be skipped, so no result for it
        assert "step2" not in result.agent_results
    
    @pytest.mark.asyncio
    async def test_execute_workflow_custom_id(self, orchestrator, test_agents):
        """Test executing workflow with custom ID."""
        # Register agent
        orchestrator.register_agent(test_agents["agent1"])
        
        # Create simple workflow
        nodes = [WorkflowNode(name="step1", agent=test_agents["agent1"])]
        orchestrator.create_workflow("test_workflow", nodes)
        
        # Execute with custom ID
        custom_id = "custom_workflow_123"
        result = await orchestrator.execute_workflow(
            "test_workflow", 
            {"input": "test"}, 
            workflow_id=custom_id
        )
        
        assert result.workflow_id == custom_id
        assert result.status == WorkflowStatus.COMPLETED
    
    @pytest.mark.asyncio
    async def test_execute_nonexistent_workflow(self, orchestrator):
        """Test executing non-existent workflow."""
        with pytest.raises(ValueError) as exc_info:
            await orchestrator.execute_workflow("nonexistent", {})
        
        assert "Workflow nonexistent not found" in str(exc_info.value)
    
    @pytest.mark.asyncio
    async def test_cancel_workflow(self, orchestrator, test_agents):
        """Test cancelling an active workflow."""
        # Register agent with delay
        slow_agent = MockTestAgent("slow_agent", execution_delay=1.0)
        orchestrator.register_agent(slow_agent)
        
        # Create workflow
        nodes = [WorkflowNode(name="slow_step", agent=slow_agent)]
        orchestrator.create_workflow("slow_workflow", nodes)
        
        # Start workflow execution
        workflow_task = asyncio.create_task(
            orchestrator.execute_workflow("slow_workflow", {"input": "test"})
        )
        
        # Wait a bit then cancel
        await asyncio.sleep(0.1)
        
        # Get workflow ID from active workflows
        active_workflows = orchestrator.list_active_workflows()
        assert len(active_workflows) == 1
        workflow_id = active_workflows[0]
        
        # Cancel workflow
        cancelled = orchestrator.cancel_workflow(workflow_id)
        assert cancelled is True
        
        # Check workflow state
        state = orchestrator.get_workflow_status(workflow_id)
        assert state.status == WorkflowStatus.CANCELLED
        
        # Clean up
        workflow_task.cancel()
        try:
            await workflow_task
        except asyncio.CancelledError:
            pass
    
    def test_cancel_nonexistent_workflow(self, orchestrator):
        """Test cancelling non-existent workflow."""
        cancelled = orchestrator.cancel_workflow("nonexistent_id")
        assert cancelled is False
    
    def test_get_workflow_status(self, orchestrator):
        """Test getting workflow status."""
        # Non-existent workflow
        status = orchestrator.get_workflow_status("nonexistent")
        assert status is None
        
        # Add a mock active workflow
        mock_state = WorkflowState(workflow_id="test_id")
        orchestrator._active_workflows["test_id"] = mock_state
        
        status = orchestrator.get_workflow_status("test_id")
        assert status == mock_state
    
    def test_list_active_workflows(self, orchestrator):
        """Test listing active workflows."""
        # Initially empty
        active = orchestrator.list_active_workflows()
        assert active == []
        
        # Add mock workflows
        orchestrator._active_workflows["workflow1"] = WorkflowState(workflow_id="workflow1")
        orchestrator._active_workflows["workflow2"] = WorkflowState(workflow_id="workflow2")
        
        active = orchestrator.list_active_workflows()
        assert len(active) == 2
        assert "workflow1" in active
        assert "workflow2" in active
    
    def test_get_agent_metrics(self, orchestrator, test_agents):
        """Test getting agent metrics."""
        # Register agents
        orchestrator.register_agent(test_agents["agent1"])
        orchestrator.register_agent(test_agents["agent2"])
        
        metrics = orchestrator.get_agent_metrics()
        
        assert "agent1" in metrics
        assert "agent2" in metrics
        assert "execution_count" in metrics["agent1"]
        assert "error_count" in metrics["agent1"]
    
    @pytest.mark.asyncio
    async def test_health_check(self, orchestrator, test_agents):
        """Test orchestrator health check."""
        # Register some agents
        orchestrator.register_agent(test_agents["agent1"])
        orchestrator.register_agent(test_agents["agent2"])
        
        # Create a workflow
        nodes = [WorkflowNode(name="step1", agent=test_agents["agent1"])]
        orchestrator.create_workflow("test_workflow", nodes)
        
        # Mock LLM health check
        with patch.object(orchestrator.llm_manager, 'health_check') as mock_health:
            mock_health.return_value = {"openrouter": True, "ollama": False}
            
            health = await orchestrator.health_check()
            
            assert health["orchestrator"] == "healthy"
            assert health["registered_agents"] == 2
            assert health["registered_workflows"] == 1
            assert health["active_workflows"] == 0
            assert health["llm_clients"]["openrouter"] is True
            assert health["llm_clients"]["ollama"] is False
            assert "agent_metrics" in health
    
    @pytest.mark.asyncio
    async def test_complex_workflow_execution(self, orchestrator, test_agents):
        """Test executing a complex workflow with multiple dependencies."""
        # Register all agents
        for agent in test_agents.values():
            if not agent.should_fail:  # Skip failing agent for this test
                orchestrator.register_agent(agent)
        
        # Create complex workflow
        #     agent1
        #    /      \
        # agent2   agent3
        #    \      /
        #     final_agent (using agent1 again)
        nodes = [
            WorkflowNode(name="initial", agent=test_agents["agent1"]),
            WorkflowNode(name="branch1", agent=test_agents["agent2"], dependencies=["initial"]),
            WorkflowNode(name="branch2", agent=test_agents["agent3"], dependencies=["initial"]),
            WorkflowNode(name="final", agent=test_agents["agent1"], dependencies=["branch1", "branch2"])
        ]
        orchestrator.create_workflow("complex_workflow", nodes)
        
        # Execute workflow
        context = {"input": "complex_test"}
        result = await orchestrator.execute_workflow("complex_workflow", context)
        
        assert result.status == WorkflowStatus.COMPLETED
        assert len(result.agent_results) == 4
        
        # Verify all steps completed successfully
        for step_name in ["initial", "branch1", "branch2", "final"]:
            assert step_name in result.agent_results
            assert result.agent_results[step_name].status == AgentStatus.SUCCESS
        
        # Verify execution order (dependencies should be respected)
        # This is implicit in the successful completion, but we can check
        # that all agents were called
        assert len(test_agents["agent1"].execution_calls) == 2  # initial and final
        assert len(test_agents["agent2"].execution_calls) == 1  # branch1
        assert len(test_agents["agent3"].execution_calls) == 1  # branch2