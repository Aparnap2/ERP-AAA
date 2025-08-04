"""Unit tests for LLM client architecture."""

import pytest
import asyncio
from unittest.mock import Mock, AsyncMock, patch, MagicMock
import httpx
from openai import AsyncOpenAI

from ai_erp.agents.llm_client import (
    LLMConfig,
    LLMResponse,
    OpenRouterClient,
    OllamaClient,
    LLMClientManager
)


class TestLLMConfig:
    """Test LLMConfig model."""
    
    def test_llm_config_creation(self):
        """Test creating LLM configuration."""
        config = LLMConfig(
            primary_provider="openrouter",
            fallback_provider="ollama",
            openrouter_api_key="test-key",
            default_model="gpt-4"
        )
        
        assert config.primary_provider == "openrouter"
        assert config.fallback_provider == "ollama"
        assert config.openrouter_api_key == "test-key"
        assert config.default_model == "gpt-4"
    
    def test_llm_config_defaults(self):
        """Test LLM configuration defaults."""
        config = LLMConfig()
        
        assert config.primary_provider == "openrouter"
        assert config.fallback_provider == "ollama"
        assert config.openrouter_base_url == "https://openrouter.ai/api/v1"
        assert config.ollama_base_url == "http://localhost:11434"
        assert config.default_model == "gpt-3.5-turbo"
        assert config.fallback_model == "llama2"
        assert config.timeout_seconds == 30
        assert config.max_retries == 3


class TestLLMResponse:
    """Test LLMResponse model."""
    
    def test_llm_response_creation(self):
        """Test creating LLM response."""
        response = LLMResponse(
            content="Test response",
            model="gpt-3.5-turbo",
            usage={"prompt_tokens": 10, "completion_tokens": 20, "total_tokens": 30},
            finish_reason="stop",
            response_time_ms=1500
        )
        
        assert response.content == "Test response"
        assert response.model == "gpt-3.5-turbo"
        assert response.usage["total_tokens"] == 30
        assert response.finish_reason == "stop"
        assert response.response_time_ms == 1500
    
    def test_llm_response_defaults(self):
        """Test LLM response defaults."""
        response = LLMResponse(
            content="Test",
            model="gpt-3.5-turbo"
        )
        
        assert response.usage == {}
        assert response.finish_reason == "stop"
        assert response.response_time_ms == 0


class TestOpenRouterClient:
    """Test OpenRouterClient."""
    
    @pytest.fixture
    def config(self):
        """Create test LLM configuration."""
        return LLMConfig(
            openrouter_api_key="test-key",
            default_model="gpt-3.5-turbo"
        )
    
    @pytest.fixture
    def client(self, config):
        """Create OpenRouter client."""
        return OpenRouterClient(config)
    
    @pytest.mark.asyncio
    async def test_generate_success(self, client):
        """Test successful text generation."""
        # Mock the OpenAI client
        mock_response = Mock()
        mock_response.choices = [Mock()]
        mock_response.choices[0].message.content = "Generated text"
        mock_response.choices[0].finish_reason = "stop"
        mock_response.model = "gpt-3.5-turbo"
        mock_response.usage = Mock()
        mock_response.usage.prompt_tokens = 10
        mock_response.usage.completion_tokens = 20
        mock_response.usage.total_tokens = 30
        
        with patch.object(client.client.chat.completions, 'create', new_callable=AsyncMock) as mock_create:
            mock_create.return_value = mock_response
            
            response = await client.generate("Test prompt")
            
            assert response.content == "Generated text"
            assert response.model == "gpt-3.5-turbo"
            assert response.usage["total_tokens"] == 30
            assert response.finish_reason == "stop"
            assert response.response_time_ms > 0
            
            # Verify API call
            mock_create.assert_called_once()
            call_args = mock_create.call_args
            assert call_args[1]["model"] == "gpt-3.5-turbo"
            assert call_args[1]["messages"][0]["content"] == "Test prompt"
    
    @pytest.mark.asyncio
    async def test_generate_with_parameters(self, client):
        """Test text generation with custom parameters."""
        mock_response = Mock()
        mock_response.choices = [Mock()]
        mock_response.choices[0].message.content = "Generated text"
        mock_response.choices[0].finish_reason = "stop"
        mock_response.model = "gpt-4"
        mock_response.usage = Mock()
        mock_response.usage.prompt_tokens = 15
        mock_response.usage.completion_tokens = 25
        mock_response.usage.total_tokens = 40
        
        with patch.object(client.client.chat.completions, 'create', new_callable=AsyncMock) as mock_create:
            mock_create.return_value = mock_response
            
            response = await client.generate(
                "Test prompt",
                model="gpt-4",
                temperature=0.5,
                max_tokens=500
            )
            
            assert response.content == "Generated text"
            assert response.model == "gpt-4"
            
            # Verify parameters
            call_args = mock_create.call_args
            assert call_args[1]["model"] == "gpt-4"
            assert call_args[1]["temperature"] == 0.5
            assert call_args[1]["max_tokens"] == 500
    
    @pytest.mark.asyncio
    async def test_generate_error(self, client):
        """Test error handling in text generation."""
        with patch.object(client.client.chat.completions, 'create', new_callable=AsyncMock) as mock_create:
            mock_create.side_effect = Exception("API Error")
            
            with pytest.raises(Exception) as exc_info:
                await client.generate("Test prompt")
            
            assert "API Error" in str(exc_info.value)
    
    @pytest.mark.asyncio
    async def test_is_available_success(self, client):
        """Test availability check success."""
        mock_response = Mock()
        mock_response.choices = [Mock()]
        mock_response.choices[0].message.content = "test"
        mock_response.choices[0].finish_reason = "stop"
        mock_response.model = "gpt-3.5-turbo"
        mock_response.usage = Mock()
        mock_response.usage.prompt_tokens = 1
        mock_response.usage.completion_tokens = 1
        mock_response.usage.total_tokens = 2
        
        with patch.object(client.client.chat.completions, 'create', new_callable=AsyncMock) as mock_create:
            mock_create.return_value = mock_response
            
            is_available = await client.is_available()
            assert is_available is True
    
    @pytest.mark.asyncio
    async def test_is_available_failure(self, client):
        """Test availability check failure."""
        with patch.object(client.client.chat.completions, 'create', new_callable=AsyncMock) as mock_create:
            mock_create.side_effect = Exception("Connection error")
            
            is_available = await client.is_available()
            assert is_available is False


