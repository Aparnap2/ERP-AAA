"""Revenue Intelligence Agent for invoice analysis and cash flow forecasting."""

import json
from datetime import date, datetime, timedelta
from typing import Dict, Any, List, Optional, Tuple
from pydantic import BaseModel, Field

from .base import BaseAgent, AgentConfig, AgentError, ErrorSeverity
from ..models.core import Invoice, Client, InvoiceStatus


class PaymentPrediction(BaseModel):
    """Payment prediction model."""
    
    invoice_id: int
    predicted_payment_date: date
    confidence_score: float = Field(ge=0, le=1)
    days_delay_predicted: int
    historical_pattern: str
    
    class Config:
        json_encoders = {
            date: lambda v: v.isoformat()
        }


class FollowUpAction(BaseModel):
    """Follow-up action recommendation."""
    
    invoice_id: int
    client_id: int
    action_type: str  # "gentle", "formal", "urgent"
    days_overdue: int
    recommended_message: str
    priority_level: int = Field(ge=1, le=5)
    
    class Config:
        validate_assignment = True


class CashFlowForecast(BaseModel):
    """Cash flow forecast model."""
    
    forecast_date: date
    expected_inflow: float = Field(ge=0)
    overdue_amount: float = Field(ge=0)
    predicted_collections: float = Field(ge=0)
    confidence_level: str  # "high", "medium", "low"
    
    class Config:
        json_encoders = {
            date: lambda v: v.isoformat()
        }


class RevenueAnalysis(BaseModel):
    """Complete revenue analysis results."""
    
    total_outstanding: float = Field(ge=0)
    total_overdue: float = Field(ge=0)
    overdue_count: int = Field(ge=0)
    average_days_overdue: float = Field(ge=0)
    payment_predictions: List[PaymentPrediction] = Field(default_factory=list)
    follow_up_actions: List[FollowUpAction] = Field(default_factory=list)
    cash_flow_forecast: List[CashFlowForecast] = Field(default_factory=list)
    at_risk_revenue: float = Field(ge=0)
    
    class Config:
        validate_assignment = True


