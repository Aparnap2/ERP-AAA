"""Client management API endpoints."""

import logging
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from ...database.engine import get_session
from ...database.repositories import RepositoryManager, NotFoundError, ValidationError, RepositoryError
from ..schemas import (
    ClientCreate, ClientUpdate, ClientResponse, ClientListResponse,
    ClientFilter, ClientStats, PaginationParams
)
from ..exceptions import ERPError, NotFoundError as APINotFoundError, DatabaseError
from ..auth import get_current_user, require_read, require_write, require_delete

logger = logging.getLogger(__name__)

router = APIRouter()


def get_repository_manager(session: Session = Depends(get_session)) -> RepositoryManager:
    """Get repository manager dependency."""
    return RepositoryManager(session)


@router.post("/", response_model=ClientResponse, status_code=201)
async def create_client(
    client_data: ClientCreate,
    repo_manager: RepositoryManager = Depends(get_repository_manager),
    current_user: dict = Depends(require_write)
) -> ClientResponse:
    """Create a new client."""
    try:
        # Check if client with email already exists
        existing_client = repo_manager.clients.get_by_email(client_data.email)
        if existing_client:
            raise ERPError(
                message=f"Client with email {client_data.email} already exists",
                error_code="CLIENT_EMAIL_EXISTS",
                context={"email": client_data.email}
            )
        
        # Convert schema to model
        from ...models.core import Client
        client = Client(**client_data.dict())
        
        # Create client
        created_client = repo_manager.clients.create(client)
        repo_manager.commit()
        
        logger.info(f"Created client: {created_client.name} ({created_client.id})")
        return ClientResponse.from_orm(created_client)
        
    except ValidationError as e:
        repo_manager.rollback()
        raise ERPError(
            message=f"Validation error: {str(e)}",
            error_code="CLIENT_VALIDATION_ERROR",
            context={"validation_error": str(e)}
        )
    except RepositoryError as e:
        repo_manager.rollback()
        raise DatabaseError(f"Failed to create client: {str(e)}")
    except Exception as e:
        repo_manager.rollback()
        logger.error(f"Unexpected error creating client: {e}")
        raise ERPError(
            message="Failed to create client",
            error_code="CLIENT_CREATE_ERROR",
            context={"error": str(e)}
        )


@router.get("/", response_model=ClientListResponse)
async def list_clients(
    pagination: PaginationParams = Depends(),
    filters: ClientFilter = Depends(),
    repo_manager: RepositoryManager = Depends(get_repository_manager),
    current_user: dict = Depends(require_read)
) -> ClientListResponse:
    """List clients with optional filtering and pagination."""
    try:
        # Get total count
        total_count = repo_manager.clients.count()
        
        # Get clients with pagination
        clients = repo_manager.clients.list_all(
            limit=pagination.limit,
            offset=pagination.offset
        )
        
        # Apply filters if provided
        if filters.health_score_min is not None:
            clients = [c for c in clients if c.health_score >= filters.health_score_min]
        if filters.health_score_max is not None:
            clients = [c for c in clients if c.health_score <= filters.health_score_max]
        if filters.revenue_min is not None:
            clients = [c for c in clients if c.total_revenue >= filters.revenue_min]
        if filters.revenue_max is not None:
            clients = [c for c in clients if c.total_revenue <= filters.revenue_max]
        if filters.has_contact_since is not None:
            clients = [c for c in clients if c.last_contact and c.last_contact >= filters.has_contact_since]
        
        # Convert to response models
        client_responses = [ClientResponse.from_orm(client) for client in clients]
        
        return ClientListResponse(
            data=client_responses,
            total=total_count,
            limit=pagination.limit,
            offset=pagination.offset,
            has_more=pagination.offset + len(clients) < total_count
        )
        
    except RepositoryError as e:
        raise DatabaseError(f"Failed to list clients: {str(e)}")
    except Exception as e:
        logger.error(f"Unexpected error listing clients: {e}")
        raise ERPError(
            message="Failed to list clients",
            error_code="CLIENT_LIST_ERROR",
            context={"error": str(e)}
        )


