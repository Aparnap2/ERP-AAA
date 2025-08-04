"""Data models for the AI ERP system."""

from .core import Client, Invoice, Task, EmailInsight, InvoiceStatus, TaskStatus

__all__ = [
    "Client",
    "Invoice", 
    "Task",
    "EmailInsight",
    "InvoiceStatus",
    "TaskStatus"
]