class RevenueIntelligenceAgent(BaseAgent):
    """AI agent for revenue intelligence and invoice analysis."""
    
    def __init__(self, config: AgentConfig, llm_client=None):
        """Initialize the Revenue Intelligence Agent."""
        super().__init__(config, llm_client)
        
        # Agent-specific configuration
        self.follow_up_rules = {
            7: {"type": "gentle", "priority": 2},
            14: {"type": "formal", "priority": 3},
            30: {"type": "urgent", "priority": 5}
        }
        
        # Historical payment patterns cache
        self._payment_patterns_cache = {}
    
    def get_capabilities(self) -> List[str]:
        """Return list of agent capabilities."""
        return [
            "overdue_invoice_detection",
            "payment_prediction",
            "follow_up_action_generation",
            "cash_flow_forecasting",
            "revenue_risk_analysis"
        ]
    
    def validate_context(self, context: Dict[str, Any]) -> bool:
        """Validate required context data."""
        required_keys = ["invoices", "clients", "current_date"]
        
        for key in required_keys:
            if key not in context:
                raise AgentError(
                    f"Missing required context key: {key}",
                    ErrorSeverity.HIGH,
                    "CONTEXT_VALIDATION_ERROR"
                )
        
        # Validate data types
        if not isinstance(context["invoices"], list):
            raise AgentError(
                "Context 'invoices' must be a list",
                ErrorSeverity.HIGH,
                "CONTEXT_TYPE_ERROR"
            )
        
        if not isinstance(context["clients"], list):
            raise AgentError(
                "Context 'clients' must be a list",
                ErrorSeverity.HIGH,
                "CONTEXT_TYPE_ERROR"
            )
        
        return True
    
    async def execute(self, context: Dict[str, Any]) -> Dict[str, Any]:
        """Execute revenue intelligence analysis."""
        self.logger.info("Starting revenue intelligence analysis")
        
        try:
            # Extract context data
            invoices = [Invoice(**inv) if isinstance(inv, dict) else inv 
                       for inv in context["invoices"]]
            clients = [Client(**cli) if isinstance(cli, dict) else cli 
                      for cli in context["clients"]]
            current_date = context.get("current_date", date.today())
            
            if isinstance(current_date, str):
                current_date = datetime.fromisoformat(current_date).date()
            
            # Create client lookup
            client_lookup = {client.id: client for client in clients}
            
            # Perform analysis
            analysis = await self._perform_revenue_analysis(
                invoices, client_lookup, current_date
            )
            
            self.logger.info(
                f"Revenue analysis completed: {analysis.overdue_count} overdue invoices, "
                f"${analysis.total_overdue:.2f} overdue amount"
            )
            
            return {
                "analysis": analysis.dict(),
                "summary": {
                    "total_outstanding": analysis.total_outstanding,
                    "total_overdue": analysis.total_overdue,
                    "overdue_count": analysis.overdue_count,
                    "follow_up_actions_count": len(analysis.follow_up_actions),
                    "at_risk_revenue": analysis.at_risk_revenue
                },
                "recommendations": await self._generate_ai_recommendations(analysis)
            }
            
        except Exception as e:
            self.logger.error(f"Revenue analysis failed: {str(e)}")
            raise AgentError(
                f"Revenue analysis execution failed: {str(e)}",
                ErrorSeverity.HIGH,
                "EXECUTION_ERROR"
            )
    
    async def _perform_revenue_analysis(
        self, 
        invoices: List[Invoice], 
        client_lookup: Dict[int, Client],
        current_date: date
    ) -> RevenueAnalysis:
        """Perform comprehensive revenue analysis."""
        
        # Filter unpaid invoices
        unpaid_invoices = [inv for inv in invoices if inv.status != InvoiceStatus.PAID]
        overdue_invoices = [inv for inv in unpaid_invoices if inv.due_date < current_date]
        
        # Calculate basic metrics
        total_outstanding = sum(inv.amount for inv in unpaid_invoices)
        total_overdue = sum(inv.amount for inv in overdue_invoices)
        overdue_count = len(overdue_invoices)
        
        average_days_overdue = 0
        if overdue_invoices:
            total_days = sum((current_date - inv.due_date).days for inv in overdue_invoices)
            average_days_overdue = total_days / len(overdue_invoices)
        
        # Generate payment predictions
        payment_predictions = await self._generate_payment_predictions(
            unpaid_invoices, client_lookup, current_date
        )
        
        # Generate follow-up actions
        follow_up_actions = self._generate_follow_up_actions(
            overdue_invoices, client_lookup, current_date
        )
        
        # Generate cash flow forecast
        cash_flow_forecast = self._generate_cash_flow_forecast(
            unpaid_invoices, payment_predictions, current_date
        )
        
        # Calculate at-risk revenue
        at_risk_revenue = self._calculate_at_risk_revenue(
            unpaid_invoices, client_lookup
        )
        
        return RevenueAnalysis(
            total_outstanding=total_outstanding,
            total_overdue=total_overdue,
            overdue_count=overdue_count,
            average_days_overdue=average_days_overdue,
            payment_predictions=payment_predictions,
            follow_up_actions=follow_up_actions,
            cash_flow_forecast=cash_flow_forecast,
            at_risk_revenue=at_risk_revenue
        )
    
    async def _generate_payment_predictions(
        self,
        invoices: List[Invoice],
        client_lookup: Dict[int, Client],
        current_date: date
    ) -> List[PaymentPrediction]:
        """Generate payment predictions using historical patterns and AI."""
        predictions = []
        
        for invoice in invoices:
            client = client_lookup.get(invoice.client_id)
            if not client:
                continue
            
            # Calculate historical payment pattern
            pattern_info = await self._analyze_client_payment_pattern(
                client, invoice, current_date
            )
            
            # Predict payment date
            predicted_date, confidence, days_delay = self._predict_payment_date(
                invoice, client, pattern_info, current_date
            )
            
            predictions.append(PaymentPrediction(
                invoice_id=invoice.id,
                predicted_payment_date=predicted_date,
                confidence_score=confidence,
                days_delay_predicted=days_delay,
                historical_pattern=pattern_info["pattern_type"]
            ))
        
        return predictions
    
    async def _analyze_client_payment_pattern(
        self,
        client: Client,
        invoice: Invoice,
        current_date: date
    ) -> Dict[str, Any]:
        """Analyze client's historical payment patterns."""
        
        # Check cache first
        cache_key = f"client_{client.id}"
        if cache_key in self._payment_patterns_cache:
            return self._payment_patterns_cache[cache_key]
        
        # For MVP, use simplified pattern analysis
        # In production, this would analyze historical invoice data
        
        # Base pattern on client health score and revenue
        if client.health_score >= 80:
            pattern_type = "reliable"
            avg_delay_days = 2
            payment_reliability = 0.9
        elif client.health_score >= 60:
            pattern_type = "moderate"
            avg_delay_days = 7
            payment_reliability = 0.7
        else:
            pattern_type = "risky"
            avg_delay_days = 15
            payment_reliability = 0.5
        
        # Adjust based on client revenue (higher value clients tend to pay faster)
        if client.total_revenue > 10000:
            avg_delay_days = max(0, avg_delay_days - 3)
            payment_reliability = min(1.0, payment_reliability + 0.1)
        
        pattern_info = {
            "pattern_type": pattern_type,
            "avg_delay_days": avg_delay_days,
            "payment_reliability": payment_reliability,
            "sample_size": 1  # Simplified for MVP
        }
        
        # Cache the result
        self._payment_patterns_cache[cache_key] = pattern_info
        
        return pattern_info
    
    def _predict_payment_date(
        self,
        invoice: Invoice,
        client: Client,
        pattern_info: Dict[str, Any],
        current_date: date
    ) -> Tuple[date, float, int]:
        """Predict payment date for an invoice."""
        
        # Base prediction on due date + historical delay
        base_delay = pattern_info["avg_delay_days"]
        
        # Adjust for invoice age if overdue
        if invoice.due_date < current_date:
            days_overdue = (current_date - invoice.due_date).days
            # Longer overdue invoices tend to take longer to collect
            additional_delay = min(days_overdue * 0.5, 30)
            base_delay += additional_delay
        
        # Adjust for invoice amount (larger invoices may take longer)
        if invoice.amount > 5000:
            base_delay += 3
        elif invoice.amount > 10000:
            base_delay += 7
        
        predicted_date = invoice.due_date + timedelta(days=int(base_delay))
        
        # Ensure prediction is not in the past
        if predicted_date < current_date:
            predicted_date = current_date + timedelta(days=1)
        
        # Calculate confidence based on pattern reliability and other factors
        confidence = pattern_info["payment_reliability"]
        
        # Reduce confidence for overdue invoices
        if invoice.due_date < current_date:
            days_overdue = (current_date - invoice.due_date).days
            confidence_reduction = min(days_overdue * 0.02, 0.4)
            confidence = max(0.1, confidence - confidence_reduction)
        
        days_delay = (predicted_date - invoice.due_date).days
        
        return predicted_date, confidence, days_delay
    
    def _generate_follow_up_actions(
        self,
        overdue_invoices: List[Invoice],
        client_lookup: Dict[int, Client],
        current_date: date
    ) -> List[FollowUpAction]:
        """Generate follow-up actions for overdue invoices."""
        actions = []
        
        for invoice in overdue_invoices:
            client = client_lookup.get(invoice.client_id)
            if not client:
                continue
            
            days_overdue = (current_date - invoice.due_date).days
            
            # Determine action type based on days overdue
            action_type = "gentle"
            priority = 2
            
            if days_overdue >= 30:
                action_type = "urgent"
                priority = 5
            elif days_overdue >= 14:
                action_type = "formal"
                priority = 3
            elif days_overdue >= 7:
                action_type = "gentle"
                priority = 2
            else:
                continue  # Too early for follow-up
            
            # Generate message based on action type
            message = self._generate_follow_up_message(
                invoice, client, action_type, days_overdue
            )
            
            actions.append(FollowUpAction(
                invoice_id=invoice.id,
                client_id=client.id,
                action_type=action_type,
                days_overdue=days_overdue,
                recommended_message=message,
                priority_level=priority
            ))
        
        return actions
    
    def _generate_follow_up_message(
        self,
        invoice: Invoice,
        client: Client,
        action_type: str,
        days_overdue: int
    ) -> str:
        """Generate follow-up message based on action type."""
        
        if action_type == "gentle":
            return (
                f"Hi {client.name}, I hope you're doing well! I wanted to follow up on "
                f"invoice #{invoice.id} for ${invoice.amount:.2f} that was due on "
                f"{invoice.due_date.strftime('%B %d, %Y')}. If you've already sent payment, "
                f"please disregard this message. Otherwise, I'd appreciate if you could "
                f"let me know when we can expect payment. Thanks!"
            )
        
        elif action_type == "formal":
            return (
                f"Dear {client.name}, This is a formal reminder that invoice #{invoice.id} "
                f"for ${invoice.amount:.2f} is now {days_overdue} days overdue. The original "
                f"due date was {invoice.due_date.strftime('%B %d, %Y')}. Please arrange "
                f"payment at your earliest convenience. If there are any issues with this "
                f"invoice, please contact me immediately to discuss."
            )
        
        else:  # urgent
            return (
                f"URGENT: {client.name}, Invoice #{invoice.id} for ${invoice.amount:.2f} "
                f"is now {days_overdue} days overdue. This significantly impacts our cash "
                f"flow and business operations. Please arrange immediate payment or contact "
                f"me today to discuss payment arrangements. Continued delays may affect "
                f"our business relationship and future service terms."
            )
    
    def _generate_cash_flow_forecast(
        self,
        invoices: List[Invoice],
        predictions: List[PaymentPrediction],
        current_date: date
    ) -> List[CashFlowForecast]:
        """Generate 30-day cash flow forecast."""
        
        # Create prediction lookup
        prediction_lookup = {p.invoice_id: p for p in predictions}
        
        # Generate daily forecasts for next 30 days
        forecasts = []
        
        for days_ahead in range(0, 31):
            forecast_date = current_date + timedelta(days=days_ahead)
            
            # Calculate expected inflow for this date
            expected_inflow = 0
            predicted_collections = 0
            confidence_scores = []
            
            for invoice in invoices:
                prediction = prediction_lookup.get(invoice.id)
                if prediction and prediction.predicted_payment_date == forecast_date:
                    expected_inflow += invoice.amount
                    predicted_collections += invoice.amount
                    confidence_scores.append(prediction.confidence_score)
            
            # Calculate overdue amount as of this date
            overdue_amount = sum(
                inv.amount for inv in invoices 
                if inv.due_date < forecast_date and inv.status != InvoiceStatus.PAID
            )
            
            # Determine confidence level
            if confidence_scores:
                avg_confidence = sum(confidence_scores) / len(confidence_scores)
                if avg_confidence >= 0.8:
                    confidence_level = "high"
                elif avg_confidence >= 0.6:
                    confidence_level = "medium"
                else:
                    confidence_level = "low"
            else:
                confidence_level = "high" if expected_inflow == 0 else "medium"
            
            forecasts.append(CashFlowForecast(
                forecast_date=forecast_date,
                expected_inflow=expected_inflow,
                overdue_amount=overdue_amount,
                predicted_collections=predicted_collections,
                confidence_level=confidence_level
            ))
        
        return forecasts
    
    def _calculate_at_risk_revenue(
        self,
        invoices: List[Invoice],
        client_lookup: Dict[int, Client]
    ) -> float:
        """Calculate revenue at risk based on client health scores."""
        
        at_risk_amount = 0
        
        for invoice in invoices:
            client = client_lookup.get(invoice.client_id)
            if client and client.health_score < 70:
                # Consider revenue at risk if client health is poor
                risk_factor = (70 - client.health_score) / 70
                at_risk_amount += invoice.amount * risk_factor
        
        return at_risk_amount
    
    async def _generate_ai_recommendations(
        self, 
        analysis: RevenueAnalysis
    ) -> List[str]:
        """Generate AI-powered recommendations based on analysis."""
        
        recommendations = []
        
        # Basic rule-based recommendations for MVP
        if analysis.total_overdue > 0:
            recommendations.append(
                f"You have ${analysis.total_overdue:.2f} in overdue invoices. "
                f"Consider implementing automated follow-up sequences."
            )
        
        if analysis.overdue_count > 5:
            recommendations.append(
                "High number of overdue invoices detected. Review your payment terms "
                "and consider requiring deposits for new projects."
            )
        
        if analysis.at_risk_revenue > analysis.total_outstanding * 0.3:
            recommendations.append(
                "Significant revenue at risk due to poor client health scores. "
                "Focus on improving client relationships and communication."
            )
        
        if analysis.average_days_overdue > 14:
            recommendations.append(
                "Average payment delay is concerning. Consider offering early payment "
                "discounts or implementing stricter payment terms."
            )
        
        # AI-enhanced recommendations (if LLM is available)
        if self.llm:
            try:
                ai_recommendations = await self._get_ai_recommendations(analysis)
                recommendations.extend(ai_recommendations)
            except Exception as e:
                self.logger.warning(f"AI recommendations failed: {str(e)}")
        
        return recommendations
    
    async def _get_ai_recommendations(
        self, 
        analysis: RevenueAnalysis
    ) -> List[str]:
        """Get AI-powered recommendations using LLM."""
        
        prompt = f"""
        Analyze this revenue intelligence data and provide 3-5 specific, actionable recommendations:
        
        Total Outstanding: ${analysis.total_outstanding:.2f}
        Total Overdue: ${analysis.total_overdue:.2f}
        Overdue Count: {analysis.overdue_count}
        Average Days Overdue: {analysis.average_days_overdue:.1f}
        At Risk Revenue: ${analysis.at_risk_revenue:.2f}
        Follow-up Actions Needed: {len(analysis.follow_up_actions)}
        
        Focus on practical steps to improve cash flow and reduce payment delays.
        Keep recommendations concise and specific.
        """
        
        try:
            response = await self.llm.generate(
                prompt=prompt,
                temperature=0.3,
                max_tokens=500
            )
            
            # Parse recommendations from response
            recommendations = []
            for line in response.content.split('\n'):
                line = line.strip()
                if line and (line.startswith('-') or line.startswith('•') or line[0].isdigit()):
                    # Clean up the line
                    clean_line = line.lstrip('-•0123456789. ').strip()
                    if clean_line:
                        recommendations.append(clean_line)
            
            return recommendations[:5]  # Limit to 5 recommendations
            
        except Exception as e:
            self.logger.error(f"AI recommendation generation failed: {str(e)}")
            return []