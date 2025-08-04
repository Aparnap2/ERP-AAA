"""Invoice management API endpoints."""

import logging
from typing import List
from datetime import date
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from ...database.engine import get_session
from ...database.repositories import RepositoryManager, NotFoundError, ValidationError, RepositoryError
from ...models.core import InvoiceStatus
from ..schemas import (
    InvoiceCreate, InvoiceUpdate, InvoiceResponse, InvoiceListResponse,
    InvoiceStatusUpdate, InvoiceFilter, InvoiceStats, PaginationParams
)
from ..exceptions import ERPError, NotFoundError as APINotFoundError, DatabaseError, BusinessLogicError

logger = logging.getLogger(__name__)

router = APIRouter()


def get_repository_manager(session: Session = Depends(get_session)) -> RepositoryManager:
    """Get repository manager dependency."""
    return RepositoryManager(session)


@router.post("/", response_model=InvoiceResponse, status_code=201)
async def create_invoice(
    invoice_data: InvoiceCreate,
    repo_manager: RepositoryManager = Depends(get_repository_manager)
) -> InvoiceResponse:
    """Create a new invoice."""
    try:
        # Verify client exists
        client = repo_manager.clients.get_by_id(invoice_data.client_id)
        if not client:
            raise APINotFoundError("Client", invoice_data.client_id)
        
        # Convert schema to model
        from ...models.core import Invoice
        invoice = Invoice(**invoice_data.dict())
        
        # Create invoice
        created_invoice = repo_manager.invoices.create(invoice)
        repo_manager.commit()
        
        logger.info(f"Created invoice: {created_invoice.id} for client {created_invoice.client_id}")
        return InvoiceResponse.from_orm(created_invoice)
        
    except ValidationError as e:
        repo_manager.rollback()
        raise ERPError(
            message=f"Validation error: {str(e)}",
            error_code="INVOICE_VALIDATION_ERROR",
            context={"validation_error": str(e)}
        )
    except RepositoryError as e:
        repo_manager.rollback()
        raise DatabaseError(f"Failed to create invoice: {str(e)}")
    except Exception as e:
        repo_manager.rollback()
        logger.error(f"Unexpected error creating invoice: {e}")
        raise ERPError(
            message="Failed to create invoice",
            error_code="INVOICE_CREATE_ERROR",
            context={"error": str(e)}
        )


@router.get("/", response_model=InvoiceListResponse)
async def list_invoices(
    pagination: PaginationParams = Depends(),
    filters: InvoiceFilter = Depends(),
    repo_manager: RepositoryManager = Depends(get_repository_manager)
) -> InvoiceListResponse:
    """List invoices with optional filtering and pagination."""
    try:
        # Get total count
        total_count = repo_manager.invoices.count()
        
        # Get invoices with pagination
        invoices = repo_manager.invoices.list_all(
            limit=pagination.limit,
            offset=pagination.offset
        )
        
        # Apply filters
        if filters.client_id is not None:
            invoices = [i for i in invoices if i.client_id == filters.client_id]
        if filters.status is not None:
            invoices = [i for i in invoices if i.status == filters.status]
        if filters.amount_min is not None:
            invoices = [i for i in invoices if i.amount >= filters.amount_min]
        if filters.amount_max is not None:
            invoices = [i for i in invoices if i.amount <= filters.amount_max]
        if filters.due_date_from is not None:
            invoices = [i for i in invoices if i.due_date >= filters.due_date_from]
        if filters.due_date_to is not None:
            invoices = [i for i in invoices if i.due_date <= filters.due_date_to]
        if filters.overdue_only:
            invoices = [i for i in invoices if i.is_overdue]
        
        # Convert to response models
        invoice_responses = [InvoiceResponse.from_orm(invoice) for invoice in invoices]
        
        return InvoiceListResponse(
            data=invoice_responses,
            total=total_count,
            limit=pagination.limit,
            offset=pagination.offset,
            has_more=pagination.offset + len(invoices) < total_count
        )
        
    except RepositoryError as e:
        raise DatabaseError(f"Failed to list invoices: {str(e)}")
    except Exception as e:
        logger.error(f"Unexpected error listing invoices: {e}")
        raise ERPError(
            message="Failed to list invoices",
            error_code="INVOICE_LIST_ERROR",
            context={"error": str(e)}
        )


