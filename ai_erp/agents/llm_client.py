"""LLM client interface for OpenRouter and Ollama integration."""

import asyncio
import json
import logging
import os
from abc import ABC, abstractmethod
from typing import Dict, Any, List, Optional, Union
from pydantic import BaseModel, Field
import httpx
from openai import AsyncOpenAI


class LLMResponse(BaseModel):
    """Response from LLM service."""
    
    content: str
    model: str
    usage: Dict[str, int] = Field(default_factory=dict)
    finish_reason: str = "stop"
    response_time_ms: int = 0
    
    class Config:
        """Pydantic configuration."""
        validate_assignment = True


class LLMConfig(BaseModel):
    """Configuration for LLM clients."""
    
    primary_provider: str = "openrouter"
    fallback_provider: str = "ollama"
    openrouter_api_key: Optional[str] = None
    openrouter_base_url: str = "https://openrouter.ai/api/v1"
    ollama_base_url: str = "http://localhost:11434"
    default_model: str = "gpt-3.5-turbo"
    fallback_model: str = "llama2"
    timeout_seconds: int = 30
    max_retries: int = 3
    
    class Config:
        """Pydantic configuration."""
        validate_assignment = True


class BaseLLMClient(ABC):
    """Abstract base class for LLM clients."""
    
    def __init__(self, config: LLMConfig):
        self.config = config
        self.logger = logging.getLogger(f"ai_erp.llm.{self.__class__.__name__}")
    
    @abstractmethod
    async def generate(
        self,
        prompt: str,
        model: Optional[str] = None,
        temperature: float = 0.1,
        max_tokens: int = 1000,
        **kwargs
    ) -> LLMResponse:
        """Generate text using the LLM.
        
        Args:
            prompt: Input prompt
            model: Model to use (optional)
            temperature: Sampling temperature
            max_tokens: Maximum tokens to generate
            **kwargs: Additional model parameters
            
        Returns:
            LLMResponse with generated content
        """
        pass
    
    @abstractmethod
    async def is_available(self) -> bool:
        """Check if the LLM service is available.
        
        Returns:
            True if service is available
        """
        pass


class OpenRouterClient(BaseLLMClient):
    """OpenRouter API client."""
    
    def __init__(self, config: LLMConfig):
        super().__init__(config)
        self.client = AsyncOpenAI(
            api_key=config.openrouter_api_key or os.getenv("OPENROUTER_API_KEY"),
            base_url=config.openrouter_base_url
        )
    
    async def generate(
        self,
        prompt: str,
        model: Optional[str] = None,
        temperature: float = 0.1,
        max_tokens: int = 1000,
        **kwargs
    ) -> LLMResponse:
        """Generate text using OpenRouter API."""
        import time
        start_time = time.time()
        
        try:
            model = model or self.config.default_model
            
            response = await self.client.chat.completions.create(
                model=model,
                messages=[{"role": "user", "content": prompt}],
                temperature=temperature,
                max_tokens=max_tokens,
                **kwargs
            )
            
            response_time_ms = int((time.time() - start_time) * 1000)
            
            return LLMResponse(
                content=response.choices[0].message.content,
                model=response.model,
                usage={
                    "prompt_tokens": response.usage.prompt_tokens,
                    "completion_tokens": response.usage.completion_tokens,
                    "total_tokens": response.usage.total_tokens
                },
                finish_reason=response.choices[0].finish_reason,
                response_time_ms=response_time_ms
            )
            
        except Exception as e:
            self.logger.error(f"OpenRouter API error: {str(e)}")
            raise
    
    async def is_available(self) -> bool:
        """Check if OpenRouter API is available."""
        try:
            # Simple test request
            await self.client.chat.completions.create(
                model=self.config.default_model,
                messages=[{"role": "user", "content": "test"}],
                max_tokens=1
            )
            return True
        except Exception as e:
            self.logger.warning(f"OpenRouter not available: {str(e)}")
            return False


