"""Task management API endpoints."""

import logging
from typing import List
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from ...database.engine import get_session
from ...database.repositories import RepositoryManager, NotFoundError, ValidationError, RepositoryError
from ...models.core import TaskStatus
from ..schemas import (
    TaskCreate, TaskUpdate, TaskResponse, TaskListResponse,
    TaskStatusUpdate, TaskPriorityUpdate, TaskFilter, TaskStats, PaginationParams
)
from ..exceptions import ERPError, NotFoundError as APINotFoundError, DatabaseError

logger = logging.getLogger(__name__)

router = APIRouter()


def get_repository_manager(session: Session = Depends(get_session)) -> RepositoryManager:
    """Get repository manager dependency."""
    return RepositoryManager(session)


@router.post("/", response_model=TaskResponse, status_code=201)
async def create_task(
    task_data: TaskCreate,
    repo_manager: RepositoryManager = Depends(get_repository_manager)
) -> TaskResponse:
    """Create a new task."""
    try:
        # Verify client exists if client_id is provided
        if task_data.client_id:
            client = repo_manager.clients.get_by_id(task_data.client_id)
            if not client:
                raise APINotFoundError("Client", task_data.client_id)
        
        # Convert schema to model
        from ...models.core import Task
        task = Task(**task_data.dict())
        
        # Create task
        created_task = repo_manager.tasks.create(task)
        repo_manager.commit()
        
        logger.info(f"Created task: {created_task.title} ({created_task.id})")
        return TaskResponse.from_orm(created_task)
        
    except ValidationError as e:
        repo_manager.rollback()
        raise ERPError(
            message=f"Validation error: {str(e)}",
            error_code="TASK_VALIDATION_ERROR",
            context={"validation_error": str(e)}
        )
    except RepositoryError as e:
        repo_manager.rollback()
        raise DatabaseError(f"Failed to create task: {str(e)}")
    except Exception as e:
        repo_manager.rollback()
        logger.error(f"Unexpected error creating task: {e}")
        raise ERPError(
            message="Failed to create task",
            error_code="TASK_CREATE_ERROR",
            context={"error": str(e)}
        )


@router.get("/", response_model=TaskListResponse)
async def list_tasks(
    pagination: PaginationParams = Depends(),
    filters: TaskFilter = Depends(),
    repo_manager: RepositoryManager = Depends(get_repository_manager)
) -> TaskListResponse:
    """List tasks with optional filtering and pagination."""
    try:
        # Get total count
        total_count = repo_manager.tasks.count()
        
        # Get tasks with pagination
        tasks = repo_manager.tasks.list_all(
            limit=pagination.limit,
            offset=pagination.offset
        )
        
        # Apply filters
        if filters.client_id is not None:
            tasks = [t for t in tasks if t.client_id == filters.client_id]
        if filters.status is not None:
            tasks = [t for t in tasks if t.status == filters.status]
        if filters.priority_min is not None:
            tasks = [t for t in tasks if t.priority_score >= filters.priority_min]
        if filters.priority_max is not None:
            tasks = [t for t in tasks if t.priority_score <= filters.priority_max]
        if filters.due_date_from is not None:
            tasks = [t for t in tasks if t.due_date and t.due_date >= filters.due_date_from]
        if filters.due_date_to is not None:
            tasks = [t for t in tasks if t.due_date and t.due_date <= filters.due_date_to]
        if filters.overdue_only:
            tasks = [t for t in tasks if t.is_overdue]
        if filters.created_by is not None:
            tasks = [t for t in tasks if t.created_by == filters.created_by]
        
        # Convert to response models
        task_responses = [TaskResponse.from_orm(task) for task in tasks]
        
        return TaskListResponse(
            data=task_responses,
            total=total_count,
            limit=pagination.limit,
            offset=pagination.offset,
            has_more=pagination.offset + len(tasks) < total_count
        )
        
    except RepositoryError as e:
        raise DatabaseError(f"Failed to list tasks: {str(e)}")
    except Exception as e:
        logger.error(f"Unexpected error listing tasks: {e}")
        raise ERPError(
            message="Failed to list tasks",
            error_code="TASK_LIST_ERROR",
            context={"error": str(e)}
        )


@router.get("/high-priority", response_model=List[TaskResponse])
async def get_high_priority_tasks(
    limit: int = Query(default=3, ge=1, le=10),
    repo_manager: RepositoryManager = Depends(get_repository_manager)
) -> List[TaskResponse]:
    """Get highest priority tasks."""
    try:
        high_priority_tasks = repo_manager.tasks.get_high_priority_tasks(limit)
        return [TaskResponse.from_orm(task) for task in high_priority_tasks]
        
    except RepositoryError as e:
        raise DatabaseError(f"Failed to get high priority tasks: {str(e)}")
    except Exception as e:
        logger.error(f"Unexpected error getting high priority tasks: {e}")
        raise ERPError(
            message="Failed to get high priority tasks",
            error_code="TASK_HIGH_PRIORITY_ERROR",
            context={"error": str(e)}
        )


