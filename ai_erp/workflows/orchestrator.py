"""LangGraph workflow orchestrator for AI ERP system."""

import logging
from datetime import datetime
from typing import Dict, Any, List, Optional
from langgraph import StateGraph, END
from langgraph.graph import Graph

from .state import WorkflowState, WorkflowStatus, create_initial_state
from .nodes import (
    RevenueIntelligenceNode,
    FocusAssistantNode,
    ClientHealthNode,
    GrowthSpotterNode
)

logger = logging.getLogger(__name__)


class WorkflowOrchestrator:
    """LangGraph-based workflow orchestrator for AI ERP agents."""
    
    def __init__(self, llm_client=None):
        """Initialize the orchestrator with LLM client."""
        self.llm_client = llm_client
        self.logger = logging.getLogger("ai_erp.workflows.orchestrator")
        
        # Initialize workflow nodes
        self.revenue_node = RevenueIntelligenceNode(llm_client)
        self.focus_node = FocusAssistantNode(llm_client)
        self.health_node = ClientHealthNode(llm_client)
        self.growth_node = GrowthSpotterNode(llm_client)
        
        # Create workflows
        self.workflows = {
            "daily_briefing": self._create_daily_briefing_workflow(),
            "revenue_analysis": self._create_revenue_workflow(),
            "client_analysis": self._create_client_workflow(),
            "growth_analysis": self._create_growth_workflow()
        }
    
    def _create_daily_briefing_workflow(self) -> Graph:
        """Create daily briefing workflow with all agents."""
        workflow = StateGraph(WorkflowState)
        
        # Add nodes
        workflow.add_node("revenue_intelligence", self.revenue_node)
        workflow.add_node("focus_assistant", self.focus_node)
        workflow.add_node("client_health", self.health_node)
        workflow.add_node("growth_spotter", self.growth_node)
        workflow.add_node("generate_briefing", self._generate_daily_briefing)
        
        # Set entry point
        workflow.set_entry_point("revenue_intelligence")
        
        # Add edges for sequential execution
        workflow.add_edge("revenue_intelligence", "focus_assistant")
        workflow.add_edge("focus_assistant", "client_health")
        workflow.add_edge("client_health", "growth_spotter")
        workflow.add_edge("growth_spotter", "generate_briefing")
        workflow.add_edge("generate_briefing", END)
        
        return workflow.compile()
    
    def _create_revenue_workflow(self) -> Graph:
        """Create revenue-focused workflow."""
        workflow = StateGraph(WorkflowState)
        
        workflow.add_node("revenue_intelligence", self.revenue_node)
        workflow.add_node("generate_summary", self._generate_revenue_summary)
        
        workflow.set_entry_point("revenue_intelligence")
        workflow.add_edge("revenue_intelligence", "generate_summary")
        workflow.add_edge("generate_summary", END)
        
        return workflow.compile()
    
    def _create_client_workflow(self) -> Graph:
        """Create client-focused workflow."""
        workflow = StateGraph(WorkflowState)
        
        workflow.add_node("client_health", self.health_node)
        workflow.add_node("growth_spotter", self.growth_node)
        workflow.add_node("generate_client_report", self._generate_client_report)
        
        workflow.set_entry_point("client_health")
        workflow.add_edge("client_health", "growth_spotter")
        workflow.add_edge("growth_spotter", "generate_client_report")
        workflow.add_edge("generate_client_report", END)
        
        return workflow.compile()
    
    def _create_growth_workflow(self) -> Graph:
        """Create growth-focused workflow."""
        workflow = StateGraph(WorkflowState)
        
        workflow.add_node("growth_spotter", self.growth_node)
        workflow.add_node("generate_growth_report", self._generate_growth_report)
        
        workflow.set_entry_point("growth_spotter")
        workflow.add_edge("growth_spotter", "generate_growth_report")
        workflow.add_edge("generate_growth_report", END)
        
        return workflow.compile()
    
    async def execute_workflow(
        self,
        workflow_type: str,
        data: Dict[str, Any],
        workflow_id: Optional[str] = None
    ) -> WorkflowState:
        """Execute a workflow with the given data."""
        
        if workflow_type not in self.workflows:
            raise ValueError(f"Unknown workflow type: {workflow_type}")
        
        # Generate workflow ID if not provided
        if not workflow_id:
            workflow_id = f"{workflow_type}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        
        # Create initial state
        state = create_initial_state(
            workflow_id=workflow_id,
            workflow_type=workflow_type,
            invoices=data.get("invoices", []),
            clients=data.get("clients", []),
            tasks=data.get("tasks", []),
            email_insights=data.get("email_insights", [])
        )
        
        self.logger.info(f"Starting workflow: {workflow_type} ({workflow_id})")
        
        try:
            # Update status to running
            state["status"] = WorkflowStatus.RUNNING.value
            
            # Execute workflow
            workflow = self.workflows[workflow_type]
            final_state = await workflow.ainvoke(state)
            
            # Update completion status
            if final_state["status"] == WorkflowStatus.RUNNING.value:
                final_state["status"] = WorkflowStatus.COMPLETED.value
            
            self.logger.info(f"Workflow {workflow_type} ({workflow_id}) completed successfully")
            return final_state
            
        except Exception as e:
            self.logger.error(f"Workflow {workflow_type} ({workflow_id}) failed: {str(e)}")
            state["status"] = WorkflowStatus.FAILED.value
            state["errors"].append(f"Workflow execution failed: {str(e)}")
            return state
    
    def _generate_daily_briefing(self, state: WorkflowState) -> WorkflowState:
        """Generate daily briefing from all agent results."""
        try:
            briefing_items = []
            action_items = []
            recommendations = []
            
            # Revenue Intelligence summary
            if state.get("revenue_intelligence") and state["revenue_intelligence"].get("status") == "success":
                revenue_data = state["revenue_intelligence"]
                overdue_amount = revenue_data.get("total_overdue", 0)
                overdue_count = revenue_data.get("overdue_count", 0)
                
                if overdue_amount > 0:
                    briefing_items.append(f"${overdue_amount:,.2f} overdue across {overdue_count} invoices")
                    action_items.extend(revenue_data.get("follow_up_actions", []))
                
                recommendations.append("Monitor cash flow daily and automate follow-ups")
            
            # Focus Assistant summary
            if state.get("focus_assistant") and state["focus_assistant"].get("status") == "success":
                focus_data = state["focus_assistant"]
                priorities = focus_data.get("daily_priorities", [])
                
                if priorities:
                    top_task = priorities[0]["title"]
                    briefing_items.append(f"Top priority: {top_task}")
                    
                    for priority in priorities:
                        action_items.append({
                            "type": "task",
                            "title": priority["title"],
                            "priority_score": priority["priority_score"],
                            "estimated_hours": priority.get("estimated_hours", 2)
                        })
            
            # Client Health summary
            if state.get("client_health") and state["client_health"].get("status") == "success":
                health_data = state["client_health"]
                at_risk_count = health_data.get("at_risk_count", 0)
                
                if at_risk_count > 0:
                    briefing_items.append(f"{at_risk_count} clients at risk")
                    
                    for client in health_data.get("at_risk_clients", []):
                        for action in client.get("recommended_actions", []):
                            action_items.append({
                                "type": "client_outreach",
                                "client_name": client["client_name"],
                                "action": action,
                                "urgency": "high" if client["health_score"] < 50 else "medium"
                            })
            
            # Growth Spotter summary
            if state.get("growth_spotter") and state["growth_spotter"].get("status") == "success":
                growth_data = state["growth_spotter"]
                opportunity_value = growth_data.get("total_opportunity_value", 0)
                opportunity_count = len(growth_data.get("upsell_opportunities", []))
                
                if opportunity_value > 0:
                    briefing_items.append(f"${opportunity_value:,.2f} in growth opportunities ({opportunity_count} clients)")
                    recommendations.append("Schedule upsell conversations with high-confidence opportunities")
            
            # Create briefing summary
            if briefing_items:
                summary = "Today's priorities: " + "; ".join(briefing_items[:3])
            else:
                summary = "All systems running smoothly - no urgent items detected"
            
            state["daily_briefing"] = {
                "summary": summary,
                "briefing_items": briefing_items,
                "generated_at": datetime.now().isoformat()
            }
            
            state["action_items"] = action_items
            state["recommendations"] = recommendations
            
        except Exception as e:
            self.logger.error(f"Failed to generate daily briefing: {str(e)}")
            state["errors"].append(f"Daily briefing generation failed: {str(e)}")
        
        return state
    
    def _generate_revenue_summary(self, state: WorkflowState) -> WorkflowState:
        """Generate revenue-focused summary."""
        try:
            if state.get("revenue_intelligence") and state["revenue_intelligence"].get("status") == "success":
                revenue_data = state["revenue_intelligence"]
                
                summary = {
                    "total_outstanding": revenue_data.get("total_outstanding", 0),
                    "total_overdue": revenue_data.get("total_overdue", 0),
                    "follow_up_actions_needed": len(revenue_data.get("follow_up_actions", [])),
                    "cash_flow_forecast": revenue_data.get("cash_flow_forecast", []),
                    "key_insights": [
                        f"${revenue_data.get('total_overdue', 0):,.2f} requires immediate attention",
                        f"{len(revenue_data.get('follow_up_actions', []))} follow-up actions recommended"
                    ]
                }
                
                state["daily_briefing"] = {
                    "type": "revenue_summary",
                    "summary": summary,
                    "generated_at": datetime.now().isoformat()
                }
        
        except Exception as e:
            self.logger.error(f"Failed to generate revenue summary: {str(e)}")
            state["errors"].append(f"Revenue summary generation failed: {str(e)}")
        
        return state
    
    def _generate_client_report(self, state: WorkflowState) -> WorkflowState:
        """Generate client-focused report."""
        try:
            health_data = state.get("client_health", {})
            growth_data = state.get("growth_spotter", {})
            
            report = {
                "client_health_overview": {
                    "total_clients": health_data.get("total_clients", 0),
                    "healthy_clients": health_data.get("healthy_clients", 0),
                    "at_risk_clients": health_data.get("at_risk_count", 0)
                },
                "growth_opportunities": {
                    "total_opportunity_value": growth_data.get("total_opportunity_value", 0),
                    "high_confidence_count": growth_data.get("high_confidence_opportunities", 0),
                    "expansion_signals": len(growth_data.get("expansion_signals", []))
                },
                "key_actions": []
            }
            
            # Add key actions from both analyses
            if health_data.get("at_risk_clients"):
                report["key_actions"].append("Address at-risk client relationships immediately")
            
            if growth_data.get("upsell_opportunities"):
                report["key_actions"].append("Pursue identified upsell opportunities")
            
            state["daily_briefing"] = {
                "type": "client_report",
                "report": report,
                "generated_at": datetime.now().isoformat()
            }
        
        except Exception as e:
            self.logger.error(f"Failed to generate client report: {str(e)}")
            state["errors"].append(f"Client report generation failed: {str(e)}")
        
        return state
    
    def _generate_growth_report(self, state: WorkflowState) -> WorkflowState:
        """Generate growth-focused report."""
        try:
            if state.get("growth_spotter") and state["growth_spotter"].get("status") == "success":
                growth_data = state["growth_spotter"]
                
                report = {
                    "opportunity_summary": {
                        "total_value": growth_data.get("total_opportunity_value", 0),
                        "opportunity_count": len(growth_data.get("upsell_opportunities", [])),
                        "high_confidence_count": growth_data.get("high_confidence_opportunities", 0)
                    },
                    "top_opportunities": growth_data.get("upsell_opportunities", [])[:5],
                    "expansion_signals": growth_data.get("expansion_signals", []),
                    "recommendations": [
                        "Focus on high-confidence opportunities first",
                        "Schedule quarterly business reviews with top clients",
                        "Monitor expansion signals for timing"
                    ]
                }
                
                state["daily_briefing"] = {
                    "type": "growth_report",
                    "report": report,
                    "generated_at": datetime.now().isoformat()
                }
        
        except Exception as e:
            self.logger.error(f"Failed to generate growth report: {str(e)}")
            state["errors"].append(f"Growth report generation failed: {str(e)}")
        
        return state
    
    def get_available_workflows(self) -> List[str]:
        """Get list of available workflow types."""
        return list(self.workflows.keys())
    
    def get_workflow_info(self, workflow_type: str) -> Dict[str, Any]:
        """Get information about a specific workflow."""
        workflow_info = {
            "daily_briefing": {
                "description": "Complete daily business briefing with all agents",
                "agents": ["revenue_intelligence", "focus_assistant", "client_health", "growth_spotter"],
                "estimated_time": "30-60 seconds"
            },
            "revenue_analysis": {
                "description": "Revenue and cash flow analysis",
                "agents": ["revenue_intelligence"],
                "estimated_time": "10-20 seconds"
            },
            "client_analysis": {
                "description": "Client health and growth opportunity analysis",
                "agents": ["client_health", "growth_spotter"],
                "estimated_time": "20-40 seconds"
            },
            "growth_analysis": {
                "description": "Growth opportunity detection and analysis",
                "agents": ["growth_spotter"],
                "estimated_time": "10-20 seconds"
            }
        }
        
        return workflow_info.get(workflow_type, {"description": "Unknown workflow", "agents": [], "estimated_time": "Unknown"})