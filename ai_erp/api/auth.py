"""Authentication and authorization middleware."""

import os
import logging
from typing import Optional
from fastapi import HTTPException, Depends, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from starlette.requests import Request

logger = logging.getLogger(__name__)

# Simple bearer token authentication for MVP
# In production, this would use JWT tokens, OAuth, etc.
security = HTTPBearer(auto_error=False)

# Default API key from environment or use a default for development
DEFAULT_API_KEY = os.getenv("API_KEY", "dev-api-key-12345")


class AuthenticationError(HTTPException):
    """Authentication error exception."""
    
    def __init__(self, detail: str = "Authentication required"):
        super().__init__(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=detail,
            headers={"WWW-Authenticate": "Bearer"}
        )


class AuthorizationError(HTTPException):
    """Authorization error exception."""
    
    def __init__(self, detail: str = "Insufficient permissions"):
        super().__init__(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=detail
        )


def get_current_user(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security)
) -> dict:
    """
    Get current authenticated user.
    
    For MVP, this is a simple API key check.
    In production, this would validate JWT tokens, check user permissions, etc.
    """
    # Skip authentication for health check and docs
    if request.url.path in ["/health", "/", "/docs", "/redoc", "/openapi.json"]:
        return {"user_id": "anonymous", "role": "anonymous"}
    
    # Check for API key in header
    if not credentials:
        # Check for API key in query params (for development)
        api_key = request.query_params.get("api_key")
        if not api_key:
            raise AuthenticationError("Missing authentication credentials")
        token = api_key
    else:
        token = credentials.credentials
    
    # Validate API key
    if token != DEFAULT_API_KEY:
        logger.warning(f"Invalid API key attempt from {request.client.host if request.client else 'unknown'}")
        raise AuthenticationError("Invalid authentication credentials")
    
    # Return user info (in production, this would come from a user database)
    return {
        "user_id": "default_user",
        "role": "admin",
        "permissions": ["read", "write", "delete"]
    }


def require_permission(permission: str):
    """
    Dependency to require specific permission.
    
    Args:
        permission: Required permission (e.g., "read", "write", "delete")
    """
    def permission_checker(current_user: dict = Depends(get_current_user)) -> dict:
        if current_user.get("role") == "anonymous":
            return current_user  # Skip permission check for anonymous routes
        
        user_permissions = current_user.get("permissions", [])
        if permission not in user_permissions:
            logger.warning(f"Permission denied: user {current_user.get('user_id')} lacks {permission}")
            raise AuthorizationError(f"Permission '{permission}' required")
        
        return current_user
    
    return permission_checker


def require_admin(current_user: dict = Depends(get_current_user)) -> dict:
    """Dependency to require admin role."""
    if current_user.get("role") != "admin":
        logger.warning(f"Admin access denied for user {current_user.get('user_id')}")
        raise AuthorizationError("Admin role required")
    
    return current_user


# Convenience dependencies
require_read = require_permission("read")
require_write = require_permission("write")
require_delete = require_permission("delete")


class AuthMiddleware:
    """Authentication middleware for logging and monitoring."""
    
    def __init__(self, app):
        self.app = app
    
    async def __call__(self, scope, receive, send):
        """Process authentication events."""
        if scope["type"] == "http":
            # Log authentication attempts
            request = Request(scope, receive)
            
            # Skip logging for static files and health checks
            if not request.url.path.startswith(("/static", "/health", "/docs", "/redoc")):
                logger.debug(f"Authentication check for {request.method} {request.url.path}")
        
        await self.app(scope, receive, send)


def get_api_key_info() -> dict:
    """Get API key information for development/debugging."""
    return {
        "api_key_configured": bool(DEFAULT_API_KEY),
        "api_key_source": "environment" if os.getenv("API_KEY") else "default",
        "authentication_enabled": True,
        "supported_methods": ["Bearer token", "Query parameter (dev only)"]
    }