"""Growth Spotter Agent for opportunity detection and revenue growth analysis."""

import json
from datetime import date, datetime, timedelta
from typing import Dict, Any, List, Optional, Tuple
from pydantic import BaseModel, Field
from statistics import mean, median
from collections import defaultdict

from .base import BaseAgent, AgentConfig, AgentError, ErrorSeverity
from ..models.core import Invoice, Client, Task, EmailInsight, InvoiceStatus


class UpsellOpportunity(BaseModel):
    """Upsell opportunity model."""
    
    client_id: int
    opportunity_type: str  # "volume_increase", "positive_sentiment", "expansion_mention", "similar_client"
    confidence_score: float = Field(ge=0, le=1)
    revenue_potential: float = Field(ge=0)
    recommended_action: str
    supporting_evidence: List[str] = Field(default_factory=list)
    priority_level: int = Field(ge=1, le=5)
    
    class Config:
        validate_assignment = True


class ExpansionSignal(BaseModel):
    """Client expansion signal model."""
    
    client_id: int
    signal_type: str  # "project_volume", "team_growth", "positive_engagement", "payment_improvement"
    strength: float = Field(ge=0, le=1)  # Signal strength
    detected_at: datetime = Field(default_factory=datetime.now)
    description: str
    
    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }


class RevenueProjection(BaseModel):
    """Revenue growth projection model."""
    
    client_id: int
    current_monthly_revenue: float = Field(ge=0)
    projected_monthly_revenue: float = Field(ge=0)
    growth_percentage: float
    confidence_level: str  # "high", "medium", "low"
    projection_period_months: int = Field(ge=1, le=12)
    seasonal_factors: Dict[str, float] = Field(default_factory=dict)
    
    class Config:
        validate_assignment = True


class GrowthAnalysis(BaseModel):
    """Complete growth analysis results."""
    
    total_upsell_opportunities: int = Field(ge=0)
    total_revenue_potential: float = Field(ge=0)
    high_confidence_opportunities: int = Field(ge=0)
    upsell_opportunities: List[UpsellOpportunity] = Field(default_factory=list)
    expansion_signals: List[ExpansionSignal] = Field(default_factory=list)
    revenue_projections: List[RevenueProjection] = Field(default_factory=list)
    seasonal_trends: Dict[str, Any] = Field(default_factory=dict)
    growth_recommendations: List[str] = Field(default_factory=list)
    
    class Config:
        validate_assignment = True


