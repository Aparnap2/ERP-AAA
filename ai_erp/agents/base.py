"""Base agent architecture for AI ERP system."""

import logging
import time
from abc import ABC, abstractmethod
from datetime import datetime
from enum import Enum
from typing import Dict, Any, List, Optional, Union
from pydantic import BaseModel, Field


class AgentStatus(str, Enum):
    """Agent execution status enumeration."""
    IDLE = "idle"
    RUNNING = "running"
    SUCCESS = "success"
    ERROR = "error"
    TIMEOUT = "timeout"


class ErrorSeverity(str, Enum):
    """Error severity levels."""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class AgentError(Exception):
    """Custom exception for agent errors."""
    
    def __init__(
        self, 
        message: str, 
        severity: ErrorSeverity = ErrorSeverity.MEDIUM,
        error_code: str = "AGENT_ERROR",
        context: Optional[Dict[str, Any]] = None
    ):
        self.message = message
        self.severity = severity
        self.error_code = error_code
        self.context = context or {}
        super().__init__(message)


class AgentExecutionResult(BaseModel):
    """Result of agent execution."""
    
    agent_name: str
    status: AgentStatus
    execution_time_ms: int
    results: Dict[str, Any] = Field(default_factory=dict)
    error_message: Optional[str] = None
    error_code: Optional[str] = None
    context: Dict[str, Any] = Field(default_factory=dict)
    executed_at: datetime = Field(default_factory=datetime.now)
    
    class Config:
        """Pydantic configuration."""
        use_enum_values = True
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }


class AgentConfig(BaseModel):
    """Configuration for AI agents."""
    
    name: str
    enabled: bool = True
    timeout_seconds: int = Field(default=30, gt=0)
    retry_attempts: int = Field(default=3, ge=0)
    log_level: str = Field(default="INFO")
    llm_model: str = Field(default="gpt-3.5-turbo")
    temperature: float = Field(default=0.1, ge=0, le=2)
    max_tokens: int = Field(default=1000, gt=0)
    custom_settings: Dict[str, Any] = Field(default_factory=dict)
    
    class Config:
        """Pydantic configuration."""
        validate_assignment = True