@router.get("/overdue", response_model=List[InvoiceResponse])
async def get_overdue_invoices(
    repo_manager: RepositoryManager = Depends(get_repository_manager)
) -> List[InvoiceResponse]:
    """Get all overdue invoices."""
    try:
        overdue_invoices = repo_manager.invoices.get_overdue_invoices()
        return [InvoiceResponse.from_orm(invoice) for invoice in overdue_invoices]
        
    except RepositoryError as e:
        raise DatabaseError(f"Failed to get overdue invoices: {str(e)}")
    except Exception as e:
        logger.error(f"Unexpected error getting overdue invoices: {e}")
        raise ERPError(
            message="Failed to get overdue invoices",
            error_code="INVOICE_OVERDUE_ERROR",
            context={"error": str(e)}
        )


@router.get("/{invoice_id}", response_model=InvoiceResponse)
async def get_invoice(
    invoice_id: int,
    repo_manager: RepositoryManager = Depends(get_repository_manager)
) -> InvoiceResponse:
    """Get a specific invoice by ID."""
    try:
        invoice = repo_manager.invoices.get_by_id(invoice_id)
        if not invoice:
            raise APINotFoundError("Invoice", invoice_id)
        
        return InvoiceResponse.from_orm(invoice)
        
    except NotFoundError:
        raise APINotFoundError("Invoice", invoice_id)
    except RepositoryError as e:
        raise DatabaseError(f"Failed to get invoice: {str(e)}")
    except Exception as e:
        logger.error(f"Unexpected error getting invoice {invoice_id}: {e}")
        raise ERPError(
            message="Failed to get invoice",
            error_code="INVOICE_GET_ERROR",
            context={"invoice_id": invoice_id, "error": str(e)}
        )


@router.put("/{invoice_id}", response_model=InvoiceResponse)
async def update_invoice(
    invoice_id: int,
    invoice_data: InvoiceUpdate,
    repo_manager: RepositoryManager = Depends(get_repository_manager)
) -> InvoiceResponse:
    """Update a specific invoice."""
    try:
        # Get existing invoice
        existing_invoice = repo_manager.invoices.get_by_id(invoice_id)
        if not existing_invoice:
            raise APINotFoundError("Invoice", invoice_id)
        
        # Verify client exists if client_id is being updated
        if invoice_data.client_id and invoice_data.client_id != existing_invoice.client_id:
            client = repo_manager.clients.get_by_id(invoice_data.client_id)
            if not client:
                raise APINotFoundError("Client", invoice_data.client_id)
        
        # Update invoice data
        update_data = invoice_data.dict(exclude_unset=True)
        for field, value in update_data.items():
            setattr(existing_invoice, field, value)
        
        # Validate business logic
        if existing_invoice.status == InvoiceStatus.PAID and not existing_invoice.paid_date:
            raise BusinessLogicError("Paid invoices must have a paid date")
        
        # Update in database
        updated_invoice = repo_manager.invoices.update(invoice_id, existing_invoice)
        repo_manager.commit()
        
        logger.info(f"Updated invoice: {updated_invoice.id}")
        return InvoiceResponse.from_orm(updated_invoice)
        
    except NotFoundError:
        raise APINotFoundError("Invoice", invoice_id)
    except ValidationError as e:
        repo_manager.rollback()
        raise ERPError(
            message=f"Validation error: {str(e)}",
            error_code="INVOICE_VALIDATION_ERROR",
            context={"validation_error": str(e)}
        )
    except RepositoryError as e:
        repo_manager.rollback()
        raise DatabaseError(f"Failed to update invoice: {str(e)}")
    except Exception as e:
        repo_manager.rollback()
        logger.error(f"Unexpected error updating invoice {invoice_id}: {e}")
        raise ERPError(
            message="Failed to update invoice",
            error_code="INVOICE_UPDATE_ERROR",
            context={"invoice_id": invoice_id, "error": str(e)}
        )


