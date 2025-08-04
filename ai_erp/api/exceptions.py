"""Custom exceptions for the API layer."""

from enum import Enum
from typing import Optional, Dict, Any


class ErrorSeverity(Enum):
    """Error severity levels."""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class ERPError(Exception):
    """Base ERP error with structured information."""
    
    def __init__(
        self,
        message: str,
        error_code: str,
        severity: ErrorSeverity = ErrorSeverity.MEDIUM,
        context: Optional[Dict[str, Any]] = None
    ):
        self.message = message
        self.error_code = error_code
        self.severity = severity
        self.context = context or {}
        super().__init__(message)


class ValidationError(ERPError):
    """Data validation error."""
    
    def __init__(self, message: str, context: Optional[Dict[str, Any]] = None):
        super().__init__(
            message=message,
            error_code="VALIDATION_ERROR",
            severity=ErrorSeverity.LOW,
            context=context
        )


class NotFoundError(ERPError):
    """Entity not found error."""
    
    def __init__(self, entity_type: str, entity_id: Any, context: Optional[Dict[str, Any]] = None):
        super().__init__(
            message=f"{entity_type} with ID {entity_id} not found",
            error_code="NOT_FOUND_ERROR",
            severity=ErrorSeverity.LOW,
            context=context or {"entity_type": entity_type, "entity_id": entity_id}
        )


class DatabaseError(ERPError):
    """Database operation error."""
    
    def __init__(self, message: str, context: Optional[Dict[str, Any]] = None):
        super().__init__(
            message=message,
            error_code="DATABASE_ERROR",
            severity=ErrorSeverity.HIGH,
            context=context
        )


class AuthenticationError(ERPError):
    """Authentication error."""
    
    def __init__(self, message: str = "Authentication required", context: Optional[Dict[str, Any]] = None):
        super().__init__(
            message=message,
            error_code="AUTH_ERROR",
            severity=ErrorSeverity.MEDIUM,
            context=context
        )


class AuthorizationError(ERPError):
    """Authorization error."""
    
    def __init__(self, message: str = "Insufficient permissions", context: Optional[Dict[str, Any]] = None):
        super().__init__(
            message=message,
            error_code="AUTH_FORBIDDEN",
            severity=ErrorSeverity.MEDIUM,
            context=context
        )


class BusinessLogicError(ERPError):
    """Business logic validation error."""
    
    def __init__(self, message: str, context: Optional[Dict[str, Any]] = None):
        super().__init__(
            message=message,
            error_code="BUSINESS_LOGIC_ERROR",
            severity=ErrorSeverity.MEDIUM,
            context=context
        )


class ExternalServiceError(ERPError):
    """External service integration error."""
    
    def __init__(self, service_name: str, message: str, context: Optional[Dict[str, Any]] = None):
        super().__init__(
            message=f"{service_name} service error: {message}",
            error_code="EXTERNAL_SERVICE_ERROR",
            severity=ErrorSeverity.HIGH,
            context=context or {"service": service_name}
        )