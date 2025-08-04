"""Unit tests for Focus Assistant Agent."""

import pytest
from datetime import date, datetime, timedelta
from unittest.mock import Mock, AsyncMock

from ai_erp.agents.focus_assistant import FocusAssistantAgent, PriorityTask, DailyPriorities, TimeBlock
from ai_erp.agents.base import AgentConfig, AgentError
from ai_erp.models.core import Task, Client, TaskStatus


class TestFocusAssistantAgent:
    """Test suite for Focus Assistant Agent."""
    
    @pytest.fixture
    def agent_config(self):
        """Create agent configuration for testing."""
        return AgentConfig(
            name="focus_assistant",
            llm_model="gpt-3.5-turbo",
            timeout_seconds=30
        )
    
    @pytest.fixture
    def mock_llm_client(self):
        """Create mock LLM client."""
        return Mock()
    
    @pytest.fixture
    def agent(self, agent_config, mock_llm_client):
        """Create Focus Assistant Agent instance."""
        return FocusAssistantAgent(agent_config, mock_llm_client)
    
    @pytest.fixture
    def sample_clients(self):
        """Create sample clients for testing."""
        return [
            Client(
                id=1,
                name="High Value Client",
                email="high@example.com",
                total_revenue=15000.0,
                health_score=85.0,
                last_contact=date.today() - timedelta(days=5)
            ),
            Client(
                id=2,
                name="At Risk Client",
                email="risk@example.com",
                total_revenue=8000.0,
                health_score=45.0,
                last_contact=date.today() - timedelta(days=20)
            ),
            Client(
                id=3,
                name="New Client",
                email="new@example.com",
                total_revenue=500.0,
                health_score=95.0,
                last_contact=date.today() - timedelta(days=2)
            )
        ]
    
    @pytest.fixture
    def sample_tasks(self):
        """Create sample tasks for testing."""
        today = date.today()
        return [
            Task(
                id=1,
                title="Urgent client proposal review",
                client_id=1,
                due_date=today + timedelta(days=1),
                status=TaskStatus.TODO,
                estimated_hours=3.0
            ),
            Task(
                id=2,
                title="At-risk client outreach",
                client_id=2,
                due_date=today + timedelta(days=2),
                status=TaskStatus.TODO,
                estimated_hours=1.5
            ),
            Task(
                id=3,
                title="Weekly report preparation",
                client_id=None,
                due_date=today + timedelta(days=7),
                status=TaskStatus.TODO,
                estimated_hours=2.0
            ),
            Task(
                id=4,
                title="Overdue invoice follow-up",
                client_id=1,
                due_date=today - timedelta(days=2),
                status=TaskStatus.TODO,
                estimated_hours=1.0
            ),
            Task(
                id=5,
                title="Completed task",
                client_id=3,
                due_date=today + timedelta(days=1),
                status=TaskStatus.COMPLETED,
                estimated_hours=2.0
            )
        ]
    
    def test_agent_capabilities(self, agent):
        """Test agent capabilities list."""
        capabilities = agent.get_capabilities()
        
        expected_capabilities = [
            "task_prioritization",
            "daily_planning",
            "time_blocking",
            "focus_recommendations",
            "deadline_analysis",
            "client_value_assessment"
        ]
        
        assert all(cap in capabilities for cap in expected_capabilities)
    
    def test_validate_context_success(self, agent):
        """Test successful context validation."""
        context = {
            "tasks": [],
            "clients": []
        }
        
        assert agent.validate_context(context) is True
    
    def test_validate_context_missing_tasks(self, agent):
        """Test context validation with missing tasks."""
        context = {"clients": []}
        
        with pytest.raises(AgentError) as exc_info:
            agent.validate_context(context)
        
        assert "Missing required context key: tasks" in str(exc_info.value)
        assert exc_info.value.error_code == "MISSING_CONTEXT_KEY"
    
    def test_validate_context_missing_clients(self, agent):
        """Test context validation with missing clients."""
        context = {"tasks": []}
        
        with pytest.raises(AgentError) as exc_info:
            agent.validate_context(context)
        
        assert "Missing required context key: clients" in str(exc_info.value)
    
    def test_validate_context_invalid_tasks_type(self, agent):
        """Test context validation with invalid tasks type."""
        context = {
            "tasks": "not a list",
            "clients": []
        }
        
        with pytest.raises(AgentError) as exc_info:
            agent.validate_context(context)
        
        assert "Tasks must be a list" in str(exc_info.value)
        assert exc_info.value.error_code == "INVALID_TASKS_TYPE"
    
    def test_calculate_task_priority_urgent_deadline(self, agent, sample_clients):
        """Test priority calculation for urgent deadline."""
        client = sample_clients[0]  # High value client
        task = Task(
            id=1,
            title="Urgent task",
            client_id=client.id,
            due_date=date.today() + timedelta(days=1),  # Due tomorrow
            status=TaskStatus.TODO
        )
        
        priority = agent.calculate_task_priority(task, client)
        
        # Should get 35 (urgent deadline) + 25 (high value) + 10 (good health) = 70
        assert priority == 70.0
    
    def test_calculate_task_priority_overdue_task(self, agent, sample_clients):
        """Test priority calculation for overdue task."""
        client = sample_clients[0]  # High value client
        task = Task(
            id=1,
            title="Overdue task",
            client_id=client.id,
            due_date=date.today() - timedelta(days=1),  # Overdue
            status=TaskStatus.TODO
        )
        
        priority = agent.calculate_task_priority(task, client)
        
        # Should get 40 (overdue) + 25 (high value) + 10 (good health) = 75
        assert priority == 75.0
    
    def test_calculate_task_priority_at_risk_client(self, agent, sample_clients):
        """Test priority calculation for at-risk client."""
        client = sample_clients[1]  # At-risk client
        task = Task(
            id=1,
            title="At-risk client task",
            client_id=client.id,
            due_date=date.today() + timedelta(days=3),  # Due in 3 days
            status=TaskStatus.TODO
        )
        
        priority = agent.calculate_task_priority(task, client)
        
        # Should get 30 (3 days) + 20 (medium value) + 30 (at-risk) = 80
        assert priority == 80.0
    
    def test_calculate_task_priority_no_client(self, agent):
        """Test priority calculation for task without client."""
        task = Task(
            id=1,
            title="Internal task",
            client_id=None,
            due_date=date.today() + timedelta(days=7),  # Due in a week
            status=TaskStatus.TODO
        )
        
        priority = agent.calculate_task_priority(task, None)
        
        # Should get 20 (1 week) + 0 (no client) + 0 (no client) = 20
        assert priority == 20.0
    
    def test_calculate_task_priority_no_deadline(self, agent, sample_clients):
        """Test priority calculation for task without deadline."""
        client = sample_clients[0]  # High value client
        task = Task(
            id=1,
            title="No deadline task",
            client_id=client.id,
            due_date=None,
            status=TaskStatus.TODO
        )
        
        priority = agent.calculate_task_priority(task, client)
        
        # Should get 0 (no deadline) + 25 (high value) + 10 (good health) = 35
        assert priority == 35.0
    
    def test_calculate_task_priority_maximum_score(self, agent):
        """Test priority calculation doesn't exceed 100."""
        # Create extremely high-value, at-risk client
        client = Client(
            id=1,
            name="Critical Client",
            email="critical@example.com",
            total_revenue=50000.0,  # Very high value
            health_score=30.0  # Very at-risk
        )
        
        task = Task(
            id=1,
            title="Critical overdue task",
            client_id=client.id,
            due_date=date.today() - timedelta(days=5),  # Very overdue
            status=TaskStatus.TODO
        )
        
        priority = agent.calculate_task_priority(task, client)
        
        # Should be capped at 100
        assert priority == 100.0
    
    def test_calculate_deadline_points(self, agent):
        """Test deadline points calculation."""
        today = date.today()
        
        # Test overdue
        task_overdue = Task(id=1, title="Test", due_date=today - timedelta(days=1))
        assert agent._calculate_deadline_points(task_overdue) == 40.0
        
        # Test due today/tomorrow
        task_urgent = Task(id=2, title="Test", due_date=today + timedelta(days=1))
        assert agent._calculate_deadline_points(task_urgent) == 35.0
        
        # Test due in 3 days
        task_soon = Task(id=3, title="Test", due_date=today + timedelta(days=3))
        assert agent._calculate_deadline_points(task_soon) == 30.0
        
        # Test due in a week
        task_week = Task(id=4, title="Test", due_date=today + timedelta(days=7))
        assert agent._calculate_deadline_points(task_week) == 20.0
        
        # Test due in 2 weeks
        task_two_weeks = Task(id=5, title="Test", due_date=today + timedelta(days=14))
        assert agent._calculate_deadline_points(task_two_weeks) == 10.0
        
        # Test due later
        task_later = Task(id=6, title="Test", due_date=today + timedelta(days=30))
        assert agent._calculate_deadline_points(task_later) == 0.0
        
        # Test no deadline
        task_no_deadline = Task(id=7, title="Test", due_date=None)
        assert agent._calculate_deadline_points(task_no_deadline) == 0.0
    
    def test_calculate_client_value_points(self, agent):
        """Test client value points calculation."""
        # Test very high value
        client_very_high = Client(id=1, name="Test", email="test@example.com", total_revenue=30000.0)
        assert agent._calculate_client_value_points(client_very_high) == 30.0
        
        # Test high value
        client_high = Client(id=2, name="Test", email="test@example.com", total_revenue=15000.0)
        assert agent._calculate_client_value_points(client_high) == 25.0
        
        # Test medium value
        client_medium = Client(id=3, name="Test", email="test@example.com", total_revenue=7000.0)
        assert agent._calculate_client_value_points(client_medium) == 20.0
        
        # Test low-medium value
        client_low_medium = Client(id=4, name="Test", email="test@example.com", total_revenue=2000.0)
        assert agent._calculate_client_value_points(client_low_medium) == 15.0
        
        # Test low value
        client_low = Client(id=5, name="Test", email="test@example.com", total_revenue=500.0)
        assert agent._calculate_client_value_points(client_low) == 10.0
        
        # Test no client
        assert agent._calculate_client_value_points(None) == 0.0
    
    def test_calculate_client_health_points(self, agent):
        """Test client health points calculation."""
        # Test critical health
        client_critical = Client(id=1, name="Test", email="test@example.com", health_score=30.0)
        assert agent._calculate_client_health_points(client_critical) == 30.0
        
        # Test at-risk health
        client_at_risk = Client(id=2, name="Test", email="test@example.com", health_score=60.0)
        assert agent._calculate_client_health_points(client_at_risk) == 25.0
        
        # Test moderate health
        client_moderate = Client(id=3, name="Test", email="test@example.com", health_score=75.0)
        assert agent._calculate_client_health_points(client_moderate) == 15.0
        
        # Test good health
        client_good = Client(id=4, name="Test", email="test@example.com", health_score=85.0)
        assert agent._calculate_client_health_points(client_good) == 10.0
        
        # Test excellent health
        client_excellent = Client(id=5, name="Test", email="test@example.com", health_score=95.0)
        assert agent._calculate_client_health_points(client_excellent) == 5.0
        
        # Test no client
        assert agent._calculate_client_health_points(None) == 0.0
    
    def test_generate_priority_reasoning(self, agent):
        """Test priority reasoning generation."""
        client = Client(
            id=1,
            name="Test Client",
            email="test@example.com",
            total_revenue=15000.0,
            health_score=60.0
        )
        
        task = Task(
            id=1,
            title="Test task",
            client_id=client.id,
            due_date=date.today() + timedelta(days=1)
        )
        
        reasoning = agent._generate_priority_reasoning(
            task, client, 35.0, 25.0, 25.0
        )
        
        assert "Due within 1 day - urgent" in reasoning
        assert "High-value client ($15,000 revenue)" in reasoning
        assert "At-risk client (health: 60%)" in reasoning
    
    def test_generate_time_blocks(self, agent, sample_tasks):
        """Test time block generation."""
        # Create priority tasks
        priority_tasks = [
            PriorityTask(
                task=sample_tasks[0],  # 3 hours
                priority_score=80.0,
                reasoning="Test"
            ),
            PriorityTask(
                task=sample_tasks[1],  # 1.5 hours -> rounded to 2
                priority_score=70.0,
                reasoning="Test"
            ),
            PriorityTask(
                task=sample_tasks[2],  # 2 hours
                priority_score=60.0,
                reasoning="Test"
            )
        ]
        
        time_blocks = agent._generate_time_blocks(priority_tasks)
        
        assert len(time_blocks) == 3
        
        # Check first block
        assert time_blocks[0].start_time == "09:00"
        assert time_blocks[0].end_time == "12:00"  # 3 hours
        assert time_blocks[0].duration_hours == 3.0
        
        # Check second block
        assert time_blocks[1].start_time == "12:15"  # 15-minute buffer
        assert time_blocks[1].end_time == "14:15"  # 2 hours (minimum)
        assert time_blocks[1].duration_hours == 2.0
        
        # Check third block
        assert time_blocks[2].start_time == "14:30"
        assert time_blocks[2].end_time == "16:30"  # 2 hours
        assert time_blocks[2].duration_hours == 2.0
    
    def test_determine_focus_type(self, agent):
        """Test focus type determination."""
        # Test deep analysis
        task_analysis = Task(id=1, title="Review client proposal", description="Analyze requirements")
        priority_task_analysis = PriorityTask(task=task_analysis, priority_score=80.0, reasoning="Test")
        assert agent._determine_focus_type(priority_task_analysis) == "Deep Analysis"
        
        # Test creative work
        task_creative = Task(id=2, title="Create marketing campaign", description="Develop new strategy")
        priority_task_creative = PriorityTask(task=task_creative, priority_score=70.0, reasoning="Test")
        assert agent._determine_focus_type(priority_task_creative) == "Creative Work"
        
        # Test communication
        task_meeting = Task(id=3, title="Client meeting preparation", description="Discuss project status")
        priority_task_meeting = PriorityTask(task=task_meeting, priority_score=60.0, reasoning="Test")
        assert agent._determine_focus_type(priority_task_meeting) == "Communication"
        
        # Test urgent response
        task_urgent = Task(id=4, title="Urgent bug fix", description="Critical issue needs immediate attention")
        priority_task_urgent = PriorityTask(task=task_urgent, priority_score=90.0, reasoning="Test")
        assert agent._determine_focus_type(priority_task_urgent) == "Urgent Response"
        
        # Test client recovery
        task_recovery = Task(id=5, title="Regular task", description="Standard work")
        priority_task_recovery = PriorityTask(
            task=task_recovery, 
            priority_score=80.0, 
            client_health_points=30.0,  # At-risk client
            reasoning="Test"
        )
        assert agent._determine_focus_type(priority_task_recovery) == "Client Recovery"
        
        # Test default focused work
        task_default = Task(id=6, title="Regular task", description="Standard work")
        priority_task_default = PriorityTask(task=task_default, priority_score=50.0, reasoning="Test")
        assert agent._determine_focus_type(priority_task_default) == "Focused Work"
    
    @pytest.mark.asyncio
    async def test_execute_success(self, agent, sample_tasks, sample_clients):
        """Test successful agent execution."""
        context = {
            "tasks": sample_tasks,
            "clients": sample_clients,
            "email_insights": []
        }
        
        result = await agent.execute(context)
        
        # Check result structure
        assert "daily_priorities" in result
        assert "all_priority_scores" in result
        assert "summary" in result
        
        # Check daily priorities
        daily_priorities = result["daily_priorities"]
        assert len(daily_priorities["top_tasks"]) <= 3
        assert "time_blocks" in daily_priorities
        assert "focus_recommendations" in daily_priorities
        
        # Check summary
        summary = result["summary"]
        assert "total_active_tasks" in summary
        assert summary["total_active_tasks"] == 4  # Excluding completed task
        
        # Verify tasks are sorted by priority
        priority_scores = result["all_priority_scores"]
        for i in range(len(priority_scores) - 1):
            assert priority_scores[i]["priority_score"] >= priority_scores[i + 1]["priority_score"]
    
    @pytest.mark.asyncio
    async def test_execute_no_tasks(self, agent, sample_clients):
        """Test execution with no tasks."""
        context = {
            "tasks": [],
            "clients": sample_clients,
            "email_insights": []
        }
        
        result = await agent.execute(context)
        
        assert result["daily_priorities"]["top_tasks"] == []
        assert result["summary"]["total_active_tasks"] == 0
    
    @pytest.mark.asyncio
    async def test_execute_only_completed_tasks(self, agent, sample_clients):
        """Test execution with only completed tasks."""
        completed_task = Task(
            id=1,
            title="Completed task",
            status=TaskStatus.COMPLETED
        )
        
        context = {
            "tasks": [completed_task],
            "clients": sample_clients,
            "email_insights": []
        }
        
        result = await agent.execute(context)
        
        assert result["daily_priorities"]["top_tasks"] == []
        assert result["summary"]["total_active_tasks"] == 0
    
    @pytest.mark.asyncio
    async def test_generate_focus_recommendations(self, agent, sample_clients):
        """Test focus recommendations generation."""
        # Create priority tasks with different characteristics
        priority_tasks = [
            PriorityTask(
                task=Task(id=1, title="Overdue task", client_id=1),
                priority_score=90.0,
                deadline_points=40.0,  # Urgent
                client_value_points=25.0,
                client_health_points=10.0,
                reasoning="Test"
            ),
            PriorityTask(
                task=Task(id=2, title="At-risk client task", client_id=2),
                priority_score=85.0,
                deadline_points=20.0,
                client_value_points=20.0,
                client_health_points=30.0,  # At-risk
                reasoning="Test"
            ),
            PriorityTask(
                task=Task(id=3, title="High-value task", client_id=1),
                priority_score=80.0,
                deadline_points=10.0,
                client_value_points=30.0,  # High value
                client_health_points=10.0,
                reasoning="Test"
            )
        ]
        
        client_lookup = {client.id: client for client in sample_clients}
        
        recommendations = await agent._generate_focus_recommendations(priority_tasks, client_lookup)
        
        assert len(recommendations) > 0
        assert any("urgent" in rec.lower() for rec in recommendations)
        assert any("at-risk" in rec.lower() for rec in recommendations)
        assert any("high-value" in rec.lower() for rec in recommendations)
        assert any("time blocking" in rec.lower() for rec in recommendations)
    
    @pytest.mark.asyncio
    async def test_generate_focus_recommendations_empty_tasks(self, agent):
        """Test focus recommendations with no tasks."""
        recommendations = await agent._generate_focus_recommendations([], {})
        
        assert len(recommendations) == 1
        assert "No priority tasks identified" in recommendations[0]