@router.patch("/{invoice_id}/status", response_model=InvoiceResponse)
async def update_invoice_status(
    invoice_id: int,
    status_data: InvoiceStatusUpdate,
    repo_manager: RepositoryManager = Depends(get_repository_manager)
) -> InvoiceResponse:
    """Update invoice status and paid date."""
    try:
        # Update status using repository method
        updated_invoice = repo_manager.invoices.update_status(
            invoice_id, 
            status_data.status, 
            status_data.paid_date
        )
        repo_manager.commit()
        
        logger.info(f"Updated invoice {invoice_id} status to {status_data.status}")
        return InvoiceResponse.from_orm(updated_invoice)
        
    except NotFoundError:
        raise APINotFoundError("Invoice", invoice_id)
    except RepositoryError as e:
        repo_manager.rollback()
        raise DatabaseError(f"Failed to update invoice status: {str(e)}")
    except Exception as e:
        repo_manager.rollback()
        logger.error(f"Unexpected error updating invoice {invoice_id} status: {e}")
        raise ERPError(
            message="Failed to update invoice status",
            error_code="INVOICE_STATUS_UPDATE_ERROR",
            context={"invoice_id": invoice_id, "error": str(e)}
        )


@router.delete("/{invoice_id}", status_code=204)
async def delete_invoice(
    invoice_id: int,
    repo_manager: RepositoryManager = Depends(get_repository_manager)
) -> None:
    """Delete a specific invoice."""
    try:
        # Check if invoice exists
        existing_invoice = repo_manager.invoices.get_by_id(invoice_id)
        if not existing_invoice:
            raise APINotFoundError("Invoice", invoice_id)
        
        # Business logic: Don't allow deletion of paid invoices
        if existing_invoice.status == InvoiceStatus.PAID:
            raise BusinessLogicError("Cannot delete paid invoices")
        
        # Delete invoice
        success = repo_manager.invoices.delete(invoice_id)
        if not success:
            raise ERPError(
                message="Failed to delete invoice",
                error_code="INVOICE_DELETE_FAILED",
                context={"invoice_id": invoice_id}
            )
        
        repo_manager.commit()
        logger.info(f"Deleted invoice: {invoice_id}")
        
    except NotFoundError:
        raise APINotFoundError("Invoice", invoice_id)
    except RepositoryError as e:
        repo_manager.rollback()
        raise DatabaseError(f"Failed to delete invoice: {str(e)}")
    except Exception as e:
        repo_manager.rollback()
        logger.error(f"Unexpected error deleting invoice {invoice_id}: {e}")
        raise ERPError(
            message="Failed to delete invoice",
            error_code="INVOICE_DELETE_ERROR",
            context={"invoice_id": invoice_id, "error": str(e)}
        )


@router.get("/stats/overview", response_model=InvoiceStats)
async def get_invoice_stats(
    repo_manager: RepositoryManager = Depends(get_repository_manager)
) -> InvoiceStats:
    """Get invoice statistics overview."""
    try:
        # Get basic counts
        total_invoices = repo_manager.invoices.count()
        overdue_invoices = len(repo_manager.invoices.get_overdue_invoices())
        
        # Get amounts
        all_invoices = repo_manager.invoices.list_all()
        total_amount = sum(invoice.amount for invoice in all_invoices)
        overdue_amount = repo_manager.invoices.get_total_overdue_amount()
        paid_invoices = [i for i in all_invoices if i.status == InvoiceStatus.PAID]
        paid_amount = sum(invoice.amount for invoice in paid_invoices)
        
        return InvoiceStats(
            total_invoices=total_invoices,
            overdue_invoices=overdue_invoices,
            total_amount=round(total_amount, 2),
            overdue_amount=round(overdue_amount, 2),
            paid_amount=round(paid_amount, 2)
        )
        
    except RepositoryError as e:
        raise DatabaseError(f"Failed to get invoice stats: {str(e)}")
    except Exception as e:
        logger.error(f"Unexpected error getting invoice stats: {e}")
        raise ERPError(
            message="Failed to get invoice statistics",
            error_code="INVOICE_STATS_ERROR",
            context={"error": str(e)}
        )


@router.get("/by-status/{status}", response_model=List[InvoiceResponse])
async def get_invoices_by_status(
    status: InvoiceStatus,
    repo_manager: RepositoryManager = Depends(get_repository_manager)
) -> List[InvoiceResponse]:
    """Get invoices by status."""
    try:
        invoices = repo_manager.invoices.get_by_status(status)
        return [InvoiceResponse.from_orm(invoice) for invoice in invoices]
        
    except RepositoryError as e:
        raise DatabaseError(f"Failed to get invoices by status: {str(e)}")
    except Exception as e:
        logger.error(f"Unexpected error getting invoices by status {status}: {e}")
        raise ERPError(
            message="Failed to get invoices by status",
            error_code="INVOICE_BY_STATUS_ERROR",
            context={"status": status, "error": str(e)}
        )