@router.get("/{client_id}", response_model=ClientResponse)
async def get_client(
    client_id: int,
    repo_manager: RepositoryManager = Depends(get_repository_manager),
    current_user: dict = Depends(require_read)
) -> ClientResponse:
    """Get a specific client by ID."""
    try:
        client = repo_manager.clients.get_by_id(client_id)
        if not client:
            raise APINotFoundError("Client", client_id)
        
        return ClientResponse.from_orm(client)
        
    except NotFoundError:
        raise APINotFoundError("Client", client_id)
    except RepositoryError as e:
        raise DatabaseError(f"Failed to get client: {str(e)}")
    except Exception as e:
        logger.error(f"Unexpected error getting client {client_id}: {e}")
        raise ERPError(
            message="Failed to get client",
            error_code="CLIENT_GET_ERROR",
            context={"client_id": client_id, "error": str(e)}
        )


@router.put("/{client_id}", response_model=ClientResponse)
async def update_client(
    client_id: int,
    client_data: ClientUpdate,
    repo_manager: RepositoryManager = Depends(get_repository_manager),
    current_user: dict = Depends(require_write)
) -> ClientResponse:
    """Update a specific client."""
    try:
        # Get existing client
        existing_client = repo_manager.clients.get_by_id(client_id)
        if not existing_client:
            raise APINotFoundError("Client", client_id)
        
        # Check email uniqueness if email is being updated
        if client_data.email and client_data.email != existing_client.email:
            email_client = repo_manager.clients.get_by_email(client_data.email)
            if email_client and email_client.id != client_id:
                raise ERPError(
                    message=f"Client with email {client_data.email} already exists",
                    error_code="CLIENT_EMAIL_EXISTS",
                    context={"email": client_data.email}
                )
        
        # Update client data
        update_data = client_data.dict(exclude_unset=True)
        for field, value in update_data.items():
            setattr(existing_client, field, value)
        
        # Update in database
        updated_client = repo_manager.clients.update(client_id, existing_client)
        repo_manager.commit()
        
        logger.info(f"Updated client: {updated_client.name} ({updated_client.id})")
        return ClientResponse.from_orm(updated_client)
        
    except NotFoundError:
        raise APINotFoundError("Client", client_id)
    except ValidationError as e:
        repo_manager.rollback()
        raise ERPError(
            message=f"Validation error: {str(e)}",
            error_code="CLIENT_VALIDATION_ERROR",
            context={"validation_error": str(e)}
        )
    except RepositoryError as e:
        repo_manager.rollback()
        raise DatabaseError(f"Failed to update client: {str(e)}")
    except Exception as e:
        repo_manager.rollback()
        logger.error(f"Unexpected error updating client {client_id}: {e}")
        raise ERPError(
            message="Failed to update client",
            error_code="CLIENT_UPDATE_ERROR",
            context={"client_id": client_id, "error": str(e)}
        )


@router.delete("/{client_id}", status_code=204)
async def delete_client(
    client_id: int,
    repo_manager: RepositoryManager = Depends(get_repository_manager),
    current_user: dict = Depends(require_delete)
) -> None:
    """Delete a specific client."""
    try:
        # Check if client exists
        existing_client = repo_manager.clients.get_by_id(client_id)
        if not existing_client:
            raise APINotFoundError("Client", client_id)
        
        # Delete client
        success = repo_manager.clients.delete(client_id)
        if not success:
            raise ERPError(
                message="Failed to delete client",
                error_code="CLIENT_DELETE_FAILED",
                context={"client_id": client_id}
            )
        
        repo_manager.commit()
        logger.info(f"Deleted client: {existing_client.name} ({client_id})")
        
    except NotFoundError:
        raise APINotFoundError("Client", client_id)
    except RepositoryError as e:
        repo_manager.rollback()
        raise DatabaseError(f"Failed to delete client: {str(e)}")
    except Exception as e:
        repo_manager.rollback()
        logger.error(f"Unexpected error deleting client {client_id}: {e}")
        raise ERPError(
            message="Failed to delete client",
            error_code="CLIENT_DELETE_ERROR",
            context={"client_id": client_id, "error": str(e)}
        )