class TestPriorityTaskModel:
    """Test PriorityTask model validation."""
    
    def test_priority_task_creation(self):
        """Test PriorityTask model creation."""
        task = Task(id=1, title="Test task")
        
        priority_task = PriorityTask(
            task=task,
            priority_score=75.5,
            deadline_points=30.0,
            client_value_points=25.0,
            client_health_points=20.5,
            reasoning="Test reasoning"
        )
        
        assert priority_task.task == task
        assert priority_task.priority_score == 75.5
        assert priority_task.deadline_points == 30.0
        assert priority_task.client_value_points == 25.0
        assert priority_task.client_health_points == 20.5
        assert priority_task.reasoning == "Test reasoning"
    
    def test_priority_task_validation(self):
        """Test PriorityTask model validation."""
        task = Task(id=1, title="Test task")
        
        # Test invalid priority score
        with pytest.raises(ValueError):
            PriorityTask(
                task=task,
                priority_score=150.0,  # Invalid: > 100
                reasoning="Test"
            )
        
        # Test invalid deadline points
        with pytest.raises(ValueError):
            PriorityTask(
                task=task,
                priority_score=50.0,
                deadline_points=50.0,  # Invalid: > 40
                reasoning="Test"
            )


class TestTimeBlockModel:
    """Test TimeBlock model validation."""
    
    def test_time_block_creation(self):
        """Test TimeBlock model creation."""
        time_block = TimeBlock(
            start_time="09:00",
            end_time="11:00",
            duration_hours=2.0,
            task_ids=[1, 2],
            focus_type="Deep Work",
            description="Morning focus block"
        )
        
        assert time_block.start_time == "09:00"
        assert time_block.end_time == "11:00"
        assert time_block.duration_hours == 2.0
        assert time_block.task_ids == [1, 2]
        assert time_block.focus_type == "Deep Work"
        assert time_block.description == "Morning focus block"
    
    def test_time_block_validation(self):
        """Test TimeBlock model validation."""
        # Test invalid duration
        with pytest.raises(ValueError):
            TimeBlock(
                start_time="09:00",
                end_time="11:00",
                duration_hours=0.0,  # Invalid: must be > 0
                focus_type="Deep Work",
                description="Test block"
            )
        
        # Test duration too long
        with pytest.raises(ValueError):
            TimeBlock(
                start_time="09:00",
                end_time="18:00",
                duration_hours=10.0,  # Invalid: > 8 hours
                focus_type="Deep Work",
                description="Test block"
            )


class TestDailyPrioritiesModel:
    """Test DailyPriorities model validation."""
    
    def test_daily_priorities_creation(self):
        """Test DailyPriorities model creation."""
        task = Task(id=1, title="Test task")
        priority_task = PriorityTask(task=task, priority_score=80.0, reasoning="Test")
        
        daily_priorities = DailyPriorities(
            top_tasks=[priority_task],
            date=date.today(),
            total_estimated_hours=2.5
        )
        
        assert len(daily_priorities.top_tasks) == 1
        assert daily_priorities.date == date.today()
        assert daily_priorities.total_estimated_hours == 2.5
    
    def test_daily_priorities_max_tasks(self):
        """Test DailyPriorities maximum tasks validation."""
        tasks = []
        for i in range(5):  # Try to add 5 tasks
            task = Task(id=i+1, title=f"Task {i+1}")
            priority_task = PriorityTask(task=task, priority_score=80.0, reasoning="Test")
            tasks.append(priority_task)
        
        # Should fail with more than 3 tasks
        with pytest.raises(ValueError):
            DailyPriorities(top_tasks=tasks)