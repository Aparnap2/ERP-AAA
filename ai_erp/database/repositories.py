"""Repository pattern implementation for database operations."""

from abc import ABC, abstractmethod
from typing import List, Optional, Dict, Any, Type, TypeVar, Generic
from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError, IntegrityError
from sqlalchemy import and_, or_, desc, asc, func
from datetime import date, datetime, timedelta
import logging

from .models import ClientORM, InvoiceORM, TaskORM, EmailInsightORM, AgentExecutionORM
from ..models.core import Client, Invoice, Task, EmailInsight, InvoiceStatus, TaskStatus

logger = logging.getLogger(__name__)

# Type variables for generic repository
T = TypeVar('T')  # Pydantic model type
ORM_T = TypeVar('ORM_T')  # SQLAlchemy ORM type


class RepositoryError(Exception):
    """Base repository error."""
    pass


class NotFoundError(RepositoryError):
    """Entity not found error."""
    pass


class ValidationError(RepositoryError):
    """Data validation error."""
    pass


class BaseRepository(Generic[T, ORM_T], ABC):
    """Base repository with common CRUD operations."""
    
    def __init__(self, session: Session, model_class: Type[T], orm_class: Type[ORM_T]):
        self.session = session
        self.model_class = model_class
        self.orm_class = orm_class
    
    @abstractmethod
    def _orm_to_model(self, orm_obj: ORM_T) -> T:
        """Convert ORM object to Pydantic model."""
        pass
    
    @abstractmethod
    def _model_to_orm(self, model_obj: T, orm_obj: Optional[ORM_T] = None) -> ORM_T:
        """Convert Pydantic model to ORM object."""
        pass
    
    def create(self, model_obj: T) -> T:
        """Create a new entity."""
        try:
            orm_obj = self._model_to_orm(model_obj)
            self.session.add(orm_obj)
            self.session.flush()  # Get the ID without committing
            self.session.refresh(orm_obj)
            return self._orm_to_model(orm_obj)
        except IntegrityError as e:
            self.session.rollback()
            logger.error(f"Integrity error creating {self.model_class.__name__}: {e}")
            raise ValidationError(f"Data integrity violation: {str(e)}")
        except SQLAlchemyError as e:
            self.session.rollback()
            logger.error(f"Database error creating {self.model_class.__name__}: {e}")
            raise RepositoryError(f"Failed to create entity: {str(e)}")
    
    def get_by_id(self, entity_id: int) -> Optional[T]:
        """Get entity by ID."""
        try:
            orm_obj = self.session.query(self.orm_class).filter(
                self.orm_class.id == entity_id
            ).first()
            return self._orm_to_model(orm_obj) if orm_obj else None
        except SQLAlchemyError as e:
            logger.error(f"Database error getting {self.model_class.__name__} by ID {entity_id}: {e}")
            raise RepositoryError(f"Failed to get entity: {str(e)}")
    
    def get_by_id_or_raise(self, entity_id: int) -> T:
        """Get entity by ID or raise NotFoundError."""
        entity = self.get_by_id(entity_id)
        if entity is None:
            raise NotFoundError(f"{self.model_class.__name__} with ID {entity_id} not found")
        return entity
    
    def update(self, entity_id: int, model_obj: T) -> T:
        """Update an existing entity."""
        try:
            orm_obj = self.session.query(self.orm_class).filter(
                self.orm_class.id == entity_id
            ).first()
            
            if not orm_obj:
                raise NotFoundError(f"{self.model_class.__name__} with ID {entity_id} not found")
            
            updated_orm = self._model_to_orm(model_obj, orm_obj)
            updated_orm.updated_at = datetime.now()
            
            self.session.flush()
            self.session.refresh(updated_orm)
            return self._orm_to_model(updated_orm)
            
        except IntegrityError as e:
            self.session.rollback()
            logger.error(f"Integrity error updating {self.model_class.__name__} {entity_id}: {e}")
            raise ValidationError(f"Data integrity violation: {str(e)}")
        except SQLAlchemyError as e:
            self.session.rollback()
            logger.error(f"Database error updating {self.model_class.__name__} {entity_id}: {e}")
            raise RepositoryError(f"Failed to update entity: {str(e)}")
    
    def delete(self, entity_id: int) -> bool:
        """Delete an entity by ID."""
        try:
            orm_obj = self.session.query(self.orm_class).filter(
                self.orm_class.id == entity_id
            ).first()
            
            if not orm_obj:
                return False
            
            self.session.delete(orm_obj)
            self.session.flush()
            return True
            
        except SQLAlchemyError as e:
            self.session.rollback()
            logger.error(f"Database error deleting {self.model_class.__name__} {entity_id}: {e}")
            raise RepositoryError(f"Failed to delete entity: {str(e)}")
    
    def list_all(self, limit: Optional[int] = None, offset: int = 0) -> List[T]:
        """List all entities with optional pagination."""
        try:
            query = self.session.query(self.orm_class)
            
            if offset > 0:
                query = query.offset(offset)
            if limit:
                query = query.limit(limit)
            
            orm_objects = query.all()
            return [self._orm_to_model(obj) for obj in orm_objects]
            
        except SQLAlchemyError as e:
            logger.error(f"Database error listing {self.model_class.__name__}: {e}")
            raise RepositoryError(f"Failed to list entities: {str(e)}")
    
    def count(self) -> int:
        """Count total entities."""
        try:
            return self.session.query(self.orm_class).count()
        except SQLAlchemyError as e:
            logger.error(f"Database error counting {self.model_class.__name__}: {e}")
            raise RepositoryError(f"Failed to count entities: {str(e)}")