class TestOllamaClient:
    """Test OllamaClient."""
    
    @pytest.fixture
    def config(self):
        """Create test LLM configuration."""
        return LLMConfig(
            ollama_base_url="http://localhost:11434",
            fallback_model="llama2"
        )
    
    @pytest.fixture
    def client(self, config):
        """Create Ollama client."""
        return OllamaClient(config)
    
    @pytest.mark.asyncio
    async def test_generate_success(self, client):
        """Test successful text generation."""
        mock_response_data = {
            "response": "Generated text from Ollama",
            "done": True,
            "prompt_eval_count": 15,
            "eval_count": 25
        }
        
        with patch('httpx.AsyncClient') as mock_client_class:
            mock_client = AsyncMock()
            mock_client_class.return_value.__aenter__.return_value = mock_client
            
            mock_response = Mock()
            mock_response.json.return_value = mock_response_data
            mock_response.raise_for_status.return_value = None
            mock_client.post.return_value = mock_response
            
            response = await client.generate("Test prompt")
            
            assert response.content == "Generated text from Ollama"
            assert response.model == "llama2"
            assert response.usage["prompt_tokens"] == 15
            assert response.usage["completion_tokens"] == 25
            assert response.usage["total_tokens"] == 40
            assert response.finish_reason == "stop"
            assert response.response_time_ms > 0
    
    @pytest.mark.asyncio
    async def test_generate_with_parameters(self, client):
        """Test text generation with custom parameters."""
        mock_response_data = {
            "response": "Custom response",
            "done": True,
            "prompt_eval_count": 20,
            "eval_count": 30
        }
        
        with patch('httpx.AsyncClient') as mock_client_class:
            mock_client = AsyncMock()
            mock_client_class.return_value.__aenter__.return_value = mock_client
            
            mock_response = Mock()
            mock_response.json.return_value = mock_response_data
            mock_response.raise_for_status.return_value = None
            mock_client.post.return_value = mock_response
            
            response = await client.generate(
                "Test prompt",
                model="custom-model",
                temperature=0.7,
                max_tokens=200
            )
            
            assert response.content == "Custom response"
            assert response.model == "custom-model"
            
            # Verify API call parameters
            call_args = mock_client.post.call_args
            json_data = call_args[1]["json"]
            assert json_data["model"] == "custom-model"
            assert json_data["prompt"] == "Test prompt"
            assert json_data["options"]["temperature"] == 0.7
            assert json_data["options"]["num_predict"] == 200
    
    @pytest.mark.asyncio
    async def test_generate_error(self, client):
        """Test error handling in text generation."""
        with patch('httpx.AsyncClient') as mock_client_class:
            mock_client = AsyncMock()
            mock_client_class.return_value.__aenter__.return_value = mock_client
            mock_client.post.side_effect = httpx.RequestError("Connection failed")
            
            with pytest.raises(Exception):
                await client.generate("Test prompt")
    
    @pytest.mark.asyncio
    async def test_is_available_success(self, client):
        """Test availability check success."""
        with patch('httpx.AsyncClient') as mock_client_class:
            mock_client = AsyncMock()
            mock_client_class.return_value.__aenter__.return_value = mock_client
            
            mock_response = Mock()
            mock_response.status_code = 200
            mock_client.get.return_value = mock_response
            
            is_available = await client.is_available()
            assert is_available is True
    
    @pytest.mark.asyncio
    async def test_is_available_failure(self, client):
        """Test availability check failure."""
        with patch('httpx.AsyncClient') as mock_client_class:
            mock_client = AsyncMock()
            mock_client_class.return_value.__aenter__.return_value = mock_client
            mock_client.get.side_effect = httpx.RequestError("Connection failed")
            
            is_available = await client.is_available()
            assert is_available is False