@router.get("/overdue", response_model=List[TaskResponse])
async def get_overdue_tasks(
    repo_manager: RepositoryManager = Depends(get_repository_manager)
) -> List[TaskResponse]:
    """Get all overdue tasks."""
    try:
        overdue_tasks = repo_manager.tasks.get_overdue_tasks()
        return [TaskResponse.from_orm(task) for task in overdue_tasks]
        
    except RepositoryError as e:
        raise DatabaseError(f"Failed to get overdue tasks: {str(e)}")
    except Exception as e:
        logger.error(f"Unexpected error getting overdue tasks: {e}")
        raise ERPError(
            message="Failed to get overdue tasks",
            error_code="TASK_OVERDUE_ERROR",
            context={"error": str(e)}
        )


@router.get("/{task_id}", response_model=TaskResponse)
async def get_task(
    task_id: int,
    repo_manager: RepositoryManager = Depends(get_repository_manager)
) -> TaskResponse:
    """Get a specific task by ID."""
    try:
        task = repo_manager.tasks.get_by_id(task_id)
        if not task:
            raise APINotFoundError("Task", task_id)
        
        return TaskResponse.from_orm(task)
        
    except NotFoundError:
        raise APINotFoundError("Task", task_id)
    except RepositoryError as e:
        raise DatabaseError(f"Failed to get task: {str(e)}")
    except Exception as e:
        logger.error(f"Unexpected error getting task {task_id}: {e}")
        raise ERPError(
            message="Failed to get task",
            error_code="TASK_GET_ERROR",
            context={"task_id": task_id, "error": str(e)}
        )


@router.put("/{task_id}", response_model=TaskResponse)
async def update_task(
    task_id: int,
    task_data: TaskUpdate,
    repo_manager: RepositoryManager = Depends(get_repository_manager)
) -> TaskResponse:
    """Update a specific task."""
    try:
        # Get existing task
        existing_task = repo_manager.tasks.get_by_id(task_id)
        if not existing_task:
            raise APINotFoundError("Task", task_id)
        
        # Verify client exists if client_id is being updated
        if task_data.client_id and task_data.client_id != existing_task.client_id:
            client = repo_manager.clients.get_by_id(task_data.client_id)
            if not client:
                raise APINotFoundError("Client", task_data.client_id)
        
        # Update task data
        update_data = task_data.dict(exclude_unset=True)
        for field, value in update_data.items():
            setattr(existing_task, field, value)
        
        # Update in database
        updated_task = repo_manager.tasks.update(task_id, existing_task)
        repo_manager.commit()
        
        logger.info(f"Updated task: {updated_task.title} ({updated_task.id})")
        return TaskResponse.from_orm(updated_task)
        
    except NotFoundError:
        raise APINotFoundError("Task", task_id)
    except ValidationError as e:
        repo_manager.rollback()
        raise ERPError(
            message=f"Validation error: {str(e)}",
            error_code="TASK_VALIDATION_ERROR",
            context={"validation_error": str(e)}
        )
    except RepositoryError as e:
        repo_manager.rollback()
        raise DatabaseError(f"Failed to update task: {str(e)}")
    except Exception as e:
        repo_manager.rollback()
        logger.error(f"Unexpected error updating task {task_id}: {e}")
        raise ERPError(
            message="Failed to update task",
            error_code="TASK_UPDATE_ERROR",
            context={"task_id": task_id, "error": str(e)}
        )


@router.patch("/{task_id}/status", response_model=TaskResponse)
async def update_task_status(
    task_id: int,
    status_data: TaskStatusUpdate,
    repo_manager: RepositoryManager = Depends(get_repository_manager)
) -> TaskResponse:
    """Update task status."""
    try:
        # Get existing task
        existing_task = repo_manager.tasks.get_by_id(task_id)
        if not existing_task:
            raise APINotFoundError("Task", task_id)
        
        # Update status
        existing_task.status = status_data.status
        updated_task = repo_manager.tasks.update(task_id, existing_task)
        repo_manager.commit()
        
        logger.info(f"Updated task {task_id} status to {status_data.status}")
        return TaskResponse.from_orm(updated_task)
        
    except NotFoundError:
        raise APINotFoundError("Task", task_id)
    except RepositoryError as e:
        repo_manager.rollback()
        raise DatabaseError(f"Failed to update task status: {str(e)}")
    except Exception as e:
        repo_manager.rollback()
        logger.error(f"Unexpected error updating task {task_id} status: {e}")
        raise ERPError(
            message="Failed to update task status",
            error_code="TASK_STATUS_UPDATE_ERROR",
            context={"task_id": task_id, "error": str(e)}
        )