class ClientRepository(BaseRepository[Client, ClientORM]):
    """Repository for client operations."""
    
    def __init__(self, session: Session):
        super().__init__(session, Client, ClientORM)
    
    def _orm_to_model(self, orm_obj: ClientORM) -> Client:
        """Convert ClientORM to Client model."""
        return Client(
            id=orm_obj.id,
            name=orm_obj.name,
            email=orm_obj.email,
            health_score=orm_obj.health_score,
            last_contact=orm_obj.last_contact,
            total_revenue=orm_obj.total_revenue,
            created_at=orm_obj.created_at,
            updated_at=orm_obj.updated_at
        )
    
    def _model_to_orm(self, model_obj: Client, orm_obj: Optional[ClientORM] = None) -> ClientORM:
        """Convert Client model to ClientORM."""
        if orm_obj is None:
            orm_obj = ClientORM()
        
        orm_obj.name = model_obj.name
        orm_obj.email = model_obj.email
        orm_obj.health_score = model_obj.health_score
        orm_obj.last_contact = model_obj.last_contact
        orm_obj.total_revenue = model_obj.total_revenue
        
        return orm_obj
    
    def get_by_email(self, email: str) -> Optional[Client]:
        """Get client by email address."""
        try:
            orm_obj = self.session.query(ClientORM).filter(
                ClientORM.email == email.lower()
            ).first()
            return self._orm_to_model(orm_obj) if orm_obj else None
        except SQLAlchemyError as e:
            logger.error(f"Database error getting client by email {email}: {e}")
            raise RepositoryError(f"Failed to get client by email: {str(e)}")
    
    def get_at_risk_clients(self, health_threshold: float = 70.0) -> List[Client]:
        """Get clients with health scores below threshold."""
        try:
            orm_objects = self.session.query(ClientORM).filter(
                ClientORM.health_score < health_threshold
            ).order_by(asc(ClientORM.health_score)).all()
            
            return [self._orm_to_model(obj) for obj in orm_objects]
        except SQLAlchemyError as e:
            logger.error(f"Database error getting at-risk clients: {e}")
            raise RepositoryError(f"Failed to get at-risk clients: {str(e)}")
    
    def get_high_value_clients(self, revenue_threshold: float = 10000.0) -> List[Client]:
        """Get clients with revenue above threshold."""
        try:
            orm_objects = self.session.query(ClientORM).filter(
                ClientORM.total_revenue >= revenue_threshold
            ).order_by(desc(ClientORM.total_revenue)).all()
            
            return [self._orm_to_model(obj) for obj in orm_objects]
        except SQLAlchemyError as e:
            logger.error(f"Database error getting high-value clients: {e}")
            raise RepositoryError(f"Failed to get high-value clients: {str(e)}")
    
    def update_health_score(self, client_id: int, health_score: float) -> Client:
        """Update client health score."""
        try:
            orm_obj = self.session.query(ClientORM).filter(
                ClientORM.id == client_id
            ).first()
            
            if not orm_obj:
                raise NotFoundError(f"Client with ID {client_id} not found")
            
            orm_obj.health_score = health_score
            orm_obj.updated_at = datetime.now()
            
            self.session.flush()
            self.session.refresh(orm_obj)
            return self._orm_to_model(orm_obj)
            
        except SQLAlchemyError as e:
            self.session.rollback()
            logger.error(f"Database error updating client health score: {e}")
            raise RepositoryError(f"Failed to update health score: {str(e)}")