class OllamaClient(BaseLLMClient):
    """Ollama local client."""
    
    def __init__(self, config: LLMConfig):
        super().__init__(config)
        self.base_url = config.ollama_base_url
    
    async def generate(
        self,
        prompt: str,
        model: Optional[str] = None,
        temperature: float = 0.1,
        max_tokens: int = 1000,
        **kwargs
    ) -> LLMResponse:
        """Generate text using Ollama API."""
        import time
        start_time = time.time()
        
        try:
            model = model or self.config.fallback_model
            
            async with httpx.AsyncClient(timeout=self.config.timeout_seconds) as client:
                response = await client.post(
                    f"{self.base_url}/api/generate",
                    json={
                        "model": model,
                        "prompt": prompt,
                        "stream": False,
                        "options": {
                            "temperature": temperature,
                            "num_predict": max_tokens,
                            **kwargs
                        }
                    }
                )
                response.raise_for_status()
                data = response.json()
            
            response_time_ms = int((time.time() - start_time) * 1000)
            
            return LLMResponse(
                content=data.get("response", ""),
                model=model,
                usage={
                    "prompt_tokens": data.get("prompt_eval_count", 0),
                    "completion_tokens": data.get("eval_count", 0),
                    "total_tokens": data.get("prompt_eval_count", 0) + data.get("eval_count", 0)
                },
                finish_reason="stop" if data.get("done", False) else "length",
                response_time_ms=response_time_ms
            )
            
        except Exception as e:
            self.logger.error(f"Ollama API error: {str(e)}")
            raise
    
    async def is_available(self) -> bool:
        """Check if Ollama is available."""
        try:
            async with httpx.AsyncClient(timeout=5) as client:
                response = await client.get(f"{self.base_url}/api/tags")
                return response.status_code == 200
        except Exception as e:
            self.logger.warning(f"Ollama not available: {str(e)}")
            return False


class LLMClientManager:
    """Manager for LLM clients with fallback support."""
    
    def __init__(self, config: LLMConfig):
        self.config = config
        self.logger = logging.getLogger("ai_erp.llm.manager")
        
        # Initialize clients
        self.openrouter_client = OpenRouterClient(config)
        self.ollama_client = OllamaClient(config)
        
        # Current active client
        self._active_client: Optional[BaseLLMClient] = None
    
    async def get_client(self) -> BaseLLMClient:
        """Get available LLM client with fallback logic.
        
        Returns:
            Available LLM client
            
        Raises:
            RuntimeError: When no clients are available
        """
        # Check if we have a cached active client
        if self._active_client and await self._active_client.is_available():
            return self._active_client
        
        # Try primary provider first
        if self.config.primary_provider == "openrouter":
            if await self.openrouter_client.is_available():
                self._active_client = self.openrouter_client
                self.logger.info("Using OpenRouter as primary LLM client")
                return self._active_client
        
        # Fallback to Ollama
        if await self.ollama_client.is_available():
            self._active_client = self.ollama_client
            self.logger.info("Using Ollama as fallback LLM client")
            return self._active_client
        
        # No clients available
        raise RuntimeError("No LLM clients are available")
    
    async def generate(
        self,
        prompt: str,
        model: Optional[str] = None,
        temperature: float = 0.1,
        max_tokens: int = 1000,
        **kwargs
    ) -> LLMResponse:
        """Generate text with automatic fallback.
        
        Args:
            prompt: Input prompt
            model: Model to use (optional)
            temperature: Sampling temperature
            max_tokens: Maximum tokens to generate
            **kwargs: Additional model parameters
            
        Returns:
            LLMResponse with generated content
        """
        client = await self.get_client()
        
        try:
            return await client.generate(
                prompt=prompt,
                model=model,
                temperature=temperature,
                max_tokens=max_tokens,
                **kwargs
            )
        except Exception as e:
            self.logger.error(f"LLM generation failed: {str(e)}")
            
            # Try fallback if primary failed
            if client == self.openrouter_client:
                self.logger.info("Trying Ollama fallback")
                if await self.ollama_client.is_available():
                    self._active_client = self.ollama_client
                    return await self.ollama_client.generate(
                        prompt=prompt,
                        model=self.config.fallback_model,
                        temperature=temperature,
                        max_tokens=max_tokens,
                        **kwargs
                    )
            
            raise
    
    async def health_check(self) -> Dict[str, bool]:
        """Check health of all LLM clients.
        
        Returns:
            Dictionary with client availability status
        """
        return {
            "openrouter": await self.openrouter_client.is_available(),
            "ollama": await self.ollama_client.is_available()
        }
    
    def get_active_client_info(self) -> Dict[str, Any]:
        """Get information about the active client.
        
        Returns:
            Dictionary with active client information
        """
        if not self._active_client:
            return {"active_client": None}
        
        return {
            "active_client": self._active_client.__class__.__name__,
            "config": {
                "primary_provider": self.config.primary_provider,
                "fallback_provider": self.config.fallback_provider,
                "default_model": self.config.default_model,
                "fallback_model": self.config.fallback_model
            }
        }