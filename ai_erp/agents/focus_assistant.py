"""Focus Assistant Agent for intelligent task prioritization and daily planning."""

import json
from datetime import date, datetime, timedelta
from typing import Dict, Any, List, Optional, Tuple
from pydantic import BaseModel, Field

from .base import BaseAgent, AgentConfig, AgentError, ErrorSeverity
from ..models.core import Task, Client, TaskStatus


class TimeBlock(BaseModel):
    """Time block suggestion for focused work sessions."""
    
    start_time: str = Field(..., description="Start time in HH:MM format")
    end_time: str = Field(..., description="End time in HH:MM format")
    duration_hours: float = Field(..., gt=0, le=8)
    task_ids: List[int] = Field(default_factory=list)
    focus_type: str = Field(..., description="Type of focus work")
    description: str = Field(..., description="Block description")
    
    class Config:
        """Pydantic configuration."""
        validate_assignment = True


class PriorityTask(BaseModel):
    """Priority task with calculated score and reasoning."""
    
    task: Task
    priority_score: float = Field(..., ge=0, le=100)
    deadline_points: float = Field(default=0.0, ge=0, le=40)
    client_value_points: float = Field(default=0.0, ge=0, le=30)
    client_health_points: float = Field(default=0.0, ge=0, le=30)
    reasoning: str = Field(..., description="Explanation of priority calculation")
    
    class Config:
        """Pydantic configuration."""
        validate_assignment = True


class DailyPriorities(BaseModel):
    """Daily priority recommendations."""
    
    date: date = Field(default_factory=date.today)
    top_tasks: List[PriorityTask] = Field(..., max_items=3)
    time_blocks: List[TimeBlock] = Field(default_factory=list)
    focus_recommendations: List[str] = Field(default_factory=list)
    total_estimated_hours: float = Field(default=0.0, ge=0)
    
    class Config:
        """Pydantic configuration."""
        validate_assignment = True
        json_encoders = {
            date: lambda v: v.isoformat()
        }


