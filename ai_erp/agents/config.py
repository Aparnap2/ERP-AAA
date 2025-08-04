"""Configuration management for AI agents."""

import os
from typing import Dict, Any, Optional
from pydantic import BaseModel, Field, validator
from pathlib import Path

from .base import AgentConfig
from .llm_client import LLMConfig


class AgentSystemConfig(BaseModel):
    """System-wide configuration for AI agents."""
    
    # LLM Configuration
    llm: LLMConfig = Field(default_factory=LLMConfig)
    
    # Agent Configurations
    agents: Dict[str, AgentConfig] = Field(default_factory=dict)
    
    # System Settings
    log_level: str = Field(default="INFO")
    max_concurrent_agents: int = Field(default=5, gt=0)
    default_timeout_seconds: int = Field(default=30, gt=0)
    enable_metrics: bool = Field(default=True)
    metrics_retention_days: int = Field(default=30, gt=0)
    
    # Storage Settings
    data_directory: str = Field(default="./data")
    logs_directory: str = Field(default="./logs")
    cache_directory: str = Field(default="./cache")
    
    class Config:
        """Pydantic configuration."""
        validate_assignment = True
        env_prefix = "AI_ERP_"
    
    @validator('log_level')
    def validate_log_level(cls, v):
        """Validate log level."""
        valid_levels = ['DEBUG', 'INFO', 'WARNING', 'ERROR', 'CRITICAL']
        if v.upper() not in valid_levels:
            raise ValueError(f'Log level must be one of: {valid_levels}')
        return v.upper()


def create_default_agent_configs() -> Dict[str, AgentConfig]:
    """Create default configurations for all agents.
    
    Returns:
        Dictionary of agent configurations
    """
    return {
        "revenue_intelligence": AgentConfig(
            name="revenue_intelligence",
            enabled=True,
            timeout_seconds=45,
            retry_attempts=3,
            llm_model="gpt-3.5-turbo",
            temperature=0.1,
            max_tokens=1500,
            custom_settings={
                "overdue_thresholds": [7, 14, 30],
                "cash_flow_forecast_days": 30,
                "payment_prediction_confidence_threshold": 0.7
            }
        ),
        "focus_assistant": AgentConfig(
            name="focus_assistant",
            enabled=True,
            timeout_seconds=30,
            retry_attempts=2,
            llm_model="gpt-3.5-turbo",
            temperature=0.2,
            max_tokens=1000,
            custom_settings={
                "max_daily_priorities": 3,
                "priority_score_weights": {
                    "deadline_urgency": 0.4,
                    "client_value": 0.3,
                    "client_health": 0.3
                },
                "time_block_duration_hours": [2, 3, 4]
            }
        ),
        "client_health": AgentConfig(
            name="client_health",
            enabled=True,
            timeout_seconds=35,
            retry_attempts=3,
            llm_model="gpt-3.5-turbo",
            temperature=0.1,
            max_tokens=1200,
            custom_settings={
                "health_score_weights": {
                    "contact_recency": 0.4,
                    "email_sentiment": 0.3,
                    "payment_history": 0.3
                },
                "at_risk_threshold": 70,
                "critical_threshold": 50,
                "contact_recency_days": [7, 14, 30]
            }
        ),
        "growth_spotter": AgentConfig(
            name="growth_spotter",
            enabled=True,
            timeout_seconds=40,
            retry_attempts=3,
            llm_model="gpt-3.5-turbo",
            temperature=0.3,
            max_tokens=1300,
            custom_settings={
                "upsell_confidence_threshold": 0.6,
                "revenue_growth_threshold": 0.5,
                "expansion_signal_keywords": [
                    "growing", "expanding", "new team", "additional",
                    "more projects", "scale up", "increase"
                ],
                "seasonal_analysis_months": 12
            }
        )
    }