class GrowthSpotterAgent(BaseAgent):
    """AI agent for growth opportunity detection and revenue analysis."""
    
    def __init__(self, config: AgentConfig, llm_client=None):
        """Initialize the Growth Spotter Agent."""
        super().__init__(config, llm_client)
        
        # Agent-specific configuration
        self.opportunity_thresholds = {
            "volume_increase": 0.5,  # 50% increase in project volume
            "sentiment_improvement": 0.3,  # 30 point sentiment improvement
            "revenue_growth": 0.25,  # 25% revenue growth potential
            "engagement_increase": 0.4  # 40% increase in engagement
        }
        
        # Revenue analysis cache
        self._revenue_analysis_cache = {}
        
        # Seasonal patterns (simplified for MVP)
        self.seasonal_multipliers = {
            "Q1": 0.9,  # January-March typically slower
            "Q2": 1.1,  # April-June growth season
            "Q3": 0.95, # July-September summer slowdown
            "Q4": 1.15  # October-December year-end push
        }
    
    def get_capabilities(self) -> List[str]:
        """Return list of agent capabilities."""
        return [
            "upsell_opportunity_identification",
            "expansion_signal_detection",
            "revenue_trend_analysis",
            "seasonal_pattern_detection",
            "growth_projection_modeling",
            "client_comparison_analysis"
        ]
    
    def validate_context(self, context: Dict[str, Any]) -> bool:
        """Validate required context data."""
        required_keys = ["clients", "invoices", "tasks", "email_insights"]
        
        for key in required_keys:
            if key not in context:
                raise AgentError(
                    f"Missing required context key: {key}",
                    ErrorSeverity.HIGH,
                    "CONTEXT_VALIDATION_ERROR"
                )
        
        # Validate data types
        for key in required_keys:
            if not isinstance(context[key], list):
                raise AgentError(
                    f"Context '{key}' must be a list",
                    ErrorSeverity.HIGH,
                    "CONTEXT_TYPE_ERROR"
                )
        
        return True
    
    async def execute(self, context: Dict[str, Any]) -> Dict[str, Any]:
        """Execute growth opportunity analysis."""
        self.logger.info("Starting growth opportunity analysis")
        
        try:
            # Extract and validate context data
            clients = [Client(**cli) if isinstance(cli, dict) else cli 
                      for cli in context["clients"]]
            invoices = [Invoice(**inv) if isinstance(inv, dict) else inv 
                       for inv in context["invoices"]]
            tasks = [Task(**task) if isinstance(task, dict) else task 
                    for task in context["tasks"]]
            email_insights = [EmailInsight(**ei) if isinstance(ei, dict) else ei 
                            for ei in context["email_insights"]]
            
            current_date = context.get("current_date", date.today())
            if isinstance(current_date, str):
                current_date = datetime.fromisoformat(current_date).date()
            
            # Create lookup dictionaries
            client_lookup = {client.id: client for client in clients}
            
            # Perform growth analysis
            analysis = await self._perform_growth_analysis(
                clients, invoices, tasks, email_insights, current_date
            )
            
            self.logger.info(
                f"Growth analysis completed: {analysis.total_upsell_opportunities} opportunities, "
                f"${analysis.total_revenue_potential:.2f} potential revenue"
            )
            
            return {
                "analysis": analysis.dict(),
                "summary": {
                    "total_opportunities": analysis.total_upsell_opportunities,
                    "high_confidence_count": analysis.high_confidence_opportunities,
                    "revenue_potential": analysis.total_revenue_potential,
                    "expansion_signals_count": len(analysis.expansion_signals)
                },
                "recommendations": analysis.growth_recommendations
            }
            
        except Exception as e:
            self.logger.error(f"Growth analysis failed: {str(e)}")
            raise AgentError(
                f"Growth analysis execution failed: {str(e)}",
                ErrorSeverity.HIGH,
                "EXECUTION_ERROR"
            )
    
    async def _perform_growth_analysis(
        self,
        clients: List[Client],
        invoices: List[Invoice],
        tasks: List[Task],
        email_insights: List[EmailInsight],
        current_date: date
    ) -> GrowthAnalysis:
        """Perform comprehensive growth opportunity analysis."""
        
        # Identify upsell opportunities
        upsell_opportunities = await self._identify_upsell_opportunities(
            clients, invoices, tasks, email_insights, current_date
        )
        
        # Detect expansion signals
        expansion_signals = self._detect_expansion_signals(
            clients, invoices, email_insights, current_date
        )
        
        # Generate revenue projections
        revenue_projections = self._generate_revenue_projections(
            clients, invoices, current_date
        )
        
        # Analyze seasonal trends
        seasonal_trends = self._analyze_seasonal_trends(invoices, current_date)
        
        # Generate growth recommendations
        growth_recommendations = await self._generate_growth_recommendations(
            upsell_opportunities, expansion_signals, revenue_projections
        )
        
        # Calculate summary metrics
        total_opportunities = len(upsell_opportunities)
        high_confidence_opportunities = len([
            opp for opp in upsell_opportunities if opp.confidence_score >= 0.7
        ])
        total_revenue_potential = sum(opp.revenue_potential for opp in upsell_opportunities)
        
        return GrowthAnalysis(
            total_upsell_opportunities=total_opportunities,
            total_revenue_potential=total_revenue_potential,
            high_confidence_opportunities=high_confidence_opportunities,
            upsell_opportunities=upsell_opportunities,
            expansion_signals=expansion_signals,
            revenue_projections=revenue_projections,
            seasonal_trends=seasonal_trends,
            growth_recommendations=growth_recommendations
        )
    
    async def _identify_upsell_opportunities(
        self,
        clients: List[Client],
        invoices: List[Invoice],
        tasks: List[Task],
        email_insights: List[EmailInsight],
        current_date: date
    ) -> List[UpsellOpportunity]:
        """Identify upsell opportunities for clients."""
        opportunities = []
        
        for client in clients:
            # Skip clients with poor health scores
            if client.health_score < 60:
                continue
            
            client_opportunities = []
            
            # Check for volume increase opportunities
            volume_opp = await self._check_volume_increase_opportunity(
                client, invoices, tasks, current_date
            )
            if volume_opp:
                client_opportunities.append(volume_opp)
            
            # Check for positive sentiment opportunities
            sentiment_opp = self._check_sentiment_opportunity(
                client, email_insights, current_date
            )
            if sentiment_opp:
                client_opportunities.append(sentiment_opp)
            
            # Check for expansion mention opportunities
            expansion_opp = self._check_expansion_mention_opportunity(
                client, email_insights, tasks, current_date
            )
            if expansion_opp:
                client_opportunities.append(expansion_opp)
            
            # Check for similar client opportunities
            similar_client_opp = self._check_similar_client_opportunity(
                client, clients, invoices, current_date
            )
            if similar_client_opp:
                client_opportunities.append(similar_client_opp)
            
            opportunities.extend(client_opportunities)
        
        # Sort by confidence score and revenue potential
        opportunities.sort(
            key=lambda x: (x.confidence_score * x.revenue_potential), 
            reverse=True
        )
        
        return opportunities
    
    async def _check_volume_increase_opportunity(
        self,
        client: Client,
        invoices: List[Invoice],
        tasks: List[Task],
        current_date: date
    ) -> Optional[UpsellOpportunity]:
        """Check for volume increase upsell opportunity."""
        
        # Get client's invoices from last 6 months
        six_months_ago = current_date - timedelta(days=180)
        recent_invoices = [
            inv for inv in invoices 
            if inv.client_id == client.id and inv.created_date >= six_months_ago
        ]
        
        if len(recent_invoices) < 2:
            return None
        
        # Calculate monthly revenue trend
        monthly_revenue = defaultdict(float)
        for invoice in recent_invoices:
            month_key = invoice.created_date.strftime("%Y-%m")
            monthly_revenue[month_key] += invoice.amount
        
        if len(monthly_revenue) < 2:
            return None
        
        # Calculate growth trend
        revenue_values = list(monthly_revenue.values())
        recent_avg = mean(revenue_values[-2:]) if len(revenue_values) >= 2 else revenue_values[-1]
        earlier_avg = mean(revenue_values[:-2]) if len(revenue_values) > 2 else revenue_values[0]
        
        if recent_avg <= earlier_avg:
            return None
        
        growth_rate = (recent_avg - earlier_avg) / earlier_avg
        
        # Only consider significant growth (>50%)
        if growth_rate < self.opportunity_thresholds["volume_increase"]:
            return None
        
        # Calculate confidence and revenue potential
        confidence = min(0.9, 0.5 + (growth_rate * 0.5))
        revenue_potential = recent_avg * 0.3  # Assume 30% additional revenue potential
        
        return UpsellOpportunity(
            client_id=client.id,
            opportunity_type="volume_increase",
            confidence_score=confidence,
            revenue_potential=revenue_potential,
            recommended_action=f"Propose expanded service package to {client.name} based on {growth_rate:.1%} volume increase",
            supporting_evidence=[
                f"Monthly revenue increased by {growth_rate:.1%} over last 6 months",
                f"Recent average: ${recent_avg:.2f}, Earlier average: ${earlier_avg:.2f}",
                f"Client shows consistent growth pattern"
            ],
            priority_level=4 if confidence >= 0.7 else 3
        )
    
    def _check_sentiment_opportunity(
        self,
        client: Client,
        email_insights: List[EmailInsight],
        current_date: date
    ) -> Optional[UpsellOpportunity]:
        """Check for positive sentiment upsell opportunity."""
        
        # Get recent email insights (last 60 days)
        sixty_days_ago = current_date - timedelta(days=60)
        recent_insights = [
            insight for insight in email_insights
            if (insight.client_id == client.id and 
                insight.processed_at.date() >= sixty_days_ago)
        ]
        
        if len(recent_insights) < 3:
            return None
        
        # Calculate average sentiment
        avg_sentiment = mean([insight.sentiment_score for insight in recent_insights])
        
        # Only consider highly positive sentiment
        if avg_sentiment < 0.5:
            return None
        
        # Check for sentiment improvement trend
        recent_sentiment = mean([
            insight.sentiment_score for insight in recent_insights[-2:]
        ])
        earlier_sentiment = mean([
            insight.sentiment_score for insight in recent_insights[:-2]
        ]) if len(recent_insights) > 2 else recent_sentiment
        
        sentiment_improvement = recent_sentiment - earlier_sentiment
        
        # Calculate confidence and revenue potential
        confidence = min(0.85, 0.4 + (avg_sentiment * 0.5))
        revenue_potential = client.total_revenue * 0.25  # 25% of current revenue
        
        return UpsellOpportunity(
            client_id=client.id,
            opportunity_type="positive_sentiment",
            confidence_score=confidence,
            revenue_potential=revenue_potential,
            recommended_action=f"Leverage positive relationship with {client.name} for service expansion discussion",
            supporting_evidence=[
                f"Average sentiment score: {avg_sentiment:.2f} (highly positive)",
                f"Recent sentiment trend: {sentiment_improvement:+.2f}",
                f"Strong client satisfaction indicators"
            ],
            priority_level=4 if avg_sentiment >= 0.7 else 3
        )
    
    def _check_expansion_mention_opportunity(
        self,
        client: Client,
        email_insights: List[EmailInsight],
        tasks: List[Task],
        current_date: date
    ) -> Optional[UpsellOpportunity]:
        """Check for expansion mentions in communications."""
        
        # Keywords that indicate expansion potential
        expansion_keywords = [
            "new project", "expanding", "growing", "additional", "more work",
            "team growth", "scaling", "new hire", "budget increase", "next phase"
        ]
        
        # Check recent email insights for expansion mentions
        thirty_days_ago = current_date - timedelta(days=30)
        recent_insights = [
            insight for insight in email_insights
            if (insight.client_id == client.id and 
                insight.processed_at.date() >= thirty_days_ago)
        ]
        
        expansion_mentions = []
        for insight in recent_insights:
            for action_item in insight.action_items:
                for keyword in expansion_keywords:
                    if keyword.lower() in action_item.lower():
                        expansion_mentions.append(action_item)
                        break
        
        # Check tasks for expansion-related content
        client_tasks = [task for task in tasks if task.client_id == client.id]
        for task in client_tasks:
            task_text = f"{task.title} {task.description or ''}".lower()
            for keyword in expansion_keywords:
                if keyword in task_text:
                    expansion_mentions.append(f"Task: {task.title}")
                    break
        
        if not expansion_mentions:
            return None
        
        # Calculate confidence based on number and recency of mentions
        confidence = min(0.8, 0.5 + (len(expansion_mentions) * 0.1))
        revenue_potential = client.total_revenue * 0.4  # 40% expansion potential
        
        return UpsellOpportunity(
            client_id=client.id,
            opportunity_type="expansion_mention",
            confidence_score=confidence,
            revenue_potential=revenue_potential,
            recommended_action=f"Follow up with {client.name} on mentioned expansion opportunities",
            supporting_evidence=expansion_mentions[:3],  # Limit to top 3 mentions
            priority_level=5 if len(expansion_mentions) >= 3 else 4
        )
    
    def _check_similar_client_opportunity(
        self,
        client: Client,
        all_clients: List[Client],
        invoices: List[Invoice],
        current_date: date
    ) -> Optional[UpsellOpportunity]:
        """Check for opportunities based on similar client patterns."""
        
        # Find similar clients (similar revenue range and good health)
        revenue_range = (client.total_revenue * 0.7, client.total_revenue * 1.3)
        similar_clients = [
            c for c in all_clients
            if (c.id != client.id and 
                revenue_range[0] <= c.total_revenue <= revenue_range[1] and
                c.health_score >= 80)
        ]
        
        if not similar_clients:
            return None
        
        # Calculate average revenue of similar clients
        similar_avg_revenue = mean([c.total_revenue for c in similar_clients])
        
        # Only suggest if similar clients have significantly higher revenue
        if similar_avg_revenue <= client.total_revenue * 1.2:
            return None
        
        revenue_gap = similar_avg_revenue - client.total_revenue
        confidence = min(0.7, 0.4 + (len(similar_clients) * 0.05))
        
        return UpsellOpportunity(
            client_id=client.id,
            opportunity_type="similar_client",
            confidence_score=confidence,
            revenue_potential=revenue_gap * 0.5,  # 50% of the gap
            recommended_action=f"Explore service expansion with {client.name} based on similar client success",
            supporting_evidence=[
                f"Similar clients average ${similar_avg_revenue:.2f} revenue",
                f"Revenue gap opportunity: ${revenue_gap:.2f}",
                f"Based on {len(similar_clients)} comparable clients"
            ],
            priority_level=3
        )
    
    def _detect_expansion_signals(
        self,
        clients: List[Client],
        invoices: List[Invoice],
        email_insights: List[EmailInsight],
        current_date: date
    ) -> List[ExpansionSignal]:
        """Detect various expansion signals from client data."""
        signals = []
        
        for client in clients:
            # Project volume signals
            volume_signal = self._detect_project_volume_signal(
                client, invoices, current_date
            )
            if volume_signal:
                signals.append(volume_signal)
            
            # Engagement improvement signals
            engagement_signal = self._detect_engagement_signal(
                client, email_insights, current_date
            )
            if engagement_signal:
                signals.append(engagement_signal)
            
            # Payment improvement signals
            payment_signal = self._detect_payment_improvement_signal(
                client, invoices, current_date
            )
            if payment_signal:
                signals.append(payment_signal)
        
        return signals
    
    def _detect_project_volume_signal(
        self,
        client: Client,
        invoices: List[Invoice],
        current_date: date
    ) -> Optional[ExpansionSignal]:
        """Detect project volume increase signals."""
        
        # Get invoices from last 3 months vs previous 3 months
        three_months_ago = current_date - timedelta(days=90)
        six_months_ago = current_date - timedelta(days=180)
        
        recent_invoices = [
            inv for inv in invoices
            if (inv.client_id == client.id and 
                inv.created_date >= three_months_ago)
        ]
        
        previous_invoices = [
            inv for inv in invoices
            if (inv.client_id == client.id and 
                six_months_ago <= inv.created_date < three_months_ago)
        ]
        
        if not recent_invoices or not previous_invoices:
            return None
        
        recent_count = len(recent_invoices)
        previous_count = len(previous_invoices)
        
        if recent_count <= previous_count:
            return None
        
        volume_increase = (recent_count - previous_count) / previous_count
        
        if volume_increase < 0.3:  # Less than 30% increase
            return None
        
        return ExpansionSignal(
            client_id=client.id,
            signal_type="project_volume",
            strength=min(1.0, volume_increase),
            description=f"Project volume increased by {volume_increase:.1%} in last 3 months"
        )
    
    def _detect_engagement_signal(
        self,
        client: Client,
        email_insights: List[EmailInsight],
        current_date: date
    ) -> Optional[ExpansionSignal]:
        """Detect increased engagement signals."""
        
        # Compare last 30 days vs previous 30 days
        thirty_days_ago = current_date - timedelta(days=30)
        sixty_days_ago = current_date - timedelta(days=60)
        
        recent_insights = [
            insight for insight in email_insights
            if (insight.client_id == client.id and 
                insight.processed_at.date() >= thirty_days_ago)
        ]
        
        previous_insights = [
            insight for insight in email_insights
            if (insight.client_id == client.id and 
                sixty_days_ago <= insight.processed_at.date() < thirty_days_ago)
        ]
        
        if not recent_insights or not previous_insights:
            return None
        
        # Compare engagement metrics
        recent_engagement = len(recent_insights)
        previous_engagement = len(previous_insights)
        
        recent_avg_urgency = mean([i.urgency_level for i in recent_insights])
        previous_avg_urgency = mean([i.urgency_level for i in previous_insights])
        
        engagement_increase = (recent_engagement - previous_engagement) / previous_engagement
        urgency_increase = recent_avg_urgency - previous_avg_urgency
        
        if engagement_increase < 0.2 and urgency_increase < 0.5:
            return None
        
        strength = min(1.0, (engagement_increase + urgency_increase * 0.2) / 1.2)
        
        return ExpansionSignal(
            client_id=client.id,
            signal_type="positive_engagement",
            strength=strength,
            description=f"Engagement increased: {engagement_increase:.1%} more communications, higher urgency"
        )
    
    def _detect_payment_improvement_signal(
        self,
        client: Client,
        invoices: List[Invoice],
        current_date: date
    ) -> Optional[ExpansionSignal]:
        """Detect payment behavior improvement signals."""
        
        # Get paid invoices from last 6 months
        six_months_ago = current_date - timedelta(days=180)
        paid_invoices = [
            inv for inv in invoices
            if (inv.client_id == client.id and 
                inv.status == InvoiceStatus.PAID and
                inv.paid_date and inv.paid_date >= six_months_ago)
        ]
        
        if len(paid_invoices) < 3:
            return None
        
        # Calculate payment delays
        payment_delays = []
        for invoice in paid_invoices:
            if invoice.paid_date:
                delay = (invoice.paid_date - invoice.due_date).days
                payment_delays.append(max(0, delay))  # No negative delays
        
        if len(payment_delays) < 3:
            return None
        
        # Compare recent vs earlier payment behavior
        recent_delays = payment_delays[-2:] if len(payment_delays) >= 2 else payment_delays
        earlier_delays = payment_delays[:-2] if len(payment_delays) > 2 else payment_delays
        
        recent_avg_delay = mean(recent_delays)
        earlier_avg_delay = mean(earlier_delays)
        
        improvement = earlier_avg_delay - recent_avg_delay
        
        if improvement < 3:  # Less than 3 days improvement
            return None
        
        strength = min(1.0, improvement / 30)  # Normalize to 30 days max
        
        return ExpansionSignal(
            client_id=client.id,
            signal_type="payment_improvement",
            strength=strength,
            description=f"Payment behavior improved by {improvement:.1f} days on average"
        )
    
    def _generate_revenue_projections(
        self,
        clients: List[Client],
        invoices: List[Invoice],
        current_date: date
    ) -> List[RevenueProjection]:
        """Generate revenue growth projections for clients."""
        projections = []
        
        for client in clients:
            # Skip clients with insufficient data or poor health
            if client.health_score < 70 or client.total_revenue < 1000:
                continue
            
            projection = self._calculate_client_revenue_projection(
                client, invoices, current_date
            )
            if projection:
                projections.append(projection)
        
        return projections
    
    def _calculate_client_revenue_projection(
        self,
        client: Client,
        invoices: List[Invoice],
        current_date: date
    ) -> Optional[RevenueProjection]:
        """Calculate revenue projection for a specific client."""
        
        # Get last 12 months of invoices
        twelve_months_ago = current_date - timedelta(days=365)
        client_invoices = [
            inv for inv in invoices
            if (inv.client_id == client.id and 
                inv.created_date >= twelve_months_ago)
        ]
        
        if len(client_invoices) < 3:
            return None
        
        # Calculate monthly revenue
        monthly_revenue = defaultdict(float)
        for invoice in client_invoices:
            month_key = invoice.created_date.strftime("%Y-%m")
            monthly_revenue[month_key] += invoice.amount
        
        if len(monthly_revenue) < 3:
            return None
        
        # Calculate current monthly average (last 3 months)
        revenue_values = list(monthly_revenue.values())
        current_monthly = mean(revenue_values[-3:]) if len(revenue_values) >= 3 else mean(revenue_values)
        
        # Calculate growth trend
        if len(revenue_values) >= 6:
            recent_avg = mean(revenue_values[-3:])
            earlier_avg = mean(revenue_values[-6:-3])
            growth_rate = (recent_avg - earlier_avg) / earlier_avg if earlier_avg > 0 else 0
        else:
            growth_rate = 0.05  # Default 5% growth assumption
        
        # Apply seasonal factors
        current_quarter = f"Q{(current_date.month - 1) // 3 + 1}"
        seasonal_multiplier = self.seasonal_multipliers.get(current_quarter, 1.0)
        
        # Project revenue with growth and seasonal factors
        projected_monthly = current_monthly * (1 + growth_rate) * seasonal_multiplier
        growth_percentage = ((projected_monthly - current_monthly) / current_monthly) * 100
        
        # Determine confidence level
        if len(revenue_values) >= 6 and abs(growth_rate) < 0.5:
            confidence_level = "high"
        elif len(revenue_values) >= 3:
            confidence_level = "medium"
        else:
            confidence_level = "low"
        
        return RevenueProjection(
            client_id=client.id,
            current_monthly_revenue=current_monthly,
            projected_monthly_revenue=projected_monthly,
            growth_percentage=growth_percentage,
            confidence_level=confidence_level,
            projection_period_months=3,
            seasonal_factors={current_quarter: seasonal_multiplier}
        )
    
    def _analyze_seasonal_trends(
        self,
        invoices: List[Invoice],
        current_date: date
    ) -> Dict[str, Any]:
        """Analyze seasonal revenue trends."""
        
        # Group invoices by quarter
        quarterly_revenue = defaultdict(float)
        quarterly_counts = defaultdict(int)
        
        for invoice in invoices:
            quarter = f"Q{(invoice.created_date.month - 1) // 3 + 1}"
            quarterly_revenue[quarter] += invoice.amount
            quarterly_counts[quarter] += 1
        
        # Calculate averages
        quarterly_averages = {}
        for quarter in ["Q1", "Q2", "Q3", "Q4"]:
            if quarterly_counts[quarter] > 0:
                quarterly_averages[quarter] = quarterly_revenue[quarter] / quarterly_counts[quarter]
            else:
                quarterly_averages[quarter] = 0
        
        # Find peak and low seasons
        if quarterly_averages:
            peak_quarter = max(quarterly_averages, key=quarterly_averages.get)
            low_quarter = min(quarterly_averages, key=quarterly_averages.get)
        else:
            peak_quarter = "Q4"
            low_quarter = "Q1"
        
        return {
            "quarterly_averages": quarterly_averages,
            "peak_season": peak_quarter,
            "low_season": low_quarter,
            "seasonal_variance": max(quarterly_averages.values()) - min(quarterly_averages.values()) if quarterly_averages else 0,
            "total_revenue_analyzed": sum(quarterly_revenue.values())
        }
    
    async def _generate_growth_recommendations(
        self,
        opportunities: List[UpsellOpportunity],
        signals: List[ExpansionSignal],
        projections: List[RevenueProjection]
    ) -> List[str]:
        """Generate actionable growth recommendations."""
        recommendations = []
        
        # High-confidence opportunity recommendations
        high_conf_opportunities = [opp for opp in opportunities if opp.confidence_score >= 0.7]
        if high_conf_opportunities:
            total_potential = sum(opp.revenue_potential for opp in high_conf_opportunities)
            recommendations.append(
                f"Focus on {len(high_conf_opportunities)} high-confidence upsell opportunities "
                f"with ${total_potential:.2f} revenue potential"
            )
        
        # Volume increase recommendations
        volume_opportunities = [opp for opp in opportunities if opp.opportunity_type == "volume_increase"]
        if volume_opportunities:
            recommendations.append(
                f"Capitalize on {len(volume_opportunities)} clients showing volume increases - "
                f"propose service packages or retainer agreements"
            )
        
        # Sentiment-based recommendations
        sentiment_opportunities = [opp for opp in opportunities if opp.opportunity_type == "positive_sentiment"]
        if sentiment_opportunities:
            recommendations.append(
                f"Leverage positive relationships with {len(sentiment_opportunities)} clients "
                f"for expansion conversations and referral requests"
            )
        
        # Expansion signal recommendations
        strong_signals = [sig for sig in signals if sig.strength >= 0.6]
        if strong_signals:
            signal_types = set(sig.signal_type for sig in strong_signals)
            recommendations.append(
                f"Act on {len(strong_signals)} strong expansion signals: "
                f"{', '.join(signal_types)}"
            )
        
        # Revenue projection recommendations
        high_growth_projections = [proj for proj in projections if proj.growth_percentage > 20]
        if high_growth_projections:
            recommendations.append(
                f"Prepare for growth with {len(high_growth_projections)} clients "
                f"projected to increase revenue by >20%"
            )
        
        # AI-enhanced recommendations (if LLM available)
        if self.llm and opportunities:
            try:
                ai_recommendations = await self._get_ai_growth_recommendations(
                    opportunities, signals, projections
                )
                recommendations.extend(ai_recommendations)
            except Exception as e:
                self.logger.warning(f"AI growth recommendations failed: {str(e)}")
        
        return recommendations[:8]  # Limit to 8 recommendations
    
    async def _get_ai_growth_recommendations(
        self,
        opportunities: List[UpsellOpportunity],
        signals: List[ExpansionSignal],
        projections: List[RevenueProjection]
    ) -> List[str]:
        """Get AI-powered growth recommendations using LLM."""
        
        # Prepare context for AI analysis
        context_data = {
            "total_opportunities": len(opportunities),
            "high_confidence_opportunities": len([o for o in opportunities if o.confidence_score >= 0.7]),
            "total_revenue_potential": sum(o.revenue_potential for o in opportunities),
            "opportunity_types": list(set(o.opportunity_type for o in opportunities)),
            "expansion_signals": len(signals),
            "strong_signals": len([s for s in signals if s.strength >= 0.6]),
            "revenue_projections": len(projections),
            "high_growth_clients": len([p for p in projections if p.growth_percentage > 20])
        }
        
        prompt = f"""
        Analyze this growth opportunity data and provide 3-4 specific, actionable recommendations:
        
        Growth Opportunities: {context_data['total_opportunities']} total, {context_data['high_confidence_opportunities']} high-confidence
        Revenue Potential: ${context_data['total_revenue_potential']:.2f}
        Opportunity Types: {', '.join(context_data['opportunity_types'])}
        Expansion Signals: {context_data['expansion_signals']} detected, {context_data['strong_signals']} strong
        Revenue Projections: {context_data['revenue_projections']} clients analyzed, {context_data['high_growth_clients']} high-growth
        
        Focus on practical steps to maximize revenue growth and client expansion.
        Prioritize actions with highest ROI and lowest risk.
        """
        
        try:
            response = await self.llm.generate(
                prompt=prompt,
                temperature=0.3,
                max_tokens=400
            )
            
            # Parse recommendations from response
            recommendations = []
            for line in response.content.split('\n'):
                line = line.strip()
                if line and (line.startswith('-') or line.startswith('•') or line[0].isdigit()):
                    clean_line = line.lstrip('-•0123456789. ').strip()
                    if clean_line:
                        recommendations.append(clean_line)
            
            return recommendations[:4]  # Limit to 4 AI recommendations
            
        except Exception as e:
            self.logger.error(f"AI growth recommendation generation failed: {str(e)}")
            return []