class InvoiceRepository(BaseRepository[Invoice, InvoiceORM]):
    """Repository for invoice operations."""
    
    def __init__(self, session: Session):
        super().__init__(session, Invoice, InvoiceORM)
    
    def _orm_to_model(self, orm_obj: InvoiceORM) -> Invoice:
        """Convert InvoiceORM to Invoice model."""
        return Invoice(
            id=orm_obj.id,
            client_id=orm_obj.client_id,
            amount=orm_obj.amount,
            due_date=orm_obj.due_date,
            status=InvoiceStatus(orm_obj.status),
            created_date=orm_obj.created_date,
            paid_date=orm_obj.paid_date,
            created_at=orm_obj.created_at,
            updated_at=orm_obj.updated_at
        )
    
    def _model_to_orm(self, model_obj: Invoice, orm_obj: Optional[InvoiceORM] = None) -> InvoiceORM:
        """Convert Invoice model to InvoiceORM."""
        if orm_obj is None:
            orm_obj = InvoiceORM()
        
        orm_obj.client_id = model_obj.client_id
        orm_obj.amount = model_obj.amount
        orm_obj.due_date = model_obj.due_date
        orm_obj.status = model_obj.status.value
        orm_obj.created_date = model_obj.created_date
        orm_obj.paid_date = model_obj.paid_date
        
        return orm_obj
    
    def get_by_client(self, client_id: int) -> List[Invoice]:
        """Get all invoices for a client."""
        try:
            orm_objects = self.session.query(InvoiceORM).filter(
                InvoiceORM.client_id == client_id
            ).order_by(desc(InvoiceORM.created_date)).all()
            
            return [self._orm_to_model(obj) for obj in orm_objects]
        except SQLAlchemyError as e:
            logger.error(f"Database error getting invoices for client {client_id}: {e}")
            raise RepositoryError(f"Failed to get client invoices: {str(e)}")
    
    def get_overdue_invoices(self) -> List[Invoice]:
        """Get all overdue invoices."""
        try:
            orm_objects = self.session.query(InvoiceORM).filter(
                and_(
                    InvoiceORM.status != InvoiceStatus.PAID.value,
                    InvoiceORM.due_date < date.today()
                )
            ).order_by(asc(InvoiceORM.due_date)).all()
            
            return [self._orm_to_model(obj) for obj in orm_objects]
        except SQLAlchemyError as e:
            logger.error(f"Database error getting overdue invoices: {e}")
            raise RepositoryError(f"Failed to get overdue invoices: {str(e)}")
    
    def get_by_status(self, status: InvoiceStatus) -> List[Invoice]:
        """Get invoices by status."""
        try:
            orm_objects = self.session.query(InvoiceORM).filter(
                InvoiceORM.status == status.value
            ).order_by(desc(InvoiceORM.created_date)).all()
            
            return [self._orm_to_model(obj) for obj in orm_objects]
        except SQLAlchemyError as e:
            logger.error(f"Database error getting invoices by status {status}: {e}")
            raise RepositoryError(f"Failed to get invoices by status: {str(e)}")
    
    def get_total_overdue_amount(self) -> float:
        """Get total amount of overdue invoices."""
        try:
            result = self.session.query(func.sum(InvoiceORM.amount)).filter(
                and_(
                    InvoiceORM.status != InvoiceStatus.PAID.value,
                    InvoiceORM.due_date < date.today()
                )
            ).scalar()
            
            return float(result) if result else 0.0
        except SQLAlchemyError as e:
            logger.error(f"Database error calculating total overdue amount: {e}")
            raise RepositoryError(f"Failed to calculate overdue amount: {str(e)}")
    
    def update_status(self, invoice_id: int, status: InvoiceStatus, paid_date: Optional[date] = None) -> Invoice:
        """Update invoice status and paid date."""
        try:
            orm_obj = self.session.query(InvoiceORM).filter(
                InvoiceORM.id == invoice_id
            ).first()
            
            if not orm_obj:
                raise NotFoundError(f"Invoice with ID {invoice_id} not found")
            
            orm_obj.status = status.value
            if status == InvoiceStatus.PAID and paid_date:
                orm_obj.paid_date = paid_date
            elif status != InvoiceStatus.PAID:
                orm_obj.paid_date = None
            
            orm_obj.updated_at = datetime.now()
            
            self.session.flush()
            self.session.refresh(orm_obj)
            return self._orm_to_model(orm_obj)
            
        except SQLAlchemyError as e:
            self.session.rollback()
            logger.error(f"Database error updating invoice status: {e}")
            raise RepositoryError(f"Failed to update invoice status: {str(e)}")