class BaseAgent(ABC):
    """Abstract base class for all AI agents."""
    
    def __init__(self, config: AgentConfig, llm_client=None):
        """Initialize the base agent.
        
        Args:
            config: Agent configuration
            llm_client: LLM client instance (OpenRouter or Ollama)
        """
        self.config = config
        self.llm = llm_client
        self.name = config.name
        self.status = AgentStatus.IDLE
        self.logger = self._setup_logger()
        
        # Performance tracking
        self._execution_count = 0
        self._total_execution_time = 0
        self._last_execution_time = None
        self._error_count = 0
    
    def _setup_logger(self) -> logging.Logger:
        """Set up agent-specific logger."""
        logger = logging.getLogger(f"ai_erp.agents.{self.name}")
        logger.setLevel(getattr(logging, self.config.log_level.upper()))
        
        if not logger.handlers:
            handler = logging.StreamHandler()
            formatter = logging.Formatter(
                '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
            )
            handler.setFormatter(formatter)
            logger.addHandler(handler)
        
        return logger
    
    @abstractmethod
    async def execute(self, context: Dict[str, Any]) -> Dict[str, Any]:
        """Execute the agent's primary workflow.
        
        Args:
            context: Execution context with required data
            
        Returns:
            Dictionary containing execution results
            
        Raises:
            AgentError: When execution fails
        """
        pass
    
    @abstractmethod
    def get_capabilities(self) -> List[str]:
        """Return list of agent capabilities.
        
        Returns:
            List of capability strings
        """
        pass
    
    @abstractmethod
    def validate_context(self, context: Dict[str, Any]) -> bool:
        """Validate required context data.
        
        Args:
            context: Context to validate
            
        Returns:
            True if context is valid
            
        Raises:
            AgentError: When context validation fails
        """
        pass
    
    async def run(self, context: Dict[str, Any]) -> AgentExecutionResult:
        """Run the agent with error handling and monitoring.
        
        Args:
            context: Execution context
            
        Returns:
            AgentExecutionResult with execution details
        """
        start_time = time.time()
        self.status = AgentStatus.RUNNING
        
        try:
            self.logger.info(f"Starting execution for agent: {self.name}")
            
            # Validate context
            if not await self._safe_validate_context(context):
                raise AgentError(
                    "Context validation failed",
                    ErrorSeverity.HIGH,
                    "CONTEXT_VALIDATION_ERROR"
                )
            
            # Execute agent logic
            results = await self._safe_execute(context)
            
            # Update metrics
            execution_time_ms = int((time.time() - start_time) * 1000)
            self._update_metrics(execution_time_ms, success=True)
            
            self.status = AgentStatus.SUCCESS
            self.logger.info(
                f"Agent {self.name} completed successfully in {execution_time_ms}ms"
            )
            
            return AgentExecutionResult(
                agent_name=self.name,
                status=AgentStatus.SUCCESS,
                execution_time_ms=execution_time_ms,
                results=results,
                context=context
            )
            
        except AgentError as e:
            execution_time_ms = int((time.time() - start_time) * 1000)
            self._update_metrics(execution_time_ms, success=False)
            self.status = AgentStatus.ERROR
            
            self.logger.error(
                f"Agent {self.name} failed: {e.message}",
                extra={"error_code": e.error_code, "severity": e.severity.value}
            )
            
            return AgentExecutionResult(
                agent_name=self.name,
                status=AgentStatus.ERROR,
                execution_time_ms=execution_time_ms,
                error_message=e.message,
                error_code=e.error_code,
                context=context
            )
            
        except Exception as e:
            execution_time_ms = int((time.time() - start_time) * 1000)
            self._update_metrics(execution_time_ms, success=False)
            self.status = AgentStatus.ERROR
            
            self.logger.error(f"Unexpected error in agent {self.name}: {str(e)}")
            
            return AgentExecutionResult(
                agent_name=self.name,
                status=AgentStatus.ERROR,
                execution_time_ms=execution_time_ms,
                error_message=str(e),
                error_code="UNEXPECTED_ERROR",
                context=context
            )
    
    async def _safe_validate_context(self, context: Dict[str, Any]) -> bool:
        """Safely validate context with error handling."""
        try:
            return self.validate_context(context)
        except Exception as e:
            self.logger.error(f"Context validation error: {str(e)}")
            return False
    
    async def _safe_execute(self, context: Dict[str, Any]) -> Dict[str, Any]:
        """Safely execute agent logic with timeout handling."""
        try:
            # TODO: Implement timeout handling with asyncio.wait_for
            return await self.execute(context)
        except Exception as e:
            if isinstance(e, AgentError):
                raise
            raise AgentError(
                f"Execution failed: {str(e)}",
                ErrorSeverity.HIGH,
                "EXECUTION_ERROR",
                {"original_error": str(e)}
            )
    
    def _update_metrics(self, execution_time_ms: int, success: bool):
        """Update agent performance metrics."""
        self._execution_count += 1
        self._total_execution_time += execution_time_ms
        self._last_execution_time = execution_time_ms
        
        if not success:
            self._error_count += 1
    
    def get_metrics(self) -> Dict[str, Any]:
        """Get agent performance metrics.
        
        Returns:
            Dictionary containing performance metrics
        """
        return {
            "execution_count": self._execution_count,
            "total_execution_time_ms": self._total_execution_time,
            "average_execution_time_ms": (
                self._total_execution_time / self._execution_count 
                if self._execution_count > 0 else 0
            ),
            "last_execution_time_ms": self._last_execution_time,
            "error_count": self._error_count,
            "error_rate": (
                self._error_count / self._execution_count 
                if self._execution_count > 0 else 0
            ),
            "current_status": self.status.value
        }
    
    def reset_metrics(self):
        """Reset agent performance metrics."""
        self._execution_count = 0
        self._total_execution_time = 0
        self._last_execution_time = None
        self._error_count = 0
        self.logger.info(f"Metrics reset for agent: {self.name}")
    
    def __str__(self) -> str:
        """String representation of the agent."""
        return f"{self.__class__.__name__}(name={self.name}, status={self.status.value})"
    
    def __repr__(self) -> str:
        """Detailed string representation of the agent."""
        return (
            f"{self.__class__.__name__}("
            f"name={self.name}, "
            f"status={self.status.value}, "
            f"executions={self._execution_count}, "
            f"errors={self._error_count})"
        )