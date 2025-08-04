"""Client Health Agent for relationship monitoring and health scoring."""

import logging
from datetime import date, datetime, timedelta
from typing import Dict, Any, List, Optional, Tuple
from pydantic import BaseModel, Field

from .base import BaseAgent, AgentConfig, AgentError, ErrorSeverity
from ..models.core import Client, Invoice, EmailInsight, InvoiceStatus


class ClientHealthScore(BaseModel):
    """Client health score breakdown."""
    
    client_id: int
    total_score: float = Field(ge=0, le=100)
    contact_recency_score: float = Field(ge=0, le=40)
    email_sentiment_score: float = Field(ge=0, le=30)
    payment_history_score: float = Field(ge=0, le=30)
    is_at_risk: bool = False
    risk_factors: List[str] = Field(default_factory=list)
    last_updated: datetime = Field(default_factory=datetime.now)


class OutreachRecommendation(BaseModel):
    """Outreach recommendation for at-risk clients."""
    
    client_id: int
    recommendation_type: str
    priority: str  # "high", "medium", "low"
    suggested_action: str
    reason: str
    confidence_score: float = Field(ge=0, le=1)
    created_at: datetime = Field(default_factory=datetime.now)


class ClientHealthAgent(BaseAgent):
    """AI agent for monitoring client health and identifying at-risk accounts."""
    
    def __init__(self, config: AgentConfig, llm_client=None):
        """Initialize the Client Health Agent.
        
        Args:
            config: Agent configuration
            llm_client: LLM client for AI-powered recommendations
        """
        super().__init__(config, llm_client)
        self.at_risk_threshold = 70.0
        self.critical_threshold = 50.0
        
    def get_capabilities(self) -> List[str]:
        """Return list of agent capabilities."""
        return [
            "client_health_scoring",
            "at_risk_identification", 
            "outreach_recommendations",
            "health_trend_analysis",
            "relationship_monitoring"
        ]
    
    def validate_context(self, context: Dict[str, Any]) -> bool:
        """Validate required context data.
        
        Args:
            context: Context to validate
            
        Returns:
            True if context is valid
            
        Raises:
            AgentError: When context validation fails
        """
        required_keys = ["clients", "email_insights", "invoices"]
        missing_keys = [key for key in required_keys if key not in context]
        
        if missing_keys:
            raise AgentError(
                f"Missing required context keys: {missing_keys}",
                ErrorSeverity.HIGH,
                "CONTEXT_VALIDATION_ERROR"
            )
        
        # Validate data types
        if not isinstance(context["clients"], list):
            raise AgentError(
                "Context 'clients' must be a list",
                ErrorSeverity.HIGH,
                "CONTEXT_TYPE_ERROR"
            )
        
        if not isinstance(context["email_insights"], list):
            raise AgentError(
                "Context 'email_insights' must be a list", 
                ErrorSeverity.HIGH,
                "CONTEXT_TYPE_ERROR"
            )
        
        if not isinstance(context["invoices"], list):
            raise AgentError(
                "Context 'invoices' must be a list",
                ErrorSeverity.HIGH,
                "CONTEXT_TYPE_ERROR"
            )
        
        return True
    
    async def execute(self, context: Dict[str, Any]) -> Dict[str, Any]:
        """Execute client health monitoring workflow.
        
        Args:
            context: Execution context with clients, email_insights, and invoices
            
        Returns:
            Dictionary containing health updates, at-risk clients, and recommendations
        """
        self.logger.info("Starting client health analysis")
        
        clients = context["clients"]
        email_insights = context["email_insights"]
        invoices = context["invoices"]
        
        # Calculate health scores for all clients
        health_scores = []
        at_risk_clients = []
        
        for client in clients:
            try:
                health_score = self.calculate_health_score(client, email_insights, invoices)
                health_scores.append(health_score)
                
                # Identify at-risk clients
                if health_score.is_at_risk:
                    at_risk_clients.append(client)
                    
            except Exception as e:
                self.logger.error(f"Error calculating health score for client {client.id}: {str(e)}")
                continue
        
        # Generate outreach recommendations for at-risk clients
        outreach_recommendations = []
        for client in at_risk_clients:
            try:
                recommendations = await self.generate_outreach_recommendations(
                    client, email_insights, invoices
                )
                outreach_recommendations.extend(recommendations)
            except Exception as e:
                self.logger.error(f"Error generating recommendations for client {client.id}: {str(e)}")
                continue
        
        # Prepare results
        results = {
            "health_updates": [score.dict() for score in health_scores],
            "at_risk_clients": [
                {
                    "client_id": client.id,
                    "client_name": client.name,
                    "health_score": next(
                        (s.total_score for s in health_scores if s.client_id == client.id), 
                        0
                    ),
                    "risk_factors": next(
                        (s.risk_factors for s in health_scores if s.client_id == client.id),
                        []
                    )
                }
                for client in at_risk_clients
            ],
            "outreach_recommendations": [rec.dict() for rec in outreach_recommendations],
            "summary": {
                "total_clients": len(clients),
                "at_risk_count": len(at_risk_clients),
                "critical_count": len([s for s in health_scores if s.total_score < self.critical_threshold]),
                "average_health_score": sum(s.total_score for s in health_scores) / len(health_scores) if health_scores else 0
            }
        }
        
        self.logger.info(
            f"Health analysis complete: {len(at_risk_clients)} at-risk clients identified"
        )
        
        return results
    
    def calculate_health_score(
        self, 
        client: Client, 
        email_insights: List[EmailInsight], 
        invoices: List[Invoice]
    ) -> ClientHealthScore:
        """Calculate comprehensive client health score.
        
        Scoring Algorithm:
        - Contact recency: 40 points max
        - Email sentiment: 30 points max  
        - Payment history: 30 points max
        
        Args:
            client: Client to score
            email_insights: Email insights for the client
            invoices: Invoices for the client
            
        Returns:
            ClientHealthScore with detailed breakdown
        """
        # Initialize scores
        contact_score = 40.0
        sentiment_score = 30.0
        payment_score = 30.0
        risk_factors = []
        
        # 1. Contact Recency Scoring (40 points max)
        contact_score, contact_risks = self._calculate_contact_recency_score(client)
        risk_factors.extend(contact_risks)
        
        # 2. Email Sentiment Scoring (30 points max)
        client_insights = [i for i in email_insights if i.client_id == client.id]
        sentiment_score, sentiment_risks = self._calculate_sentiment_score(client_insights)
        risk_factors.extend(sentiment_risks)
        
        # 3. Payment History Scoring (30 points max)
        client_invoices = [i for i in invoices if i.client_id == client.id]
        payment_score, payment_risks = self._calculate_payment_history_score(client_invoices)
        risk_factors.extend(payment_risks)
        
        # Calculate total score
        total_score = contact_score + sentiment_score + payment_score
        total_score = max(0.0, min(100.0, total_score))  # Clamp to 0-100
        
        # Determine if at-risk
        is_at_risk = total_score < self.at_risk_threshold
        
        return ClientHealthScore(
            client_id=client.id,
            total_score=round(total_score, 2),
            contact_recency_score=round(contact_score, 2),
            email_sentiment_score=round(sentiment_score, 2),
            payment_history_score=round(payment_score, 2),
            is_at_risk=is_at_risk,
            risk_factors=risk_factors
        )
    
    def _calculate_contact_recency_score(self, client: Client) -> Tuple[float, List[str]]:
        """Calculate contact recency score (0-40 points).
        
        Args:
            client: Client to score
            
        Returns:
            Tuple of (score, risk_factors)
        """
        score = 40.0
        risk_factors = []
        
        if not client.last_contact:
            score = 0.0
            risk_factors.append("No contact history recorded")
            return score, risk_factors
        
        days_since_contact = (date.today() - client.last_contact).days
        
        if days_since_contact > 60:
            score = 0.0
            risk_factors.append(f"No contact for {days_since_contact} days (>60 days)")
        elif days_since_contact > 30:
            score = 10.0
            risk_factors.append(f"Limited contact: {days_since_contact} days since last contact")
        elif days_since_contact > 14:
            score = 25.0
            risk_factors.append(f"Infrequent contact: {days_since_contact} days since last contact")
        elif days_since_contact > 7:
            score = 35.0
        # else: score remains 40.0 (recent contact)
        
        return score, risk_factors
    
    def _calculate_sentiment_score(self, email_insights: List[EmailInsight]) -> Tuple[float, List[str]]:
        """Calculate email sentiment score (0-30 points).
        
        Args:
            email_insights: Email insights for the client
            
        Returns:
            Tuple of (score, risk_factors)
        """
        score = 30.0
        risk_factors = []
        
        if not email_insights:
            score = 15.0  # Neutral score for no data
            return score, risk_factors
        
        # Focus on recent insights (last 30 days)
        recent_cutoff = datetime.now() - timedelta(days=30)
        recent_insights = [
            i for i in email_insights 
            if i.processed_at >= recent_cutoff
        ]
        
        if not recent_insights:
            # Use older insights but with reduced weight
            recent_insights = email_insights[-5:]  # Last 5 insights
            score = 20.0  # Reduced baseline for old data
        
        # Calculate average sentiment
        avg_sentiment = sum(i.sentiment_score for i in recent_insights) / len(recent_insights)
        
        # Score based on sentiment
        if avg_sentiment < -0.5:
            score = 0.0
            risk_factors.append(f"Very negative email sentiment: {avg_sentiment:.2f}")
        elif avg_sentiment < -0.3:
            score = 5.0
            risk_factors.append(f"Negative email sentiment: {avg_sentiment:.2f}")
        elif avg_sentiment < -0.1:
            score = 15.0
            risk_factors.append(f"Slightly negative email sentiment: {avg_sentiment:.2f}")
        elif avg_sentiment < 0.1:
            score = 25.0  # Neutral
        # else: score remains 30.0 (positive sentiment)
        
        # Check for declining sentiment trend
        if len(recent_insights) >= 3:
            recent_trend = recent_insights[-3:]
            if all(
                recent_trend[i].sentiment_score < recent_trend[i-1].sentiment_score 
                for i in range(1, len(recent_trend))
            ):
                risk_factors.append("Declining sentiment trend in recent communications")
                score *= 0.8  # Reduce score by 20%
        
        return score, risk_factors
    
    def _calculate_payment_history_score(self, invoices: List[Invoice]) -> Tuple[float, List[str]]:
        """Calculate payment history score (0-30 points).
        
        Args:
            invoices: Invoices for the client
            
        Returns:
            Tuple of (score, risk_factors)
        """
        score = 30.0
        risk_factors = []
        
        if not invoices:
            score = 20.0  # Neutral score for new clients
            return score, risk_factors
        
        # Calculate payment metrics
        total_invoices = len(invoices)
        overdue_invoices = [i for i in invoices if i.status == InvoiceStatus.OVERDUE]
        paid_invoices = [i for i in invoices if i.status == InvoiceStatus.PAID]
        
        overdue_count = len(overdue_invoices)
        overdue_ratio = overdue_count / total_invoices if total_invoices > 0 else 0
        
        # Score based on overdue ratio
        if overdue_ratio > 0.5:
            score = 0.0
            risk_factors.append(f"High overdue ratio: {overdue_ratio:.1%} ({overdue_count}/{total_invoices})")
        elif overdue_ratio > 0.3:
            score = 5.0
            risk_factors.append(f"Concerning overdue ratio: {overdue_ratio:.1%}")
        elif overdue_ratio > 0.1:
            score = 15.0
            risk_factors.append(f"Some overdue invoices: {overdue_ratio:.1%}")
        elif overdue_ratio > 0:
            score = 25.0
        # else: score remains 30.0 (no overdue invoices)
        
        # Check for severely overdue invoices
        severely_overdue = [i for i in overdue_invoices if i.days_overdue > 30]
        if severely_overdue:
            risk_factors.append(f"{len(severely_overdue)} invoices overdue >30 days")
            score *= 0.7  # Reduce score by 30%
        
        # Check payment timing for paid invoices
        if paid_invoices:
            late_payments = []
            for invoice in paid_invoices:
                if invoice.paid_date and invoice.paid_date > invoice.due_date:
                    days_late = (invoice.paid_date - invoice.due_date).days
                    if days_late > 7:
                        late_payments.append(days_late)
            
            if late_payments:
                avg_late_days = sum(late_payments) / len(late_payments)
                if avg_late_days > 14:
                    risk_factors.append(f"History of late payments (avg {avg_late_days:.1f} days late)")
                    score *= 0.9  # Reduce score by 10%
        
        return max(0.0, score), risk_factors
    
    async def generate_outreach_recommendations(
        self,
        client: Client,
        email_insights: List[EmailInsight],
        invoices: List[Invoice]
    ) -> List[OutreachRecommendation]:
        """Generate outreach recommendations for at-risk clients.
        
        Args:
            client: At-risk client
            email_insights: Email insights for the client
            invoices: Invoices for the client
            
        Returns:
            List of outreach recommendations
        """
        recommendations = []
        
        # Get client's health score details
        health_score = self.calculate_health_score(client, email_insights, invoices)
        
        # Generate recommendations based on risk factors
        for risk_factor in health_score.risk_factors:
            if "contact" in risk_factor.lower():
                recommendations.append(OutreachRecommendation(
                    client_id=client.id,
                    recommendation_type="contact_outreach",
                    priority="high" if health_score.total_score < self.critical_threshold else "medium",
                    suggested_action="Schedule a check-in call or send a friendly email to reconnect",
                    reason=risk_factor,
                    confidence_score=0.9
                ))
            
            elif "sentiment" in risk_factor.lower() and "negative" in risk_factor.lower():
                recommendations.append(OutreachRecommendation(
                    client_id=client.id,
                    recommendation_type="relationship_repair",
                    priority="high",
                    suggested_action="Address concerns proactively with a personal call or meeting",
                    reason=risk_factor,
                    confidence_score=0.85
                ))
            
            elif "overdue" in risk_factor.lower():
                recommendations.append(OutreachRecommendation(
                    client_id=client.id,
                    recommendation_type="payment_follow_up",
                    priority="high",
                    suggested_action="Follow up on overdue invoices and discuss payment terms",
                    reason=risk_factor,
                    confidence_score=0.95
                ))
        
        # If no specific recommendations, provide general outreach
        if not recommendations:
            recommendations.append(OutreachRecommendation(
                client_id=client.id,
                recommendation_type="general_outreach",
                priority="medium",
                suggested_action="Reach out to strengthen the relationship and gather feedback",
                reason=f"Client health score below threshold ({health_score.total_score:.1f})",
                confidence_score=0.7
            ))
        
        # Use LLM for enhanced recommendations if available
        if self.llm and len(recommendations) > 0:
            try:
                enhanced_recommendations = await self._enhance_recommendations_with_llm(
                    client, health_score, recommendations
                )
                return enhanced_recommendations
            except Exception as e:
                self.logger.warning(f"LLM enhancement failed, using rule-based recommendations: {str(e)}")
        
        return recommendations
    
    async def _enhance_recommendations_with_llm(
        self,
        client: Client,
        health_score: ClientHealthScore,
        base_recommendations: List[OutreachRecommendation]
    ) -> List[OutreachRecommendation]:
        """Enhance recommendations using LLM for more personalized suggestions.
        
        Args:
            client: Client information
            health_score: Calculated health score
            base_recommendations: Rule-based recommendations
            
        Returns:
            Enhanced recommendations
        """
        try:
            # Prepare context for LLM
            context = {
                "client_name": client.name,
                "health_score": health_score.total_score,
                "risk_factors": health_score.risk_factors,
                "total_revenue": client.total_revenue,
                "last_contact": client.last_contact.isoformat() if client.last_contact else None
            }
            
            prompt = f"""
            As a client relationship expert, provide personalized outreach recommendations for this at-risk client:
            
            Client: {context['client_name']}
            Health Score: {context['health_score']}/100
            Total Revenue: ${context['total_revenue']:,.2f}
            Last Contact: {context['last_contact'] or 'Unknown'}
            Risk Factors: {', '.join(context['risk_factors'])}
            
            Current recommendations:
            {chr(10).join(f"- {rec.suggested_action}" for rec in base_recommendations)}
            
            Please provide 1-2 specific, actionable recommendations that are:
            1. Personalized to this client's situation
            2. Focused on rebuilding the relationship
            3. Appropriate for the risk level
            
            Format as JSON with fields: action, priority (high/medium/low), reason
            """
            
            # Make LLM call (implementation depends on LLM client)
            if hasattr(self.llm, 'generate_response'):
                response = await self.llm.generate_response(prompt)
                # Parse and integrate LLM recommendations
                # This is a placeholder - actual implementation would parse JSON response
                pass
            
        except Exception as e:
            self.logger.error(f"LLM enhancement failed: {str(e)}")
        
        # Return original recommendations if LLM fails
        return base_recommendations