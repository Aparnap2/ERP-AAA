"""Unit tests for agent configuration."""

import pytest
import os
import json
import tempfile
from pathlib import Path
from unittest.mock import patch

from ai_erp.agents.config import (
    AgentSystemConfig,
    create_default_agent_configs,
    load_config_from_env,
    save_config_to_file,
    load_config_from_file,
    get_config
)
from ai_erp.agents.base import AgentConfig
from ai_erp.agents.llm_client import LLMConfig


class TestAgentSystemConfig:
    """Test AgentSystemConfig model."""
    
    def test_agent_system_config_creation(self):
        """Test creating agent system configuration."""
        llm_config = LLMConfig(primary_provider="openrouter")
        agent_configs = {"test_agent": AgentConfig(name="test_agent")}
        
        config = AgentSystemConfig(
            llm=llm_config,
            agents=agent_configs,
            log_level="DEBUG",
            max_concurrent_agents=10
        )
        
        assert config.llm == llm_config
        assert config.agents == agent_configs
        assert config.log_level == "DEBUG"
        assert config.max_concurrent_agents == 10
    
    def test_agent_system_config_defaults(self):
        """Test agent system configuration defaults."""
        config = AgentSystemConfig()
        
        assert isinstance(config.llm, LLMConfig)
        assert config.agents == {}
        assert config.log_level == "INFO"
        assert config.max_concurrent_agents == 5
        assert config.default_timeout_seconds == 30
        assert config.enable_metrics is True
        assert config.metrics_retention_days == 30
        assert config.data_directory == "./data"
        assert config.logs_directory == "./logs"
        assert config.cache_directory == "./cache"
    
    def test_log_level_validation(self):
        """Test log level validation."""
        # Valid log levels
        for level in ['DEBUG', 'INFO', 'WARNING', 'ERROR', 'CRITICAL']:
            config = AgentSystemConfig(log_level=level)
            assert config.log_level == level
        
        # Invalid log level
        with pytest.raises(ValueError) as exc_info:
            AgentSystemConfig(log_level="INVALID")
        
        assert "Log level must be one of" in str(exc_info.value)
    
    def test_log_level_case_insensitive(self):
        """Test log level is case insensitive."""
        config = AgentSystemConfig(log_level="debug")
        assert config.log_level == "DEBUG"
    
    def test_positive_constraints(self):
        """Test positive value constraints."""
        # Valid positive values
        config = AgentSystemConfig(
            max_concurrent_agents=1,
            default_timeout_seconds=1,
            metrics_retention_days=1
        )
        assert config.max_concurrent_agents == 1
        assert config.default_timeout_seconds == 1
        assert config.metrics_retention_days == 1
        
        # Invalid zero/negative values
        with pytest.raises(ValueError):
            AgentSystemConfig(max_concurrent_agents=0)
        
        with pytest.raises(ValueError):
            AgentSystemConfig(default_timeout_seconds=0)
        
        with pytest.raises(ValueError):
            AgentSystemConfig(metrics_retention_days=0)


class TestDefaultAgentConfigs:
    """Test default agent configuration creation."""
    
    def test_create_default_agent_configs(self):
        """Test creating default agent configurations."""
        configs = create_default_agent_configs()
        
        # Check all expected agents are present
        expected_agents = [
            "revenue_intelligence",
            "focus_assistant", 
            "client_health",
            "growth_spotter"
        ]
        
        for agent_name in expected_agents:
            assert agent_name in configs
            assert isinstance(configs[agent_name], AgentConfig)
            assert configs[agent_name].name == agent_name
            assert configs[agent_name].enabled is True
    
    def test_revenue_intelligence_config(self):
        """Test revenue intelligence agent configuration."""
        configs = create_default_agent_configs()
        config = configs["revenue_intelligence"]
        
        assert config.name == "revenue_intelligence"
        assert config.timeout_seconds == 45
        assert config.retry_attempts == 3
        assert config.llm_model == "gpt-3.5-turbo"
        assert config.temperature == 0.1
        assert config.max_tokens == 1500
        
        # Check custom settings
        custom = config.custom_settings
        assert custom["overdue_thresholds"] == [7, 14, 30]
        assert custom["cash_flow_forecast_days"] == 30
        assert custom["payment_prediction_confidence_threshold"] == 0.7
    
    def test_focus_assistant_config(self):
        """Test focus assistant agent configuration."""
        configs = create_default_agent_configs()
        config = configs["focus_assistant"]
        
        assert config.name == "focus_assistant"
        assert config.timeout_seconds == 30
        assert config.temperature == 0.2
        assert config.max_tokens == 1000
        
        # Check custom settings
        custom = config.custom_settings
        assert custom["max_daily_priorities"] == 3
        assert custom["priority_score_weights"]["deadline_urgency"] == 0.4
        assert custom["priority_score_weights"]["client_value"] == 0.3
        assert custom["priority_score_weights"]["client_health"] == 0.3
        assert custom["time_block_duration_hours"] == [2, 3, 4]
    
    def test_client_health_config(self):
        """Test client health agent configuration."""
        configs = create_default_agent_configs()
        config = configs["client_health"]
        
        assert config.name == "client_health"
        assert config.timeout_seconds == 35
        assert config.temperature == 0.1
        assert config.max_tokens == 1200
        
        # Check custom settings
        custom = config.custom_settings
        assert custom["health_score_weights"]["contact_recency"] == 0.4
        assert custom["health_score_weights"]["email_sentiment"] == 0.3
        assert custom["health_score_weights"]["payment_history"] == 0.3
        assert custom["at_risk_threshold"] == 70
        assert custom["critical_threshold"] == 50
        assert custom["contact_recency_days"] == [7, 14, 30]
    
    def test_growth_spotter_config(self):
        """Test growth spotter agent configuration."""
        configs = create_default_agent_configs()
        config = configs["growth_spotter"]
        
        assert config.name == "growth_spotter"
        assert config.timeout_seconds == 40
        assert config.temperature == 0.3
        assert config.max_tokens == 1300
        
        # Check custom settings
        custom = config.custom_settings
        assert custom["upsell_confidence_threshold"] == 0.6
        assert custom["revenue_growth_threshold"] == 0.5
        assert "growing" in custom["expansion_signal_keywords"]
        assert "expanding" in custom["expansion_signal_keywords"]
        assert custom["seasonal_analysis_months"] == 12