class TaskRepository(BaseRepository[Task, TaskORM]):
    """Repository for task operations."""
    
    def __init__(self, session: Session):
        super().__init__(session, Task, TaskORM)
    
    def _orm_to_model(self, orm_obj: TaskORM) -> Task:
        """Convert TaskORM to Task model."""
        return Task(
            id=orm_obj.id,
            title=orm_obj.title,
            description=orm_obj.description,
            client_id=orm_obj.client_id,
            priority_score=orm_obj.priority_score,
            due_date=orm_obj.due_date,
            status=TaskStatus(orm_obj.status),
            created_by=orm_obj.created_by,
            estimated_hours=orm_obj.estimated_hours,
            created_at=orm_obj.created_at,
            updated_at=orm_obj.updated_at
        )
    
    def _model_to_orm(self, model_obj: Task, orm_obj: Optional[TaskORM] = None) -> TaskORM:
        """Convert Task model to TaskORM."""
        if orm_obj is None:
            orm_obj = TaskORM()
        
        orm_obj.title = model_obj.title
        orm_obj.description = model_obj.description
        orm_obj.client_id = model_obj.client_id
        orm_obj.priority_score = model_obj.priority_score
        orm_obj.due_date = model_obj.due_date
        orm_obj.status = model_obj.status.value
        orm_obj.created_by = model_obj.created_by
        orm_obj.estimated_hours = model_obj.estimated_hours
        
        return orm_obj
    
    def get_by_client(self, client_id: int) -> List[Task]:
        """Get all tasks for a client."""
        try:
            orm_objects = self.session.query(TaskORM).filter(
                TaskORM.client_id == client_id
            ).order_by(desc(TaskORM.priority_score)).all()
            
            return [self._orm_to_model(obj) for obj in orm_objects]
        except SQLAlchemyError as e:
            logger.error(f"Database error getting tasks for client {client_id}: {e}")
            raise RepositoryError(f"Failed to get client tasks: {str(e)}")
    
    def get_by_status(self, status: TaskStatus) -> List[Task]:
        """Get tasks by status."""
        try:
            orm_objects = self.session.query(TaskORM).filter(
                TaskORM.status == status.value
            ).order_by(desc(TaskORM.priority_score)).all()
            
            return [self._orm_to_model(obj) for obj in orm_objects]
        except SQLAlchemyError as e:
            logger.error(f"Database error getting tasks by status {status}: {e}")
            raise RepositoryError(f"Failed to get tasks by status: {str(e)}")
    
    def get_high_priority_tasks(self, limit: int = 3) -> List[Task]:
        """Get highest priority tasks."""
        try:
            orm_objects = self.session.query(TaskORM).filter(
                TaskORM.status != TaskStatus.COMPLETED.value
            ).order_by(desc(TaskORM.priority_score)).limit(limit).all()
            
            return [self._orm_to_model(obj) for obj in orm_objects]
        except SQLAlchemyError as e:
            logger.error(f"Database error getting high priority tasks: {e}")
            raise RepositoryError(f"Failed to get high priority tasks: {str(e)}")
    
    def get_overdue_tasks(self) -> List[Task]:
        """Get all overdue tasks."""
        try:
            orm_objects = self.session.query(TaskORM).filter(
                and_(
                    TaskORM.status != TaskStatus.COMPLETED.value,
                    TaskORM.due_date < date.today()
                )
            ).order_by(asc(TaskORM.due_date)).all()
            
            return [self._orm_to_model(obj) for obj in orm_objects]
        except SQLAlchemyError as e:
            logger.error(f"Database error getting overdue tasks: {e}")
            raise RepositoryError(f"Failed to get overdue tasks: {str(e)}")
    
    def update_priority_score(self, task_id: int, priority_score: float) -> Task:
        """Update task priority score."""
        try:
            orm_obj = self.session.query(TaskORM).filter(
                TaskORM.id == task_id
            ).first()
            
            if not orm_obj:
                raise NotFoundError(f"Task with ID {task_id} not found")
            
            orm_obj.priority_score = priority_score
            orm_obj.updated_at = datetime.now()
            
            self.session.flush()
            self.session.refresh(orm_obj)
            return self._orm_to_model(orm_obj)
            
        except SQLAlchemyError as e:
            self.session.rollback()
            logger.error(f"Database error updating task priority score: {e}")
            raise RepositoryError(f"Failed to update priority score: {str(e)}")