def load_config_from_env() -> AgentSystemConfig:
    """Load configuration from environment variables.
    
    Returns:
        AgentSystemConfig instance
    """
    # LLM Configuration
    llm_config = LLMConfig(
        primary_provider=os.getenv("AI_ERP_LLM_PRIMARY_PROVIDER", "openrouter"),
        fallback_provider=os.getenv("AI_ERP_LLM_FALLBACK_PROVIDER", "ollama"),
        openrouter_api_key=os.getenv("OPENROUTER_API_KEY"),
        openrouter_base_url=os.getenv("AI_ERP_OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1"),
        ollama_base_url=os.getenv("AI_ERP_OLLAMA_BASE_URL", "http://localhost:11434"),
        default_model=os.getenv("AI_ERP_DEFAULT_MODEL", "gpt-3.5-turbo"),
        fallback_model=os.getenv("AI_ERP_FALLBACK_MODEL", "llama2"),
        timeout_seconds=int(os.getenv("AI_ERP_LLM_TIMEOUT", "30")),
        max_retries=int(os.getenv("AI_ERP_LLM_MAX_RETRIES", "3"))
    )
    
    # Agent Configurations
    agent_configs = create_default_agent_configs()
    
    # Override with environment variables if present
    for agent_name in agent_configs:
        env_prefix = f"AI_ERP_AGENT_{agent_name.upper()}_"
        
        if os.getenv(f"{env_prefix}ENABLED"):
            agent_configs[agent_name].enabled = os.getenv(f"{env_prefix}ENABLED").lower() == "true"
        
        if os.getenv(f"{env_prefix}TIMEOUT"):
            agent_configs[agent_name].timeout_seconds = int(os.getenv(f"{env_prefix}TIMEOUT"))
        
        if os.getenv(f"{env_prefix}MODEL"):
            agent_configs[agent_name].llm_model = os.getenv(f"{env_prefix}MODEL")
        
        if os.getenv(f"{env_prefix}TEMPERATURE"):
            agent_configs[agent_name].temperature = float(os.getenv(f"{env_prefix}TEMPERATURE"))
    
    # System Configuration
    return AgentSystemConfig(
        llm=llm_config,
        agents=agent_configs,
        log_level=os.getenv("AI_ERP_LOG_LEVEL", "INFO"),
        max_concurrent_agents=int(os.getenv("AI_ERP_MAX_CONCURRENT_AGENTS", "5")),
        default_timeout_seconds=int(os.getenv("AI_ERP_DEFAULT_TIMEOUT", "30")),
        enable_metrics=os.getenv("AI_ERP_ENABLE_METRICS", "true").lower() == "true",
        metrics_retention_days=int(os.getenv("AI_ERP_METRICS_RETENTION_DAYS", "30")),
        data_directory=os.getenv("AI_ERP_DATA_DIRECTORY", "./data"),
        logs_directory=os.getenv("AI_ERP_LOGS_DIRECTORY", "./logs"),
        cache_directory=os.getenv("AI_ERP_CACHE_DIRECTORY", "./cache")
    )


def save_config_to_file(config: AgentSystemConfig, file_path: str):
    """Save configuration to a JSON file.
    
    Args:
        config: Configuration to save
        file_path: Path to save the configuration
    """
    import json
    
    # Ensure directory exists
    Path(file_path).parent.mkdir(parents=True, exist_ok=True)
    
    # Save configuration
    with open(file_path, 'w') as f:
        json.dump(config.dict(), f, indent=2, default=str)


def load_config_from_file(file_path: str) -> AgentSystemConfig:
    """Load configuration from a JSON file.
    
    Args:
        file_path: Path to the configuration file
        
    Returns:
        AgentSystemConfig instance
        
    Raises:
        FileNotFoundError: When configuration file doesn't exist
    """
    import json
    
    if not Path(file_path).exists():
        raise FileNotFoundError(f"Configuration file not found: {file_path}")
    
    with open(file_path, 'r') as f:
        config_data = json.load(f)
    
    return AgentSystemConfig(**config_data)


def get_config() -> AgentSystemConfig:
    """Get configuration with fallback logic.
    
    Returns:
        AgentSystemConfig instance
    """
    config_file = os.getenv("AI_ERP_CONFIG_FILE", "./config/agents.json")
    
    # Try to load from file first
    try:
        return load_config_from_file(config_file)
    except FileNotFoundError:
        # Fall back to environment variables
        config = load_config_from_env()
        
        # Save the configuration for future use
        try:
            save_config_to_file(config, config_file)
        except Exception as e:
            # Log warning but don't fail
            import logging
            logging.getLogger("ai_erp.config").warning(
                f"Could not save configuration to {config_file}: {e}"
            )
        
        return config