@router.get("/{client_id}/invoices", response_model=List[dict])
async def get_client_invoices(
    client_id: int,
    repo_manager: RepositoryManager = Depends(get_repository_manager)
) -> List[dict]:
    """Get all invoices for a specific client."""
    try:
        # Check if client exists
        client = repo_manager.clients.get_by_id(client_id)
        if not client:
            raise APINotFoundError("Client", client_id)
        
        # Get client invoices
        invoices = repo_manager.invoices.get_by_client(client_id)
        
        # Convert to response format
        from ..schemas import InvoiceResponse
        return [InvoiceResponse.from_orm(invoice).dict() for invoice in invoices]
        
    except NotFoundError:
        raise APINotFoundError("Client", client_id)
    except RepositoryError as e:
        raise DatabaseError(f"Failed to get client invoices: {str(e)}")
    except Exception as e:
        logger.error(f"Unexpected error getting client {client_id} invoices: {e}")
        raise ERPError(
            message="Failed to get client invoices",
            error_code="CLIENT_INVOICES_ERROR",
            context={"client_id": client_id, "error": str(e)}
        )


@router.get("/{client_id}/tasks", response_model=List[dict])
async def get_client_tasks(
    client_id: int,
    repo_manager: RepositoryManager = Depends(get_repository_manager)
) -> List[dict]:
    """Get all tasks for a specific client."""
    try:
        # Check if client exists
        client = repo_manager.clients.get_by_id(client_id)
        if not client:
            raise APINotFoundError("Client", client_id)
        
        # Get client tasks
        tasks = repo_manager.tasks.get_by_client(client_id)
        
        # Convert to response format
        from ..schemas import TaskResponse
        return [TaskResponse.from_orm(task).dict() for task in tasks]
        
    except NotFoundError:
        raise APINotFoundError("Client", client_id)
    except RepositoryError as e:
        raise DatabaseError(f"Failed to get client tasks: {str(e)}")
    except Exception as e:
        logger.error(f"Unexpected error getting client {client_id} tasks: {e}")
        raise ERPError(
            message="Failed to get client tasks",
            error_code="CLIENT_TASKS_ERROR",
            context={"client_id": client_id, "error": str(e)}
        )


@router.put("/{client_id}/health-score", response_model=ClientResponse)
async def update_client_health_score(
    client_id: int,
    health_score: float = Query(..., ge=0, le=100),
    repo_manager: RepositoryManager = Depends(get_repository_manager)
) -> ClientResponse:
    """Update client health score."""
    try:
        # Update health score
        updated_client = repo_manager.clients.update_health_score(client_id, health_score)
        repo_manager.commit()
        
        logger.info(f"Updated health score for client {client_id}: {health_score}")
        return ClientResponse.from_orm(updated_client)
        
    except NotFoundError:
        raise APINotFoundError("Client", client_id)
    except RepositoryError as e:
        repo_manager.rollback()
        raise DatabaseError(f"Failed to update health score: {str(e)}")
    except Exception as e:
        repo_manager.rollback()
        logger.error(f"Unexpected error updating health score for client {client_id}: {e}")
        raise ERPError(
            message="Failed to update health score",
            error_code="CLIENT_HEALTH_UPDATE_ERROR",
            context={"client_id": client_id, "error": str(e)}
        )


@router.get("/stats/overview", response_model=ClientStats)
async def get_client_stats(
    repo_manager: RepositoryManager = Depends(get_repository_manager)
) -> ClientStats:
    """Get client statistics overview."""
    try:
        # Get basic counts
        total_clients = repo_manager.clients.count()
        at_risk_clients = len(repo_manager.clients.get_at_risk_clients())
        high_value_clients = len(repo_manager.clients.get_high_value_clients())
        
        # Calculate average health score
        all_clients = repo_manager.clients.list_all()
        average_health_score = (
            sum(client.health_score for client in all_clients) / len(all_clients)
            if all_clients else 0.0
        )
        
        return ClientStats(
            total_clients=total_clients,
            at_risk_clients=at_risk_clients,
            high_value_clients=high_value_clients,
            average_health_score=round(average_health_score, 2)
        )
        
    except RepositoryError as e:
        raise DatabaseError(f"Failed to get client stats: {str(e)}")
    except Exception as e:
        logger.error(f"Unexpected error getting client stats: {e}")
        raise ERPError(
            message="Failed to get client statistics",
            error_code="CLIENT_STATS_ERROR",
            context={"error": str(e)}
        )