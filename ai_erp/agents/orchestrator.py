"""LangGraph orchestrator for agent workflow management."""

import asyncio
import logging
from datetime import datetime
from typing import Dict, Any, List, Optional, Set, Callable
from enum import Enum
from pydantic import BaseModel, Field

from langgraph import StateGraph, END
from langgraph.graph import Graph

from .base import BaseAgent, AgentExecutionResult, AgentStatus, AgentError, ErrorSeverity
from .llm_client import LLMClientManager, LLMConfig


class WorkflowStatus(str, Enum):
    """Workflow execution status."""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class WorkflowState(BaseModel):
    """State object for workflow execution."""
    
    workflow_id: str
    status: WorkflowStatus = WorkflowStatus.PENDING
    context: Dict[str, Any] = Field(default_factory=dict)
    results: Dict[str, Any] = Field(default_factory=dict)
    agent_results: Dict[str, AgentExecutionResult] = Field(default_factory=dict)
    errors: List[str] = Field(default_factory=list)
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    
    class Config:
        """Pydantic configuration."""
        use_enum_values = True
        arbitrary_types_allowed = True
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }


class WorkflowNode(BaseModel):
    """Workflow node definition."""
    
    name: str
    agent: BaseAgent
    dependencies: List[str] = Field(default_factory=list)
    condition: Optional[Callable[[WorkflowState], bool]] = None
    retry_on_failure: bool = True
    critical: bool = False  # If True, workflow fails when this node fails
    
    class Config:
        """Pydantic configuration."""
        arbitrary_types_allowed = True