@router.patch("/{task_id}/priority", response_model=TaskResponse)
async def update_task_priority(
    task_id: int,
    priority_data: TaskPriorityUpdate,
    repo_manager: RepositoryManager = Depends(get_repository_manager)
) -> TaskResponse:
    """Update task priority score."""
    try:
        # Update priority using repository method
        updated_task = repo_manager.tasks.update_priority_score(task_id, priority_data.priority_score)
        repo_manager.commit()
        
        logger.info(f"Updated task {task_id} priority to {priority_data.priority_score}")
        return TaskResponse.from_orm(updated_task)
        
    except NotFoundError:
        raise APINotFoundError("Task", task_id)
    except RepositoryError as e:
        repo_manager.rollback()
        raise DatabaseError(f"Failed to update task priority: {str(e)}")
    except Exception as e:
        repo_manager.rollback()
        logger.error(f"Unexpected error updating task {task_id} priority: {e}")
        raise ERPError(
            message="Failed to update task priority",
            error_code="TASK_PRIORITY_UPDATE_ERROR",
            context={"task_id": task_id, "error": str(e)}
        )


@router.delete("/{task_id}", status_code=204)
async def delete_task(
    task_id: int,
    repo_manager: RepositoryManager = Depends(get_repository_manager)
) -> None:
    """Delete a specific task."""
    try:
        # Check if task exists
        existing_task = repo_manager.tasks.get_by_id(task_id)
        if not existing_task:
            raise APINotFoundError("Task", task_id)
        
        # Delete task
        success = repo_manager.tasks.delete(task_id)
        if not success:
            raise ERPError(
                message="Failed to delete task",
                error_code="TASK_DELETE_FAILED",
                context={"task_id": task_id}
            )
        
        repo_manager.commit()
        logger.info(f"Deleted task: {existing_task.title} ({task_id})")
        
    except NotFoundError:
        raise APINotFoundError("Task", task_id)
    except RepositoryError as e:
        repo_manager.rollback()
        raise DatabaseError(f"Failed to delete task: {str(e)}")
    except Exception as e:
        repo_manager.rollback()
        logger.error(f"Unexpected error deleting task {task_id}: {e}")
        raise ERPError(
            message="Failed to delete task",
            error_code="TASK_DELETE_ERROR",
            context={"task_id": task_id, "error": str(e)}
        )


@router.get("/stats/overview", response_model=TaskStats)
async def get_task_stats(
    repo_manager: RepositoryManager = Depends(get_repository_manager)
) -> TaskStats:
    """Get task statistics overview."""
    try:
        # Get basic counts
        total_tasks = repo_manager.tasks.count()
        completed_tasks = len(repo_manager.tasks.get_by_status(TaskStatus.COMPLETED))
        overdue_tasks = len(repo_manager.tasks.get_overdue_tasks())
        
        # Get high priority tasks (priority > 70)
        all_tasks = repo_manager.tasks.list_all()
        high_priority_tasks = len([t for t in all_tasks if t.priority_score > 70])
        
        # Calculate average priority score
        average_priority_score = (
            sum(task.priority_score for task in all_tasks) / len(all_tasks)
            if all_tasks else 0.0
        )
        
        return TaskStats(
            total_tasks=total_tasks,
            completed_tasks=completed_tasks,
            overdue_tasks=overdue_tasks,
            high_priority_tasks=high_priority_tasks,
            average_priority_score=round(average_priority_score, 2)
        )
        
    except RepositoryError as e:
        raise DatabaseError(f"Failed to get task stats: {str(e)}")
    except Exception as e:
        logger.error(f"Unexpected error getting task stats: {e}")
        raise ERPError(
            message="Failed to get task statistics",
            error_code="TASK_STATS_ERROR",
            context={"error": str(e)}
        )


@router.get("/by-status/{status}", response_model=List[TaskResponse])
async def get_tasks_by_status(
    status: TaskStatus,
    repo_manager: RepositoryManager = Depends(get_repository_manager)
) -> List[TaskResponse]:
    """Get tasks by status."""
    try:
        tasks = repo_manager.tasks.get_by_status(status)
        return [TaskResponse.from_orm(task) for task in tasks]
        
    except RepositoryError as e:
        raise DatabaseError(f"Failed to get tasks by status: {str(e)}")
    except Exception as e:
        logger.error(f"Unexpected error getting tasks by status {status}: {e}")
        raise ERPError(
            message="Failed to get tasks by status",
            error_code="TASK_BY_STATUS_ERROR",
            context={"status": status, "error": str(e)}
        )