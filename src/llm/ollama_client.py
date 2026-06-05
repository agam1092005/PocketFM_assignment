"""Ollama LLM client for code generation."""

import requests
import json
from typing import Optional, Generator
from src.logger import setup_logger
from src.config import config

logger = setup_logger(__name__)


class OllamaError(Exception):
    """Raised when Ollama operations fail."""
    pass


class OllamaClient:
    """Client for interacting with Ollama API."""
    
    def __init__(
        self,
        base_url: str = None,
        model: str = None,
        temperature: float = None,
        max_tokens: int = None,
    ):
        """
        Initialize Ollama client.
        
        Args:
            base_url: Ollama API base URL
            model: Model name
            temperature: Temperature for generation (0.0-1.0)
            max_tokens: Maximum tokens to generate
        """
        self.base_url = base_url or config.ollama.base_url
        self.model = model or config.ollama.model
        self.temperature = temperature or config.ollama.temperature
        self.max_tokens = max_tokens or config.ollama.max_tokens
        
        logger.debug(
            f"Initialized OllamaClient: {self.base_url}, model={self.model}"
        )
    
    def _verify_connection(self) -> bool:
        """
        Verify that Ollama is running and accessible.
        
        Returns:
            True if connection successful
        
        Raises:
            OllamaError: If connection fails
        """
        try:
            response = requests.get(
                f"{self.base_url}/api/tags",
                timeout=5
            )
            if response.status_code != 200:
                raise OllamaError(f"Ollama returned status {response.status_code}")
            
            data = response.json()
            models = [m.get('name', '') for m in data.get('models', [])]
            
            if self.model not in models:
                raise OllamaError(
                    f"Model '{self.model}' not found. Available: {models}"
                )
            
            return True
        
        except requests.exceptions.ConnectionError:
            raise OllamaError(
                f"Cannot connect to Ollama at {self.base_url}. "
                "Make sure Ollama is running: ollama serve"
            )
        except requests.exceptions.Timeout:
            raise OllamaError(f"Ollama connection timed out")
    
    def generate(
        self,
        prompt: str,
        stream: bool = False,
        timeout: int = 120
    ) -> str:
        """
        Generate text using Ollama.
        
        Args:
            prompt: Input prompt
            stream: Whether to stream response
            timeout: Request timeout in seconds
        
        Returns:
            Generated text
        
        Raises:
            OllamaError: If generation fails
        """
        logger.debug(f"Generating with {self.model}...")
        logger.debug(f"Prompt: {prompt[:100]}...")
        
        try:
            payload = {
                "model": self.model,
                "prompt": prompt,
                "stream": stream,
                "temperature": self.temperature,
                "top_p": 0.9,
                "top_k": 40,
            }
            
            response = requests.post(
                f"{self.base_url}/api/generate",
                json=payload,
                timeout=timeout
            )
            
            if response.status_code != 200:
                raise OllamaError(
                    f"Ollama returned status {response.status_code}: "
                    f"{response.text}"
                )
            
            # Handle streaming vs non-streaming
            if stream:
                return self._handle_stream(response)
            else:
                data = response.json()
                result = data.get('response', '')
                logger.debug(f"Generated {len(result)} chars")
                return result
        
        except requests.exceptions.ConnectionError:
            raise OllamaError("Connection to Ollama failed")
        except requests.exceptions.Timeout:
            raise OllamaError("Ollama request timed out")
        except json.JSONDecodeError:
            raise OllamaError("Invalid JSON response from Ollama")
    
    def _handle_stream(self, response) -> str:
        """
        Handle streaming response from Ollama.
        
        Args:
            response: Requests response object
        
        Returns:
            Full accumulated response
        """
        result = ""
        
        for line in response.iter_lines():
            if line:
                try:
                    data = json.loads(line)
                    chunk = data.get('response', '')
                    result += chunk
                except json.JSONDecodeError:
                    continue
        
        return result
    
    def chat(
        self,
        messages: list,
        system: str = None,
        stream: bool = False,
        timeout: int = 120
    ) -> str:
        """
        Generate text using chat format.
        
        Args:
            messages: List of message dicts with 'role' and 'content'
            system: System prompt
            stream: Whether to stream response
            timeout: Request timeout in seconds
        
        Returns:
            Generated response
        
        Raises:
            OllamaError: If generation fails
        """
        logger.debug(f"Chat with {self.model}...")
        
        try:
            payload = {
                "model": self.model,
                "messages": messages,
                "stream": stream,
                "temperature": self.temperature,
            }
            
            if system:
                payload["system"] = system
            
            response = requests.post(
                f"{self.base_url}/api/chat",
                json=payload,
                timeout=timeout
            )
            
            if response.status_code != 200:
                raise OllamaError(
                    f"Ollama returned status {response.status_code}: "
                    f"{response.text}"
                )
            
            if stream:
                return self._handle_stream(response)
            else:
                data = response.json()
                result = data.get('message', {}).get('content', '')
                return result
        
        except requests.exceptions.ConnectionError:
            raise OllamaError("Connection to Ollama failed")
        except requests.exceptions.Timeout:
            raise OllamaError("Ollama request timed out")
