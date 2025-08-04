"""LangGraph workflow nodes for AI ERP agents."""

import logging
from datetime import datetime, date
from typing import Dict, Any, List
from ..models.core import Invoice, Client, Task, InvoiceStatus
from .state import WorkflowState

logger = logging.getLogger(__name__)


class RevenueIntelligenceNode:
    """Revenue Intelligence workflow node."""
    
    def __init__(self, llm_client=None):
        self.llm_client = llm_client
        self.logger = logging.getLogger("ai_erp.workflows.revenue")
    
    def __call__(self, state: WorkflowState) -> WorkflowState:
        """Execute revenue intelligence analysis."""
        start_time = datetime.now()
        self.logger.info(f"Executing Revenue Intelligence for workflow {state['workflow_id']}")
        
        try:
            # Analyze invoices
            invoices = state["invoices"]
            clients = state["clients"]
            
            # Calculate overdue invoices
            overdue_invoices = []
            total_overdue = 0.0
            
            for invoice in invoices:
                if invoice.get("status") == "overdue":
                    overdue_invoices.append(invoice)
                    total_overdue += invoice.get("amount", 0)
            
            # Generate follow-up actions
            follow_up_actions = []
            for invoice in overdue_invoices:
                days_overdue = self._calculate_days_overdue(invoice)
                action_type = self._determine_action_type(days_overdue)
                
                follow_up_actions.append({
                    "invoice_id": invoice["id"],
                    "client_id": invoice["client_id"],
                    "action_type": action_type,
                    "days_overdue": days_overdue,
                    "amount": invoice["amount"],
                    "priority": "high" if days_overdue > 30 else "medium" if days_overdue > 14 else "low"
                })
            
            # Cash flow forecast (simplified)
            cash_flow_forecast = self._generate_cash_flow_forecast(invoices)
            
            # Payment predictions
            payment_predictions = self._predict_payments(invoices, clients)
            
            execution_time = int((datetime.now() - start_time).total_seconds() * 1000)
            
            # Update state
            state["revenue_intelligence"] = {
                "total_outstanding": sum(inv.get("amount", 0) for inv in invoices if inv.get("status") != "paid"),
                "total_overdue": total_overdue,
                "overdue_count": len(overdue_invoices),
                "follow_up_actions": follow_up_actions,
                "cash_flow_forecast": cash_flow_forecast,
                "payment_predictions": payment_predictions,
                "execution_time_ms": execution_time,
                "status": "success"
            }
            
            self.logger.info(f"Revenue Intelligence completed in {execution_time}ms")
            
        except Exception as e:
            self.logger.error(f"Revenue Intelligence failed: {str(e)}")
            state["errors"].append(f"Revenue Intelligence: {str(e)}")
            state["revenue_intelligence"] = {
                "status": "error",
                "error": str(e),
                "execution_time_ms": int((datetime.now() - start_time).total_seconds() * 1000)
            }
        
        return state
    
    def _calculate_days_overdue(self, invoice: Dict[str, Any]) -> int:
        """Calculate days overdue for an invoice."""
        try:
            due_date = datetime.strptime(invoice["due_date"], "%Y-%m-%d").date()
            return (date.today() - due_date).days
        except:
            return 0
    
    def _determine_action_type(self, days_overdue: int) -> str:
        """Determine follow-up action type based on days overdue."""
        if days_overdue >= 30:
            return "urgent"
        elif days_overdue >= 14:
            return "formal"
        else:
            return "gentle"
    
    def _generate_cash_flow_forecast(self, invoices: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Generate 30-day cash flow forecast."""
        forecast = []
        for i in range(30):
            forecast_date = date.today().replace(day=1) if i == 0 else date.today()
            expected_inflow = sum(
                inv.get("amount", 0) for inv in invoices 
                if inv.get("status") in ["sent", "overdue"]
            ) / 30  # Simplified daily average
            
            forecast.append({
                "date": forecast_date.isoformat(),
                "expected_inflow": round(expected_inflow, 2),
                "confidence": 0.7
            })
        
        return forecast[:7]  # Return first week for brevity
    
    def _predict_payments(self, invoices: List[Dict[str, Any]], clients: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Predict payment dates based on client health."""
        predictions = []
        client_map = {c["id"]: c for c in clients}
        
        for invoice in invoices:
            if invoice.get("status") in ["sent", "overdue"]:
                client = client_map.get(invoice["client_id"])
                if client:
                    health_score = client.get("health_score", 50)
                    delay_days = max(0, int((100 - health_score) / 10))  # Higher health = less delay
                    
                    predictions.append({
                        "invoice_id": invoice["id"],
                        "predicted_delay_days": delay_days,
                        "confidence": health_score / 100,
                        "client_health": health_score
                    })
        
        return predictions


class FocusAssistantNode:
    """Focus Assistant workflow node."""
    
    def __init__(self, llm_client=None):
        self.llm_client = llm_client
        self.logger = logging.getLogger("ai_erp.workflows.focus")
    
    def __call__(self, state: WorkflowState) -> WorkflowState:
        """Execute task prioritization and focus planning."""
        start_time = datetime.now()
        self.logger.info(f"Executing Focus Assistant for workflow {state['workflow_id']}")
        
        try:
            tasks = state["tasks"]
            clients = state["clients"]
            
            # Calculate priority scores
            prioritized_tasks = []
            client_map = {c["id"]: c for c in clients}
            
            for task in tasks:
                if task.get("status") != "completed":
                    priority_score = self._calculate_priority_score(task, client_map)
                    
                    prioritized_tasks.append({
                        "id": task["id"],
                        "title": task["title"],
                        "priority_score": priority_score,
                        "client_id": task.get("client_id"),
                        "due_date": task.get("due_date"),
                        "estimated_hours": task.get("estimated_hours", 2)
                    })
            
            # Sort by priority and get top 3
            prioritized_tasks.sort(key=lambda x: x["priority_score"], reverse=True)
            daily_priorities = prioritized_tasks[:3]
            
            # Generate time blocks
            time_blocks = self._generate_time_blocks(daily_priorities)
            
            execution_time = int((datetime.now() - start_time).total_seconds() * 1000)
            
            state["focus_assistant"] = {
                "daily_priorities": daily_priorities,
                "time_blocks": time_blocks,
                "total_tasks_analyzed": len(tasks),
                "high_priority_count": len([t for t in prioritized_tasks if t["priority_score"] > 70]),
                "execution_time_ms": execution_time,
                "status": "success"
            }
            
            self.logger.info(f"Focus Assistant completed in {execution_time}ms")
            
        except Exception as e:
            self.logger.error(f"Focus Assistant failed: {str(e)}")
            state["errors"].append(f"Focus Assistant: {str(e)}")
            state["focus_assistant"] = {
                "status": "error",
                "error": str(e),
                "execution_time_ms": int((datetime.now() - start_time).total_seconds() * 1000)
            }
        
        return state
    
    def _calculate_priority_score(self, task: Dict[str, Any], client_map: Dict[int, Dict[str, Any]]) -> float:
        """Calculate task priority score (0-100)."""
        score = 0.0
        
        # Deadline urgency (0-40 points)
        if task.get("due_date"):
            try:
                due_date = datetime.strptime(task["due_date"], "%Y-%m-%d").date()
                days_until_due = (due_date - date.today()).days
                
                if days_until_due <= 0:
                    score += 40  # Overdue
                elif days_until_due <= 3:
                    score += 35  # Very urgent
                elif days_until_due <= 7:
                    score += 25  # Urgent
                elif days_until_due <= 14:
                    score += 15  # Moderate
                else:
                    score += 5   # Low urgency
            except:
                score += 10  # Default for invalid dates
        
        # Client value (0-30 points)
        client_id = task.get("client_id")
        if client_id and client_id in client_map:
            client = client_map[client_id]
            revenue = client.get("total_revenue", 0)
            
            if revenue > 10000:
                score += 30
            elif revenue > 5000:
                score += 20
            elif revenue > 1000:
                score += 10
            else:
                score += 5
        
        # Client health (0-30 points)
        if client_id and client_id in client_map:
            client = client_map[client_id]
            health_score = client.get("health_score", 100)
            
            if health_score < 50:
                score += 30  # Critical health
            elif health_score < 70:
                score += 20  # At risk
            elif health_score < 85:
                score += 10  # Moderate
            else:
                score += 5   # Healthy
        
        return min(score, 100.0)
    
    def _generate_time_blocks(self, priorities: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Generate time blocking suggestions."""
        blocks = []
        current_hour = 9  # Start at 9 AM
        
        for i, task in enumerate(priorities):
            duration = task.get("estimated_hours", 2)
            end_hour = current_hour + duration
            
            blocks.append({
                "task": task["title"],
                "start_time": f"{current_hour:02d}:00",
                "end_time": f"{int(end_hour):02d}:{int((end_hour % 1) * 60):02d}",
                "duration_hours": duration,
                "priority_rank": i + 1
            })
            
            current_hour = end_hour + 0.5  # 30-minute break
        
        return blocks


class ClientHealthNode:
    """Client Health monitoring workflow node."""
    
    def __init__(self, llm_client=None):
        self.llm_client = llm_client
        self.logger = logging.getLogger("ai_erp.workflows.health")
    
    def __call__(self, state: WorkflowState) -> WorkflowState:
        """Execute client health analysis."""
        start_time = datetime.now()
        self.logger.info(f"Executing Client Health for workflow {state['workflow_id']}")
        
        try:
            clients = state["clients"]
            email_insights = state["email_insights"]
            
            # Create email insights map
            insights_map = {}
            for insight in email_insights:
                client_id = insight["client_id"]
                if client_id not in insights_map:
                    insights_map[client_id] = []
                insights_map[client_id].append(insight)
            
            # Analyze each client
            health_updates = []
            at_risk_clients = []
            
            for client in clients:
                client_id = client["id"]
                current_health = client.get("health_score", 100)
                
                # Recalculate health score
                new_health = self._calculate_health_score(client, insights_map.get(client_id, []))
                
                health_updates.append({
                    "client_id": client_id,
                    "client_name": client["name"],
                    "previous_health": current_health,
                    "new_health": new_health,
                    "change": new_health - current_health
                })
                
                # Check if at risk
                if new_health < 70:
                    risk_factors = self._identify_risk_factors(client, insights_map.get(client_id, []))
                    at_risk_clients.append({
                        "client_id": client_id,
                        "client_name": client["name"],
                        "health_score": new_health,
                        "risk_factors": risk_factors,
                        "recommended_actions": self._generate_outreach_actions(client, risk_factors)
                    })
            
            execution_time = int((datetime.now() - start_time).total_seconds() * 1000)
            
            state["client_health"] = {
                "health_updates": health_updates,
                "at_risk_clients": at_risk_clients,
                "total_clients": len(clients),
                "healthy_clients": len([c for c in health_updates if c["new_health"] > 80]),
                "at_risk_count": len(at_risk_clients),
                "execution_time_ms": execution_time,
                "status": "success"
            }
            
            self.logger.info(f"Client Health completed in {execution_time}ms")
            
        except Exception as e:
            self.logger.error(f"Client Health failed: {str(e)}")
            state["errors"].append(f"Client Health: {str(e)}")
            state["client_health"] = {
                "status": "error",
                "error": str(e),
                "execution_time_ms": int((datetime.now() - start_time).total_seconds() * 1000)
            }
        
        return state
    
    def _calculate_health_score(self, client: Dict[str, Any], insights: List[Dict[str, Any]]) -> float:
        """Calculate client health score (0-100)."""
        score = 100.0
        
        # Contact recency (0-40 point deduction)
        last_contact = client.get("last_contact")
        if last_contact:
            try:
                last_contact_date = datetime.strptime(last_contact, "%Y-%m-%d").date()
                days_since_contact = (date.today() - last_contact_date).days
                
                if days_since_contact > 30:
                    score -= 40
                elif days_since_contact > 14:
                    score -= 20
                elif days_since_contact > 7:
                    score -= 10
            except:
                score -= 20  # Invalid date format
        else:
            score -= 40  # No contact recorded
        
        # Email sentiment (0-30 point deduction)
        if insights:
            avg_sentiment = sum(i.get("sentiment_score", 0) for i in insights) / len(insights)
            if avg_sentiment < -0.5:
                score -= 30
            elif avg_sentiment < -0.2:
                score -= 20
            elif avg_sentiment < 0:
                score -= 10
        
        # Payment history (implied from revenue)
        revenue = client.get("total_revenue", 0)
        if revenue == 0:
            score -= 20  # No revenue history
        
        return max(score, 0.0)
    
    def _identify_risk_factors(self, client: Dict[str, Any], insights: List[Dict[str, Any]]) -> List[str]:
        """Identify risk factors for client."""
        factors = []
        
        # Check contact recency
        last_contact = client.get("last_contact")
        if last_contact:
            try:
                last_contact_date = datetime.strptime(last_contact, "%Y-%m-%d").date()
                days_since_contact = (date.today() - last_contact_date).days
                if days_since_contact > 30:
                    factors.append("No contact for 30+ days")
            except:
                factors.append("Invalid contact date")
        else:
            factors.append("No contact history")
        
        # Check sentiment
        if insights:
            avg_sentiment = sum(i.get("sentiment_score", 0) for i in insights) / len(insights)
            if avg_sentiment < -0.2:
                factors.append("Negative email sentiment")
        
        # Check revenue
        if client.get("total_revenue", 0) == 0:
            factors.append("No revenue history")
        
        return factors
    
    def _generate_outreach_actions(self, client: Dict[str, Any], risk_factors: List[str]) -> List[str]:
        """Generate recommended outreach actions."""
        actions = []
        
        if "No contact for 30+ days" in risk_factors:
            actions.append("Schedule immediate check-in call")
        
        if "Negative email sentiment" in risk_factors:
            actions.append("Send value reminder and satisfaction survey")
        
        if "No revenue history" in risk_factors:
            actions.append("Discuss service engagement opportunities")
        
        if not actions:
            actions.append("Send quarterly relationship review")
        
        return actions


class GrowthSpotterNode:
    """Growth opportunity detection workflow node."""
    
    def __init__(self, llm_client=None):
        self.llm_client = llm_client
        self.logger = logging.getLogger("ai_erp.workflows.growth")
    
    def __call__(self, state: WorkflowState) -> WorkflowState:
        """Execute growth opportunity analysis."""
        start_time = datetime.now()
        self.logger.info(f"Executing Growth Spotter for workflow {state['workflow_id']}")
        
        try:
            clients = state["clients"]
            invoices = state["invoices"]
            
            # Analyze growth opportunities
            upsell_opportunities = []
            expansion_signals = []
            
            for client in clients:
                client_id = client["id"]
                client_invoices = [inv for inv in invoices if inv["client_id"] == client_id]
                
                # Calculate client metrics
                total_revenue = sum(inv.get("amount", 0) for inv in client_invoices)
                health_score = client.get("health_score", 50)
                
                # Identify upsell opportunities
                if total_revenue > 5000 and health_score > 70:
                    confidence = min(0.9, health_score / 100 + 0.2)
                    upsell_potential = total_revenue * 0.3  # 30% increase potential
                    
                    upsell_opportunities.append({
                        "client_id": client_id,
                        "client_name": client["name"],
                        "current_revenue": total_revenue,
                        "upsell_potential": upsell_potential,
                        "confidence": confidence,
                        "health_score": health_score,
                        "signals": self._identify_growth_signals(client, client_invoices)
                    })
                
                # Check for expansion signals
                if len(client_invoices) > 2:  # Has transaction history
                    recent_trend = self._analyze_revenue_trend(client_invoices)
                    if recent_trend > 0.2:  # 20% growth
                        expansion_signals.append({
                            "client_id": client_id,
                            "client_name": client["name"],
                            "growth_rate": recent_trend,
                            "signal_strength": "strong" if recent_trend > 0.5 else "moderate"
                        })
            
            # Calculate total opportunity value
            total_opportunity = sum(opp["upsell_potential"] for opp in upsell_opportunities)
            
            execution_time = int((datetime.now() - start_time).total_seconds() * 1000)
            
            state["growth_spotter"] = {
                "upsell_opportunities": upsell_opportunities,
                "expansion_signals": expansion_signals,
                "total_opportunity_value": total_opportunity,
                "high_confidence_opportunities": len([opp for opp in upsell_opportunities if opp["confidence"] > 0.7]),
                "clients_analyzed": len(clients),
                "execution_time_ms": execution_time,
                "status": "success"
            }
            
            self.logger.info(f"Growth Spotter completed in {execution_time}ms")
            
        except Exception as e:
            self.logger.error(f"Growth Spotter failed: {str(e)}")
            state["errors"].append(f"Growth Spotter: {str(e)}")
            state["growth_spotter"] = {
                "status": "error",
                "error": str(e),
                "execution_time_ms": int((datetime.now() - start_time).total_seconds() * 1000)
            }
        
        return state
    
    def _identify_growth_signals(self, client: Dict[str, Any], invoices: List[Dict[str, Any]]) -> List[str]:
        """Identify growth signals for client."""
        signals = []
        
        # High revenue client
        total_revenue = sum(inv.get("amount", 0) for inv in invoices)
        if total_revenue > 10000:
            signals.append("High-value client")
        
        # Good health score
        if client.get("health_score", 0) > 80:
            signals.append("Excellent relationship health")
        
        # Recent activity
        recent_invoices = [inv for inv in invoices if inv.get("created_date", "2020-01-01") > "2024-01-01"]
        if len(recent_invoices) > 2:
            signals.append("Active engagement")
        
        return signals
    
    def _analyze_revenue_trend(self, invoices: List[Dict[str, Any]]) -> float:
        """Analyze revenue trend for client."""
        if len(invoices) < 2:
            return 0.0
        
        # Sort by date
        sorted_invoices = sorted(invoices, key=lambda x: x.get("created_date", "2020-01-01"))
        
        # Compare first half vs second half
        mid_point = len(sorted_invoices) // 2
        first_half_revenue = sum(inv.get("amount", 0) for inv in sorted_invoices[:mid_point])
        second_half_revenue = sum(inv.get("amount", 0) for inv in sorted_invoices[mid_point:])
        
        if first_half_revenue == 0:
            return 1.0 if second_half_revenue > 0 else 0.0
        
        return (second_half_revenue - first_half_revenue) / first_half_revenue