"""AI agents for the ERP system."""

from .base import (
    BaseAgent,
    AgentConfig,
    AgentExecutionResult,
    AgentStatus,
    AgentError,
    ErrorSeverity
)
from .llm_client import (
    LLMClientManager,
    LLMConfig,
    LLMResponse,
    OpenRouterClient,
    OllamaClient
)
from .orchestrator import (
    AgentOrchestrator,
    WorkflowNode,
    WorkflowState,
    WorkflowStatus
)
from .config import (
    AgentSystemConfig,
    get_config,
    load_config_from_env,
    load_config_from_file,
    save_config_to_file
)
from .revenue_intelligence import (
    RevenueIntelligenceAgent,
    PaymentPrediction,
    FollowUpAction,
    CashFlowForecast,
    RevenueAnalysis
)

__all__ = [
    # Base classes
    "BaseAgent",
    "AgentConfig", 
    "AgentExecutionResult",
    "AgentStatus",
    "AgentError",
    "ErrorSeverity",
    
    # LLM clients
    "LLMClientManager",
    "LLMConfig",
    "LLMResponse",
    "OpenRouterClient",
    "OllamaClient",
    
    # Orchestrator
    "AgentOrchestrator",
    "WorkflowNode",
    "WorkflowState",
    "WorkflowStatus",
    
    # Configuration
    "AgentSystemConfig",
    "get_config",
    "load_config_from_env",
    "load_config_from_file",
    "save_config_to_file",
    
    # Revenue Intelligence Agent
    "RevenueIntelligenceAgent",
    "PaymentPrediction",
    "FollowUpAction", 
    "CashFlowForecast",
    "RevenueAnalysis"
]