class TestConfigFromEnv:
    """Test loading configuration from environment variables."""
    
    def test_load_config_from_env_defaults(self):
        """Test loading configuration with default environment."""
        with patch.dict(os.environ, {}, clear=True):
            config = load_config_from_env()
            
            # Check LLM defaults
            assert config.llm.primary_provider == "openrouter"
            assert config.llm.fallback_provider == "ollama"
            assert config.llm.default_model == "gpt-3.5-turbo"
            
            # Check system defaults
            assert config.log_level == "INFO"
            assert config.max_concurrent_agents == 5
            assert config.default_timeout_seconds == 30
    
    def test_load_config_from_env_overrides(self):
        """Test loading configuration with environment overrides."""
        env_vars = {
            "AI_ERP_LLM_PRIMARY_PROVIDER": "ollama",
            "AI_ERP_LLM_FALLBACK_PROVIDER": "openrouter",
            "OPENROUTER_API_KEY": "test-key-123",
            "AI_ERP_DEFAULT_MODEL": "gpt-4",
            "AI_ERP_FALLBACK_MODEL": "llama3",
            "AI_ERP_LLM_TIMEOUT": "60",
            "AI_ERP_LOG_LEVEL": "DEBUG",
            "AI_ERP_MAX_CONCURRENT_AGENTS": "10",
            "AI_ERP_DEFAULT_TIMEOUT": "45",
            "AI_ERP_ENABLE_METRICS": "false",
            "AI_ERP_DATA_DIRECTORY": "/custom/data",
        }
        
        with patch.dict(os.environ, env_vars, clear=True):
            config = load_config_from_env()
            
            # Check LLM overrides
            assert config.llm.primary_provider == "ollama"
            assert config.llm.fallback_provider == "openrouter"
            assert config.llm.openrouter_api_key == "test-key-123"
            assert config.llm.default_model == "gpt-4"
            assert config.llm.fallback_model == "llama3"
            assert config.llm.timeout_seconds == 60
            
            # Check system overrides
            assert config.log_level == "DEBUG"
            assert config.max_concurrent_agents == 10
            assert config.default_timeout_seconds == 45
            assert config.enable_metrics is False
            assert config.data_directory == "/custom/data"
    
    def test_load_config_agent_overrides(self):
        """Test loading configuration with agent-specific overrides."""
        env_vars = {
            "AI_ERP_AGENT_REVENUE_INTELLIGENCE_ENABLED": "false",
            "AI_ERP_AGENT_REVENUE_INTELLIGENCE_TIMEOUT": "60",
            "AI_ERP_AGENT_REVENUE_INTELLIGENCE_MODEL": "gpt-4",
            "AI_ERP_AGENT_REVENUE_INTELLIGENCE_TEMPERATURE": "0.5",
            "AI_ERP_AGENT_FOCUS_ASSISTANT_ENABLED": "true",
            "AI_ERP_AGENT_FOCUS_ASSISTANT_TIMEOUT": "20",
        }
        
        with patch.dict(os.environ, env_vars, clear=True):
            config = load_config_from_env()
            
            # Check revenue intelligence overrides
            revenue_config = config.agents["revenue_intelligence"]
            assert revenue_config.enabled is False
            assert revenue_config.timeout_seconds == 60
            assert revenue_config.llm_model == "gpt-4"
            assert revenue_config.temperature == 0.5
            
            # Check focus assistant overrides
            focus_config = config.agents["focus_assistant"]
            assert focus_config.enabled is True
            assert focus_config.timeout_seconds == 20
            # Other values should remain default
            assert focus_config.llm_model == "gpt-3.5-turbo"