class FocusAssistantAgent(BaseAgent):
    """AI agent for intelligent task prioritization and daily planning."""
    
    def __init__(self, config: AgentConfig, llm_client=None):
        """Initialize the Focus Assistant Agent."""
        super().__init__(config, llm_client)
        
        # Priority scoring weights
        self.deadline_weight = 40.0  # Maximum points for deadline urgency
        self.client_value_weight = 30.0  # Maximum points for client value
        self.client_health_weight = 30.0  # Maximum points for client health
    
    def get_capabilities(self) -> List[str]:
        """Return list of agent capabilities."""
        return [
            "task_prioritization",
            "daily_planning",
            "time_blocking",
            "focus_recommendations",
            "deadline_analysis",
            "client_value_assessment"
        ]
    
    def validate_context(self, context: Dict[str, Any]) -> bool:
        """Validate required context data."""
        required_keys = ["tasks", "clients"]
        
        for key in required_keys:
            if key not in context:
                raise AgentError(
                    f"Missing required context key: {key}",
                    ErrorSeverity.HIGH,
                    "MISSING_CONTEXT_KEY"
                )
        
        # Validate data types
        if not isinstance(context["tasks"], list):
            raise AgentError(
                "Tasks must be a list",
                ErrorSeverity.HIGH,
                "INVALID_TASKS_TYPE"
            )
        
        if not isinstance(context["clients"], list):
            raise AgentError(
                "Clients must be a list",
                ErrorSeverity.HIGH,
                "INVALID_CLIENTS_TYPE"
            )
        
        return True
    
    async def execute(self, context: Dict[str, Any]) -> Dict[str, Any]:
        """Execute the Focus Assistant Agent workflow."""
        self.logger.info("Starting Focus Assistant Agent execution")
        
        try:
            # Extract context data
            tasks = context["tasks"]
            clients = context["clients"]
            email_insights = context.get("email_insights", [])
            
            # Create client lookup for efficiency
            client_lookup = {client.id: client for client in clients}
            
            # Filter active tasks (not completed)
            active_tasks = [
                task for task in tasks 
                if task.status != TaskStatus.COMPLETED
            ]
            
            self.logger.info(f"Processing {len(active_tasks)} active tasks")
            
            # Calculate priority scores for all tasks
            priority_tasks = []
            for task in active_tasks:
                client = client_lookup.get(task.client_id) if task.client_id else None
                priority_task = self._calculate_task_priority_detailed(task, client)
                priority_tasks.append(priority_task)
            
            # Sort by priority score (descending)
            priority_tasks.sort(key=lambda x: x.priority_score, reverse=True)
            
            # Generate daily priorities (top 3)
            daily_priorities = self._generate_daily_priorities(priority_tasks)
            
            # Generate time blocks
            time_blocks = self._generate_time_blocks(daily_priorities.top_tasks)
            daily_priorities.time_blocks = time_blocks
            
            # Generate focus recommendations
            focus_recommendations = await self._generate_focus_recommendations(
                daily_priorities.top_tasks, client_lookup
            )
            daily_priorities.focus_recommendations = focus_recommendations
            
            # Calculate total estimated hours
            total_hours = sum(
                task.task.estimated_hours or 2.0  # Default 2 hours if not specified
                for task in daily_priorities.top_tasks
            )
            daily_priorities.total_estimated_hours = total_hours
            
            self.logger.info(
                f"Generated daily priorities with {len(daily_priorities.top_tasks)} tasks, "
                f"{len(time_blocks)} time blocks, {total_hours:.1f} total hours"
            )
            
            return {
                "daily_priorities": daily_priorities.dict(),
                "all_priority_scores": [
                    {
                        "task_id": pt.task.id,
                        "title": pt.task.title,
                        "priority_score": pt.priority_score,
                        "reasoning": pt.reasoning
                    }
                    for pt in priority_tasks[:10]  # Top 10 for reference
                ],
                "summary": {
                    "total_active_tasks": len(active_tasks),
                    "top_priority_score": priority_tasks[0].priority_score if priority_tasks else 0,
                    "urgent_tasks_count": len([
                        pt for pt in priority_tasks 
                        if pt.deadline_points >= 30
                    ]),
                    "high_value_client_tasks": len([
                        pt for pt in priority_tasks 
                        if pt.client_value_points >= 20
                    ])
                }
            }
            
        except Exception as e:
            self.logger.error(f"Focus Assistant execution failed: {str(e)}")
            raise AgentError(
                f"Failed to generate daily priorities: {str(e)}",
                ErrorSeverity.HIGH,
                "EXECUTION_FAILED"
            )
    
    def calculate_task_priority(self, task: Task, client: Optional[Client] = None) -> float:
        """Calculate task priority score (0-100) using the defined algorithm.
        
        Scoring Algorithm:
        - Deadline urgency: 0-40 points
        - Client value: 0-30 points  
        - Client health: 0-30 points
        
        Args:
            task: Task to prioritize
            client: Associated client (optional)
            
        Returns:
            Priority score between 0 and 100
        """
        score = 0.0
        
        # Deadline urgency scoring (0-40 points)
        if task.due_date:
            days_until_due = (task.due_date - date.today()).days
            if days_until_due <= 0:  # Overdue
                score += 40
            elif days_until_due <= 1:  # Due today or tomorrow
                score += 35
            elif days_until_due <= 3:  # Due within 3 days
                score += 30
            elif days_until_due <= 7:  # Due within a week
                score += 20
            elif days_until_due <= 14:  # Due within 2 weeks
                score += 10
            # Tasks due later get 0 deadline points
        
        # Client value scoring (0-30 points)
        if client:
            if client.total_revenue >= 25000:  # High-value client
                score += 30
            elif client.total_revenue >= 10000:  # Medium-high value
                score += 25
            elif client.total_revenue >= 5000:   # Medium value
                score += 20
            elif client.total_revenue >= 1000:   # Low-medium value
                score += 15
            else:  # Low value or new client
                score += 10
        
        # Client health scoring (0-30 points)
        if client:
            if client.health_score < 50:  # Critical health - urgent attention
                score += 30
            elif client.health_score < 70:  # At-risk - high priority
                score += 25
            elif client.health_score < 80:  # Moderate risk
                score += 15
            elif client.health_score < 90:  # Good health
                score += 10
            # Excellent health (90+) gets 5 points for maintenance
            else:
                score += 5
        
        return min(score, 100.0)
    
    def _calculate_task_priority_detailed(
        self, 
        task: Task, 
        client: Optional[Client] = None
    ) -> PriorityTask:
        """Calculate detailed task priority with component breakdown."""
        
        # Calculate component scores
        deadline_points = self._calculate_deadline_points(task)
        client_value_points = self._calculate_client_value_points(client)
        client_health_points = self._calculate_client_health_points(client)
        
        total_score = deadline_points + client_value_points + client_health_points
        
        # Generate reasoning
        reasoning = self._generate_priority_reasoning(
            task, client, deadline_points, client_value_points, client_health_points
        )
        
        return PriorityTask(
            task=task,
            priority_score=min(total_score, 100.0),
            deadline_points=deadline_points,
            client_value_points=client_value_points,
            client_health_points=client_health_points,
            reasoning=reasoning
        )
    
    def _calculate_deadline_points(self, task: Task) -> float:
        """Calculate deadline urgency points (0-40)."""
        if not task.due_date:
            return 0.0
        
        days_until_due = (task.due_date - date.today()).days
        
        if days_until_due <= 0:  # Overdue
            return 40.0
        elif days_until_due <= 1:  # Due today or tomorrow
            return 35.0
        elif days_until_due <= 3:  # Due within 3 days
            return 30.0
        elif days_until_due <= 7:  # Due within a week
            return 20.0
        elif days_until_due <= 14:  # Due within 2 weeks
            return 10.0
        else:
            return 0.0
    
    def _calculate_client_value_points(self, client: Optional[Client]) -> float:
        """Calculate client value points (0-30)."""
        if not client:
            return 0.0
        
        if client.total_revenue >= 25000:
            return 30.0
        elif client.total_revenue >= 10000:
            return 25.0
        elif client.total_revenue >= 5000:
            return 20.0
        elif client.total_revenue >= 1000:
            return 15.0
        else:
            return 10.0
    
    def _calculate_client_health_points(self, client: Optional[Client]) -> float:
        """Calculate client health points (0-30)."""
        if not client:
            return 0.0
        
        if client.health_score < 50:
            return 30.0
        elif client.health_score < 70:
            return 25.0
        elif client.health_score < 80:
            return 15.0
        elif client.health_score < 90:
            return 10.0
        else:
            return 5.0
    
    def _generate_priority_reasoning(
        self,
        task: Task,
        client: Optional[Client],
        deadline_points: float,
        client_value_points: float,
        client_health_points: float
    ) -> str:
        """Generate human-readable reasoning for priority score."""
        
        reasons = []
        
        # Deadline reasoning
        if deadline_points >= 35:
            if task.due_date and task.due_date <= date.today():
                reasons.append("OVERDUE - requires immediate attention")
            else:
                reasons.append("Due within 1 day - urgent")
        elif deadline_points >= 20:
            reasons.append("Due within 1 week - high priority")
        elif deadline_points >= 10:
            reasons.append("Due within 2 weeks - moderate urgency")
        elif deadline_points == 0 and task.due_date:
            reasons.append("Due later - low urgency")
        elif not task.due_date:
            reasons.append("No deadline set")
        
        # Client value reasoning
        if client:
            if client_value_points >= 25:
                reasons.append(f"High-value client (${client.total_revenue:,.0f} revenue)")
            elif client_value_points >= 15:
                reasons.append(f"Medium-value client (${client.total_revenue:,.0f} revenue)")
            else:
                reasons.append(f"Lower-value client (${client.total_revenue:,.0f} revenue)")
        else:
            reasons.append("No client associated")
        
        # Client health reasoning
        if client:
            if client_health_points >= 25:
                reasons.append(f"At-risk client (health: {client.health_score:.0f}%)")
            elif client_health_points >= 10:
                reasons.append(f"Moderate client health (health: {client.health_score:.0f}%)")
            else:
                reasons.append(f"Healthy client (health: {client.health_score:.0f}%)")
        
        return "; ".join(reasons)
    
    def _generate_daily_priorities(self, priority_tasks: List[PriorityTask]) -> DailyPriorities:
        """Generate daily priorities with exactly 3 top tasks."""
        
        # Take top 3 tasks
        top_tasks = priority_tasks[:3]
        
        return DailyPriorities(
            top_tasks=top_tasks,
            date=date.today()
        )
    
    def _generate_time_blocks(self, priority_tasks: List[PriorityTask]) -> List[TimeBlock]:
        """Generate time blocking suggestions for 2-4 hour focused work sessions."""
        
        if not priority_tasks:
            return []
        
        time_blocks = []
        current_time = 9  # Start at 9 AM
        
        for i, priority_task in enumerate(priority_tasks):
            task = priority_task.task
            estimated_hours = task.estimated_hours or 2.0  # Default 2 hours
            
            # Ensure blocks are 2-4 hours
            block_hours = max(2.0, min(4.0, estimated_hours))
            
            # Calculate end time
            end_time = current_time + block_hours
            
            # Don't schedule past 6 PM
            if end_time > 18:
                break
            
            # Determine focus type based on task characteristics
            focus_type = self._determine_focus_type(priority_task)
            
            # Create time block
            time_block = TimeBlock(
                start_time=f"{int(current_time):02d}:{int((current_time % 1) * 60):02d}",
                end_time=f"{int(end_time):02d}:{int((end_time % 1) * 60):02d}",
                duration_hours=block_hours,
                task_ids=[task.id] if task.id else [],
                focus_type=focus_type,
                description=f"Focus block: {task.title}"
            )
            
            time_blocks.append(time_block)
            
            # Move to next time slot with 15-minute buffer
            current_time = end_time + 0.25
        
        return time_blocks
    
    def _determine_focus_type(self, priority_task: PriorityTask) -> str:
        """Determine the type of focus work based on task characteristics."""
        
        task = priority_task.task
        
        # Analyze task title and description for keywords
        text = (task.title + " " + (task.description or "")).lower()
        
        if any(word in text for word in ["review", "analyze", "research", "study"]):
            return "Deep Analysis"
        elif any(word in text for word in ["create", "write", "develop", "build"]):
            return "Creative Work"
        elif any(word in text for word in ["meeting", "call", "discuss", "present"]):
            return "Communication"
        elif any(word in text for word in ["urgent", "overdue", "critical", "asap"]):
            return "Urgent Response"
        elif priority_task.client_health_points >= 25:
            return "Client Recovery"
        else:
            return "Focused Work"
    
    async def _generate_focus_recommendations(
        self, 
        priority_tasks: List[PriorityTask],
        client_lookup: Dict[int, Client]
    ) -> List[str]:
        """Generate strategic focus recommendations using AI."""
        
        if not priority_tasks:
            return ["No priority tasks identified for today."]
        
        recommendations = []
        
        # Analyze task patterns
        urgent_count = sum(1 for pt in priority_tasks if pt.deadline_points >= 30)
        at_risk_clients = sum(1 for pt in priority_tasks if pt.client_health_points >= 25)
        high_value_tasks = sum(1 for pt in priority_tasks if pt.client_value_points >= 25)
        
        # Generate contextual recommendations
        if urgent_count > 0:
            recommendations.append(
                f"Focus on {urgent_count} urgent task{'s' if urgent_count > 1 else ''} "
                "first to prevent delays and client dissatisfaction."
            )
        
        if at_risk_clients > 0:
            recommendations.append(
                f"Prioritize {at_risk_clients} at-risk client task{'s' if at_risk_clients > 1 else ''} "
                "to prevent potential churn and maintain relationships."
            )
        
        if high_value_tasks > 0:
            recommendations.append(
                f"Dedicate quality time to {high_value_tasks} high-value client task{'s' if high_value_tasks > 1 else ''} "
                "to maximize revenue impact and satisfaction."
            )
        
        # Add general productivity recommendations
        total_hours = sum(pt.task.estimated_hours or 2.0 for pt in priority_tasks)
        if total_hours > 6:
            recommendations.append(
                "Consider breaking down larger tasks or deferring lower-priority items "
                "to maintain focus and quality."
            )
        
        recommendations.append(
            "Use time blocking to maintain deep focus and minimize context switching."
        )
        
        return recommendations[:5]  # Limit to 5 recommendations