class EmailInsightRepository(BaseRepository[EmailInsight, EmailInsightORM]):
    """Repository for email insight operations."""
    
    def __init__(self, session: Session):
        super().__init__(session, EmailInsight, EmailInsightORM)
    
    def _orm_to_model(self, orm_obj: EmailInsightORM) -> EmailInsight:
        """Convert EmailInsightORM to EmailInsight model."""
        import json
        action_items = json.loads(orm_obj.action_items) if orm_obj.action_items else []
        
        return EmailInsight(
            id=orm_obj.id,
            client_id=orm_obj.client_id,
            sentiment_score=orm_obj.sentiment_score,
            action_items=action_items,
            urgency_level=orm_obj.urgency_level,
            processed_at=orm_obj.processed_at
        )
    
    def _model_to_orm(self, model_obj: EmailInsight, orm_obj: Optional[EmailInsightORM] = None) -> EmailInsightORM:
        """Convert EmailInsight model to EmailInsightORM."""
        import json
        
        if orm_obj is None:
            orm_obj = EmailInsightORM()
        
        orm_obj.client_id = model_obj.client_id
        orm_obj.sentiment_score = model_obj.sentiment_score
        orm_obj.action_items = json.dumps(model_obj.action_items)
        orm_obj.urgency_level = model_obj.urgency_level
        orm_obj.processed_at = model_obj.processed_at
        
        return orm_obj
    
    def get_by_client(self, client_id: int, limit: Optional[int] = None) -> List[EmailInsight]:
        """Get email insights for a client."""
        try:
            query = self.session.query(EmailInsightORM).filter(
                EmailInsightORM.client_id == client_id
            ).order_by(desc(EmailInsightORM.processed_at))
            
            if limit:
                query = query.limit(limit)
            
            orm_objects = query.all()
            return [self._orm_to_model(obj) for obj in orm_objects]
        except SQLAlchemyError as e:
            logger.error(f"Database error getting email insights for client {client_id}: {e}")
            raise RepositoryError(f"Failed to get email insights: {str(e)}")
    
    def get_recent_insights(self, days: int = 30) -> List[EmailInsight]:
        """Get recent email insights within specified days."""
        try:
            cutoff_date = datetime.now() - timedelta(days=days)
            orm_objects = self.session.query(EmailInsightORM).filter(
                EmailInsightORM.processed_at >= cutoff_date
            ).order_by(desc(EmailInsightORM.processed_at)).all()
            
            return [self._orm_to_model(obj) for obj in orm_objects]
        except SQLAlchemyError as e:
            logger.error(f"Database error getting recent email insights: {e}")
            raise RepositoryError(f"Failed to get recent insights: {str(e)}")
    
    def get_average_sentiment_by_client(self, client_id: int, days: int = 30) -> Optional[float]:
        """Get average sentiment score for a client."""
        try:
            from datetime import timedelta
            cutoff_date = datetime.now() - timedelta(days=days)
            
            result = self.session.query(func.avg(EmailInsightORM.sentiment_score)).filter(
                and_(
                    EmailInsightORM.client_id == client_id,
                    EmailInsightORM.processed_at >= cutoff_date
                )
            ).scalar()
            
            return float(result) if result else None
        except SQLAlchemyError as e:
            logger.error(f"Database error calculating average sentiment: {e}")
            raise RepositoryError(f"Failed to calculate average sentiment: {str(e)}")


class RepositoryManager:
    """Manages all repositories with a single session."""
    
    def __init__(self, session: Session):
        self.session = session
        self.clients = ClientRepository(session)
        self.invoices = InvoiceRepository(session)
        self.tasks = TaskRepository(session)
        self.email_insights = EmailInsightRepository(session)
    
    def commit(self):
        """Commit the current transaction."""
        try:
            self.session.commit()
        except SQLAlchemyError as e:
            self.session.rollback()
            logger.error(f"Database error during commit: {e}")
            raise RepositoryError(f"Failed to commit transaction: {str(e)}")
    
    def rollback(self):
        """Rollback the current transaction."""
        self.session.rollback()
    
    def close(self):
        """Close the session."""
        self.session.close()