class TestConfigFileOperations:
    """Test configuration file save/load operations."""
    
    def test_save_and_load_config_file(self):
        """Test saving and loading configuration file."""
        # Create test configuration
        config = AgentSystemConfig(
            log_level="DEBUG",
            max_concurrent_agents=8,
            data_directory="/test/data"
        )
        
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            temp_file = f.name
        
        try:
            # Save configuration
            save_config_to_file(config, temp_file)
            
            # Verify file exists
            assert Path(temp_file).exists()
            
            # Load configuration
            loaded_config = load_config_from_file(temp_file)
            
            # Verify loaded configuration
            assert loaded_config.log_level == "DEBUG"
            assert loaded_config.max_concurrent_agents == 8
            assert loaded_config.data_directory == "/test/data"
            
        finally:
            # Clean up
            if Path(temp_file).exists():
                Path(temp_file).unlink()
    
    def test_save_config_creates_directory(self):
        """Test that save_config_to_file creates directories."""
        with tempfile.TemporaryDirectory() as temp_dir:
            config_path = Path(temp_dir) / "subdir" / "config.json"
            config = AgentSystemConfig(log_level="DEBUG")
            
            # Directory doesn't exist initially
            assert not config_path.parent.exists()
            
            # Save configuration
            save_config_to_file(config, str(config_path))
            
            # Directory and file should now exist
            assert config_path.parent.exists()
            assert config_path.exists()
    
    def test_load_config_file_not_found(self):
        """Test loading non-existent configuration file."""
        with pytest.raises(FileNotFoundError) as exc_info:
            load_config_from_file("/nonexistent/config.json")
        
        assert "Configuration file not found" in str(exc_info.value)
    
    def test_save_config_file_content(self):
        """Test configuration file content format."""
        config = AgentSystemConfig(
            log_level="WARNING",
            max_concurrent_agents=3
        )
        
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            temp_file = f.name
        
        try:
            # Save configuration
            save_config_to_file(config, temp_file)
            
            # Read and verify JSON content
            with open(temp_file, 'r') as f:
                data = json.load(f)
            
            assert data["log_level"] == "WARNING"
            assert data["max_concurrent_agents"] == 3
            assert "llm" in data
            assert "agents" in data
            
        finally:
            if Path(temp_file).exists():
                Path(temp_file).unlink()


class TestGetConfig:
    """Test get_config function with fallback logic."""
    
    def test_get_config_from_file(self):
        """Test getting configuration from file."""
        # Create test configuration file
        config = AgentSystemConfig(log_level="ERROR", max_concurrent_agents=7)
        
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            temp_file = f.name
        
        try:
            save_config_to_file(config, temp_file)
            
            # Mock environment variable to point to test file
            with patch.dict(os.environ, {"AI_ERP_CONFIG_FILE": temp_file}):
                loaded_config = get_config()
                
                assert loaded_config.log_level == "ERROR"
                assert loaded_config.max_concurrent_agents == 7
                
        finally:
            if Path(temp_file).exists():
                Path(temp_file).unlink()
    
    def test_get_config_fallback_to_env(self):
        """Test getting configuration falls back to environment."""
        # Use non-existent config file
        nonexistent_file = "/tmp/nonexistent_config.json"
        
        env_vars = {
            "AI_ERP_CONFIG_FILE": nonexistent_file,
            "AI_ERP_LOG_LEVEL": "CRITICAL",
            "AI_ERP_MAX_CONCURRENT_AGENTS": "15"
        }
        
        with patch.dict(os.environ, env_vars, clear=True):
            config = get_config()
            
            # Should get values from environment
            assert config.log_level == "CRITICAL"
            assert config.max_concurrent_agents == 15
    
    def test_get_config_saves_fallback_config(self):
        """Test that get_config saves fallback configuration."""
        with tempfile.TemporaryDirectory() as temp_dir:
            config_file = Path(temp_dir) / "test_config.json"
            
            env_vars = {
                "AI_ERP_CONFIG_FILE": str(config_file),
                "AI_ERP_LOG_LEVEL": "WARNING"
            }
            
            with patch.dict(os.environ, env_vars, clear=True):
                config = get_config()
                
                # Configuration should be saved to file
                assert config_file.exists()
                
                # Verify saved content
                with open(config_file, 'r') as f:
                    data = json.load(f)
                
                assert data["log_level"] == "WARNING"
    
    def test_get_config_save_failure_continues(self):
        """Test that get_config continues even if save fails."""
        # Use invalid path that can't be created
        invalid_path = "/root/invalid/config.json"  # Assuming no write permission
        
        env_vars = {
            "AI_ERP_CONFIG_FILE": invalid_path,
            "AI_ERP_LOG_LEVEL": "INFO"
        }
        
        with patch.dict(os.environ, env_vars, clear=True):
            # Should not raise exception even if save fails
            config = get_config()
            assert config.log_level == "INFO"