class AgentOrchestrator:
    """LangGraph-based orchestrator for AI agents."""
    
    def __init__(self, llm_config: LLMConfig):
        """Initialize the orchestrator.
        
        Args:
            llm_config: Configuration for LLM clients
        """
        self.llm_manager = LLMClientManager(llm_config)
        self.logger = logging.getLogger("ai_erp.orchestrator")
        
        # Registered agents and workflows
        self._agents: Dict[str, BaseAgent] = {}
        self._workflows: Dict[str, StateGraph] = {}
        self._workflow_nodes: Dict[str, List[WorkflowNode]] = {}
        
        # Active workflow executions
        self._active_workflows: Dict[str, WorkflowState] = {}
    
    def register_agent(self, agent: BaseAgent):
        """Register an agent with the orchestrator.
        
        Args:
            agent: Agent instance to register
        """
        self._agents[agent.name] = agent
        self.logger.info(f"Registered agent: {agent.name}")
    
    def create_workflow(
        self, 
        workflow_name: str, 
        nodes: List[WorkflowNode]
    ) -> StateGraph:
        """Create a new workflow with specified nodes.
        
        Args:
            workflow_name: Name of the workflow
            nodes: List of workflow nodes
            
        Returns:
            StateGraph instance for the workflow
        """
        # Validate nodes
        self._validate_workflow_nodes(nodes)
        
        # Create state graph
        workflow = StateGraph(WorkflowState)
        
        # Add nodes to the graph
        for node in nodes:
            workflow.add_node(
                node.name,
                self._create_node_function(node)
            )
        
        # Add edges based on dependencies
        self._add_workflow_edges(workflow, nodes)
        
        # Set entry point (nodes with no dependencies)
        entry_nodes = [n.name for n in nodes if not n.dependencies]
        if entry_nodes:
            workflow.set_entry_point(entry_nodes[0])
        
        # Compile the workflow
        compiled_workflow = workflow.compile()
        
        # Store workflow and nodes
        self._workflows[workflow_name] = compiled_workflow
        self._workflow_nodes[workflow_name] = nodes
        
        self.logger.info(f"Created workflow: {workflow_name} with {len(nodes)} nodes")
        return compiled_workflow
    
    def _validate_workflow_nodes(self, nodes: List[WorkflowNode]):
        """Validate workflow nodes for consistency.
        
        Args:
            nodes: List of nodes to validate
            
        Raises:
            ValueError: When validation fails
        """
        node_names = {node.name for node in nodes}
        
        # Check for duplicate names
        if len(node_names) != len(nodes):
            raise ValueError("Duplicate node names found in workflow")
        
        # Check dependencies exist
        for node in nodes:
            for dep in node.dependencies:
                if dep not in node_names:
                    raise ValueError(f"Node {node.name} depends on non-existent node: {dep}")
        
        # Check for circular dependencies (simple check)
        self._check_circular_dependencies(nodes)
    
    def _check_circular_dependencies(self, nodes: List[WorkflowNode]):
        """Check for circular dependencies in workflow nodes.
        
        Args:
            nodes: List of nodes to check
            
        Raises:
            ValueError: When circular dependencies are found
        """
        # Build dependency graph
        deps = {node.name: set(node.dependencies) for node in nodes}
        
        # Topological sort to detect cycles
        visited = set()
        rec_stack = set()
        
        def has_cycle(node: str) -> bool:
            visited.add(node)
            rec_stack.add(node)
            
            for dep in deps.get(node, []):
                if dep not in visited:
                    if has_cycle(dep):
                        return True
                elif dep in rec_stack:
                    return True
            
            rec_stack.remove(node)
            return False
        
        for node_name in deps:
            if node_name not in visited:
                if has_cycle(node_name):
                    raise ValueError("Circular dependency detected in workflow")
    
    def _create_node_function(self, node: WorkflowNode) -> Callable:
        """Create a function for a workflow node.
        
        Args:
            node: Workflow node definition
            
        Returns:
            Callable function for the node
        """
        async def node_function(state: WorkflowState) -> WorkflowState:
            """Execute the node's agent."""
            self.logger.info(f"Executing node: {node.name}")
            
            # Check condition if specified
            if node.condition and not node.condition(state):
                self.logger.info(f"Skipping node {node.name} due to condition")
                return state
            
            # Check dependencies are completed
            for dep in node.dependencies:
                if dep not in state.agent_results:
                    error_msg = f"Dependency {dep} not completed for node {node.name}"
                    self.logger.error(error_msg)
                    state.errors.append(error_msg)
                    if node.critical:
                        state.status = WorkflowStatus.FAILED
                    return state
                
                # Check if dependency failed
                dep_result = state.agent_results[dep]
                if dep_result.status == AgentStatus.ERROR and node.critical:
                    error_msg = f"Critical dependency {dep} failed for node {node.name}"
                    self.logger.error(error_msg)
                    state.errors.append(error_msg)
                    state.status = WorkflowStatus.FAILED
                    return state
            
            # Execute the agent
            try:
                result = await node.agent.run(state.context)
                state.agent_results[node.name] = result
                
                # Update workflow results
                if result.status == AgentStatus.SUCCESS:
                    state.results[node.name] = result.results
                    self.logger.info(f"Node {node.name} completed successfully")
                else:
                    error_msg = f"Node {node.name} failed: {result.error_message}"
                    state.errors.append(error_msg)
                    
                    if node.critical:
                        state.status = WorkflowStatus.FAILED
                        self.logger.error(f"Critical node {node.name} failed, stopping workflow")
                    else:
                        self.logger.warning(f"Non-critical node {node.name} failed, continuing")
                
            except Exception as e:
                error_msg = f"Unexpected error in node {node.name}: {str(e)}"
                self.logger.error(error_msg)
                state.errors.append(error_msg)
                
                if node.critical:
                    state.status = WorkflowStatus.FAILED
            
            return state
        
        return node_function
    
    def _add_workflow_edges(self, workflow: StateGraph, nodes: List[WorkflowNode]):
        """Add edges to the workflow graph based on dependencies.
        
        Args:
            workflow: StateGraph to add edges to
            nodes: List of workflow nodes
        """
        # Create a mapping of node names to nodes
        node_map = {node.name: node for node in nodes}
        
        # Add edges for dependencies
        for node in nodes:
            if node.dependencies:
                for dep in node.dependencies:
                    workflow.add_edge(dep, node.name)
        
        # Add edges to END for leaf nodes
        leaf_nodes = []
        for node in nodes:
            is_leaf = True
            for other_node in nodes:
                if node.name in other_node.dependencies:
                    is_leaf = False
                    break
            if is_leaf:
                leaf_nodes.append(node.name)
        
        for leaf_node in leaf_nodes:
            workflow.add_edge(leaf_node, END)
    
    async def execute_workflow(
        self, 
        workflow_name: str, 
        context: Dict[str, Any],
        workflow_id: Optional[str] = None
    ) -> WorkflowState:
        """Execute a workflow with the given context.
        
        Args:
            workflow_name: Name of the workflow to execute
            context: Execution context
            workflow_id: Optional workflow ID (generated if not provided)
            
        Returns:
            WorkflowState with execution results
            
        Raises:
            ValueError: When workflow doesn't exist
        """
        if workflow_name not in self._workflows:
            raise ValueError(f"Workflow {workflow_name} not found")
        
        # Generate workflow ID if not provided
        if not workflow_id:
            workflow_id = f"{workflow_name}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        
        # Create initial state
        state = WorkflowState(
            workflow_id=workflow_id,
            status=WorkflowStatus.RUNNING,
            context=context,
            started_at=datetime.now()
        )
        
        # Store active workflow
        self._active_workflows[workflow_id] = state
        
        try:
            self.logger.info(f"Starting workflow execution: {workflow_name} ({workflow_id})")
            
            # Execute the workflow
            workflow = self._workflows[workflow_name]
            final_state = await workflow.ainvoke(state)
            
            # Update completion status
            final_state.completed_at = datetime.now()
            if final_state.status == WorkflowStatus.RUNNING:
                final_state.status = WorkflowStatus.COMPLETED
            
            self.logger.info(
                f"Workflow {workflow_name} ({workflow_id}) completed with status: {final_state.status}"
            )
            
            return final_state
            
        except Exception as e:
            self.logger.error(f"Workflow {workflow_name} ({workflow_id}) failed: {str(e)}")
            state.status = WorkflowStatus.FAILED
            state.errors.append(str(e))
            state.completed_at = datetime.now()
            return state
            
        finally:
            # Remove from active workflows
            self._active_workflows.pop(workflow_id, None)
    
    async def cancel_workflow(self, workflow_id: str) -> bool:
        """Cancel an active workflow.
        
        Args:
            workflow_id: ID of the workflow to cancel
            
        Returns:
            True if workflow was cancelled
        """
        if workflow_id in self._active_workflows:
            state = self._active_workflows[workflow_id]
            state.status = WorkflowStatus.CANCELLED
            state.completed_at = datetime.now()
            self.logger.info(f"Cancelled workflow: {workflow_id}")
            return True
        return False
    
    def get_workflow_status(self, workflow_id: str) -> Optional[WorkflowState]:
        """Get the status of a workflow.
        
        Args:
            workflow_id: ID of the workflow
            
        Returns:
            WorkflowState if found, None otherwise
        """
        return self._active_workflows.get(workflow_id)
    
    def list_active_workflows(self) -> List[str]:
        """List all active workflow IDs.
        
        Returns:
            List of active workflow IDs
        """
        return list(self._active_workflows.keys())
    
    def get_agent_metrics(self) -> Dict[str, Dict[str, Any]]:
        """Get metrics for all registered agents.
        
        Returns:
            Dictionary with agent metrics
        """
        return {
            name: agent.get_metrics() 
            for name, agent in self._agents.items()
        }
    
    async def health_check(self) -> Dict[str, Any]:
        """Perform health check on the orchestrator and its components.
        
        Returns:
            Dictionary with health check results
        """
        llm_health = await self.llm_manager.health_check()
        
        return {
            "orchestrator": "healthy",
            "registered_agents": len(self._agents),
            "registered_workflows": len(self._workflows),
            "active_workflows": len(self._active_workflows),
            "llm_clients": llm_health,
            "agent_metrics": self.get_agent_metrics()
        }