class TestLLMClientManager:
    """Test LLMClientManager."""
    
    @pytest.fixture
    def config(self):
        """Create test LLM configuration."""
        return LLMConfig(
            primary_provider="openrouter",
            fallback_provider="ollama",
            openrouter_api_key="test-key"
        )
    
    @pytest.fixture
    def manager(self, config):
        """Create LLM client manager."""
        return LLMClientManager(config)
    
    @pytest.mark.asyncio
    async def test_get_client_primary_available(self, manager):
        """Test getting client when primary is available."""
        with patch.object(manager.openrouter_client, 'is_available', return_value=True):
            client = await manager.get_client()
            assert client == manager.openrouter_client
            assert manager._active_client == manager.openrouter_client
    
    @pytest.mark.asyncio
    async def test_get_client_fallback_to_ollama(self, manager):
        """Test fallback to Ollama when OpenRouter is unavailable."""
        with patch.object(manager.openrouter_client, 'is_available', return_value=False), \
             patch.object(manager.ollama_client, 'is_available', return_value=True):
            
            client = await manager.get_client()
            assert client == manager.ollama_client
            assert manager._active_client == manager.ollama_client
    
    @pytest.mark.asyncio
    async def test_get_client_no_clients_available(self, manager):
        """Test error when no clients are available."""
        with patch.object(manager.openrouter_client, 'is_available', return_value=False), \
             patch.object(manager.ollama_client, 'is_available', return_value=False):
            
            with pytest.raises(RuntimeError) as exc_info:
                await manager.get_client()
            
            assert "No LLM clients are available" in str(exc_info.value)
    
    @pytest.mark.asyncio
    async def test_get_client_cached(self, manager):
        """Test using cached active client."""
        # Set up cached client
        manager._active_client = manager.openrouter_client
        
        with patch.object(manager.openrouter_client, 'is_available', return_value=True) as mock_available:
            client = await manager.get_client()
            assert client == manager.openrouter_client
            mock_available.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_generate_success(self, manager):
        """Test successful text generation through manager."""
        mock_response = LLMResponse(
            content="Generated text",
            model="gpt-3.5-turbo",
            response_time_ms=1000
        )
        
        with patch.object(manager, 'get_client') as mock_get_client:
            mock_client = AsyncMock()
            mock_client.generate.return_value = mock_response
            mock_get_client.return_value = mock_client
            
            response = await manager.generate("Test prompt")
            
            assert response.content == "Generated text"
            assert response.model == "gpt-3.5-turbo"
            mock_client.generate.assert_called_once_with(
                prompt="Test prompt",
                model=None,
                temperature=0.1,
                max_tokens=1000
            )
    
    @pytest.mark.asyncio
    async def test_generate_with_fallback(self, manager):
        """Test text generation with automatic fallback."""
        mock_response = LLMResponse(
            content="Fallback response",
            model="llama2",
            response_time_ms=2000
        )
        
        # Mock primary client failure and fallback success
        with patch.object(manager, 'get_client') as mock_get_client, \
             patch.object(manager.ollama_client, 'is_available', return_value=True), \
             patch.object(manager.ollama_client, 'generate', return_value=mock_response):
            
            mock_primary_client = AsyncMock()
            mock_primary_client.generate.side_effect = Exception("Primary failed")
            mock_get_client.return_value = mock_primary_client
            
            # Set primary client as OpenRouter
            manager._active_client = manager.openrouter_client
            
            response = await manager.generate("Test prompt")
            
            assert response.content == "Fallback response"
            assert response.model == "llama2"
            assert manager._active_client == manager.ollama_client
    
    @pytest.mark.asyncio
    async def test_health_check(self, manager):
        """Test health check of all clients."""
        with patch.object(manager.openrouter_client, 'is_available', return_value=True), \
             patch.object(manager.ollama_client, 'is_available', return_value=False):
            
            health = await manager.health_check()
            
            assert health["openrouter"] is True
            assert health["ollama"] is False
    
    def test_get_active_client_info(self, manager):
        """Test getting active client information."""
        # No active client
        info = manager.get_active_client_info()
        assert info["active_client"] is None
        
        # With active client
        manager._active_client = manager.openrouter_client
        info = manager.get_active_client_info()
        assert info["active_client"] == "OpenRouterClient"
        assert "config" in info
        assert info["config"]["primary_provider"] == "openrouter"