"""Production-grade Streamlit dashboard for AI ERP system."""

import streamlit as st
import asyncio
import logging
from datetime import datetime, date, timedelta
from typing import Dict, Any, List
import plotly.express as px
import plotly.graph_objects as go
import pandas as pd

from ..workflows.orchestrator import WorkflowOrchestrator
from ..database.repositories import ClientRepository, InvoiceRepository, TaskRepository
from ..database.engine import get_session

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class ERPDashboard:
    """Production ERP Dashboard with LangGraph integration."""
    
    def __init__(self):
        """Initialize dashboard with database connections."""
        self.orchestrator = WorkflowOrchestrator()
        
        # Initialize repositories
        self.client_repo = ClientRepository()
        self.invoice_repo = InvoiceRepository()
        self.task_repo = TaskRepository()
        
        # Dashboard state
        if "workflow_results" not in st.session_state:
            st.session_state.workflow_results = {}
        if "last_refresh" not in st.session_state:
            st.session_state.last_refresh = None
    
    def render(self):
        """Render the main dashboard."""
        st.set_page_config(
            page_title="AI-Powered ERP Dashboard",
            page_icon="🤖",
            layout="wide",
            initial_sidebar_state="expanded"
        )
        
        # Header
        st.title("🤖 AI-Powered ERP Dashboard")
        st.markdown("*Production-grade business automation with LangGraph workflows*")
        
        # Sidebar
        self._render_sidebar()
        
        # Main content
        tab1, tab2, tab3, tab4 = st.tabs(["📊 Overview", "💰 Revenue", "👥 Clients", "📈 Growth"])
        
        with tab1:
            self._render_overview_tab()
        
        with tab2:
            self._render_revenue_tab()
        
        with tab3:
            self._render_clients_tab()
        
        with tab4:
            self._render_growth_tab()
    
    def _render_sidebar(self):
        """Render sidebar with controls and status."""
        st.sidebar.header("🎛️ Control Panel")
        
        # Workflow execution controls
        st.sidebar.subheader("Workflow Execution")
        
        workflow_type = st.sidebar.selectbox(
            "Select Workflow",
            ["daily_briefing", "revenue_analysis", "client_analysis", "growth_analysis"],
            help="Choose which AI workflow to execute"
        )
        
        if st.sidebar.button("🚀 Execute Workflow", type="primary"):
            self._execute_workflow(workflow_type)
        
        # Auto-refresh toggle
        auto_refresh = st.sidebar.checkbox("Auto-refresh (30s)", value=False)
        if auto_refresh:
            st.rerun()
        
        # Last refresh info
        if st.session_state.last_refresh:
            st.sidebar.info(f"Last updated: {st.session_state.last_refresh.strftime('%H:%M:%S')}")
        
        # System status
        st.sidebar.subheader("System Status")
        self._render_system_status()
        
        # Quick actions
        st.sidebar.subheader("Quick Actions")
        if st.sidebar.button("📥 Import Data"):
            self._show_import_dialog()
        
        if st.sidebar.button("📤 Export Data"):
            self._export_data()
        
        if st.sidebar.button("🔄 Refresh Data"):
            st.rerun()
    
    def _render_overview_tab(self):
        """Render overview dashboard tab."""
        # Key metrics row
        col1, col2, col3, col4 = st.columns(4)
        
        # Load current data
        data = self._load_dashboard_data()
        
        with col1:
            overdue_amount = sum(inv.get("amount", 0) for inv in data["invoices"] if inv.get("status") == "overdue")
            st.metric("💸 Overdue Amount", f"${overdue_amount:,.2f}")
        
        with col2:
            at_risk_clients = len([c for c in data["clients"] if c.get("health_score", 100) < 70])
            st.metric("⚠️ At-Risk Clients", at_risk_clients)
        
        with col3:
            pending_tasks = len([t for t in data["tasks"] if t.get("status") != "completed"])
            st.metric("📋 Pending Tasks", pending_tasks)
        
        with col4:
            total_revenue = sum(c.get("total_revenue", 0) for c in data["clients"])
            st.metric("💰 Total Revenue", f"${total_revenue:,.2f}")
        
        # Daily briefing section
        st.subheader("📰 Daily AI Briefing")
        
        if "daily_briefing" in st.session_state.workflow_results:
            briefing = st.session_state.workflow_results["daily_briefing"]
            
            if briefing.get("daily_briefing"):
                st.success(briefing["daily_briefing"]["summary"])
                
                # Action items
                if briefing.get("action_items"):
                    st.subheader("🎯 Recommended Actions")
                    for i, action in enumerate(briefing["action_items"][:5]):
                        with st.expander(f"Action {i+1}: {action.get('type', 'Unknown').title()}"):
                            st.json(action)
            else:
                st.info("Execute 'Daily Briefing' workflow to see AI-generated insights")
        else:
            st.info("No briefing data available. Click 'Execute Workflow' to generate.")
        
        # Recent activity
        st.subheader("📊 Recent Activity")
        self._render_activity_chart(data)
    
    def _render_revenue_tab(self):
        """Render revenue analysis tab."""
        st.subheader("💰 Revenue Intelligence")
        
        # Load revenue workflow results
        if "revenue_analysis" in st.session_state.workflow_results:
            revenue_data = st.session_state.workflow_results["revenue_analysis"]
            
            if revenue_data.get("revenue_intelligence"):
                ri_data = revenue_data["revenue_intelligence"]
                
                # Revenue metrics
                col1, col2, col3 = st.columns(3)
                
                with col1:
                    st.metric("Outstanding", f"${ri_data.get('total_outstanding', 0):,.2f}")
                
                with col2:
                    st.metric("Overdue", f"${ri_data.get('total_overdue', 0):,.2f}")
                
                with col3:
                    st.metric("Follow-ups Needed", len(ri_data.get("follow_up_actions", [])))
                
                # Follow-up actions
                if ri_data.get("follow_up_actions"):
                    st.subheader("📞 Follow-up Actions")
                    
                    actions_df = pd.DataFrame(ri_data["follow_up_actions"])
                    st.dataframe(actions_df, use_container_width=True)
                
                # Cash flow forecast
                if ri_data.get("cash_flow_forecast"):
                    st.subheader("📈 Cash Flow Forecast")
                    
                    forecast_df = pd.DataFrame(ri_data["cash_flow_forecast"])
                    fig = px.line(
                        forecast_df, 
                        x="date", 
                        y="expected_inflow",
                        title="7-Day Cash Flow Forecast"
                    )
                    st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("Execute 'Revenue Analysis' workflow to see detailed insights")
    
    def _render_clients_tab(self):
        """Render client analysis tab."""
        st.subheader("👥 Client Health & Growth")
        
        # Load client data
        data = self._load_dashboard_data()
        
        if data["clients"]:
            # Client health overview
            clients_df = pd.DataFrame(data["clients"])
            
            # Health score distribution
            fig = px.histogram(
                clients_df, 
                x="health_score", 
                nbins=10,
                title="Client Health Score Distribution"
            )
            st.plotly_chart(fig, use_container_width=True)
            
            # Client health workflow results
            if "client_analysis" in st.session_state.workflow_results:
                client_data = st.session_state.workflow_results["client_analysis"]
                
                if client_data.get("client_health"):
                    ch_data = client_data["client_health"]
                    
                    # At-risk clients
                    if ch_data.get("at_risk_clients"):
                        st.subheader("⚠️ At-Risk Clients")
                        
                        for client in ch_data["at_risk_clients"]:
                            with st.expander(f"🔴 {client['client_name']} (Health: {client['health_score']:.1f})"):
                                st.write("**Risk Factors:**")
                                for factor in client.get("risk_factors", []):
                                    st.write(f"• {factor}")
                                
                                st.write("**Recommended Actions:**")
                                for action in client.get("recommended_actions", []):
                                    st.write(f"• {action}")
                
                # Growth opportunities
                if client_data.get("growth_spotter"):
                    gs_data = client_data["growth_spotter"]
                    
                    if gs_data.get("upsell_opportunities"):
                        st.subheader("🚀 Growth Opportunities")
                        
                        opportunities_df = pd.DataFrame(gs_data["upsell_opportunities"])
                        st.dataframe(opportunities_df, use_container_width=True)
            else:
                st.info("Execute 'Client Analysis' workflow for detailed insights")
        else:
            st.warning("No client data available")
    
    def _render_growth_tab(self):
        """Render growth analysis tab."""
        st.subheader("📈 Growth Intelligence")
        
        if "growth_analysis" in st.session_state.workflow_results:
            growth_data = st.session_state.workflow_results["growth_analysis"]
            
            if growth_data.get("growth_spotter"):
                gs_data = growth_data["growth_spotter"]
                
                # Growth metrics
                col1, col2, col3 = st.columns(3)
                
                with col1:
                    st.metric("Total Opportunity", f"${gs_data.get('total_opportunity_value', 0):,.2f}")
                
                with col2:
                    st.metric("High Confidence", gs_data.get("high_confidence_opportunities", 0))
                
                with col3:
                    st.metric("Clients Analyzed", gs_data.get("clients_analyzed", 0))
                
                # Opportunity breakdown
                if gs_data.get("upsell_opportunities"):
                    st.subheader("💎 Upsell Opportunities")
                    
                    opportunities = gs_data["upsell_opportunities"]
                    opp_df = pd.DataFrame(opportunities)
                    
                    # Opportunity value chart
                    fig = px.bar(
                        opp_df,
                        x="client_name",
                        y="upsell_potential",
                        color="confidence",
                        title="Upsell Potential by Client"
                    )
                    st.plotly_chart(fig, use_container_width=True)
                    
                    # Detailed opportunities table
                    st.dataframe(opp_df, use_container_width=True)
                
                # Expansion signals
                if gs_data.get("expansion_signals"):
                    st.subheader("📊 Expansion Signals")
                    
                    signals_df = pd.DataFrame(gs_data["expansion_signals"])
                    st.dataframe(signals_df, use_container_width=True)
        else:
            st.info("Execute 'Growth Analysis' workflow to see opportunities")
    
    def _render_system_status(self):
        """Render system status in sidebar."""
        # Database status
        try:
            with get_session() as session:
                client_count = session.query(self.client_repo.model).count()
                st.sidebar.success(f"✅ Database: {client_count} clients")
        except Exception as e:
            st.sidebar.error(f"❌ Database: {str(e)[:30]}...")
        
        # Workflow status
        if st.session_state.workflow_results:
            st.sidebar.success(f"✅ Workflows: {len(st.session_state.workflow_results)} executed")
        else:
            st.sidebar.info("ℹ️ No workflows executed yet")
    
    def _render_activity_chart(self, data: Dict[str, Any]):
        """Render recent activity chart."""
        # Create sample activity data
        activity_data = []
        
        # Add invoice activity
        for invoice in data["invoices"][-10:]:  # Last 10 invoices
            activity_data.append({
                "date": invoice.get("created_date", "2024-01-01"),
                "type": "Invoice",
                "amount": invoice.get("amount", 0)
            })
        
        if activity_data:
            activity_df = pd.DataFrame(activity_data)
            activity_df["date"] = pd.to_datetime(activity_df["date"])
            
            fig = px.scatter(
                activity_df,
                x="date",
                y="amount",
                color="type",
                title="Recent Activity"
            )
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("No recent activity to display")
    
    def _execute_workflow(self, workflow_type: str):
        """Execute selected workflow."""
        with st.spinner(f"Executing {workflow_type} workflow..."):
            try:
                # Load data
                data = self._load_dashboard_data()
                
                # Execute workflow
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                
                result = loop.run_until_complete(
                    self.orchestrator.execute_workflow(workflow_type, data)
                )
                
                # Store results
                st.session_state.workflow_results[workflow_type] = result
                st.session_state.last_refresh = datetime.now()
                
                st.success(f"✅ {workflow_type} completed successfully!")
                
                # Show execution summary
                if result.get("errors"):
                    st.error(f"Errors: {len(result['errors'])}")
                    for error in result["errors"]:
                        st.error(error)
                
                st.rerun()
                
            except Exception as e:
                st.error(f"Workflow execution failed: {str(e)}")
                logger.error(f"Workflow execution error: {e}")
    
    def _load_dashboard_data(self) -> Dict[str, Any]:
        """Load data for dashboard display."""
        try:
            with get_session() as session:
                # Load clients
                clients = []
                for client in session.query(self.client_repo.model).all():
                    clients.append({
                        "id": client.id,
                        "name": client.name,
                        "email": client.email,
                        "health_score": client.health_score,
                        "total_revenue": client.total_revenue,
                        "last_contact": client.last_contact.isoformat() if client.last_contact else None
                    })
                
                # Load invoices
                invoices = []
                for invoice in session.query(self.invoice_repo.model).all():
                    invoices.append({
                        "id": invoice.id,
                        "client_id": invoice.client_id,
                        "amount": invoice.amount,
                        "due_date": invoice.due_date.isoformat(),
                        "status": invoice.status,
                        "created_date": invoice.created_date.isoformat()
                    })
                
                # Load tasks
                tasks = []
                for task in session.query(self.task_repo.model).all():
                    tasks.append({
                        "id": task.id,
                        "title": task.title,
                        "client_id": task.client_id,
                        "priority_score": task.priority_score,
                        "due_date": task.due_date.isoformat() if task.due_date else None,
                        "status": task.status,
                        "estimated_hours": task.estimated_hours
                    })
                
                return {
                    "clients": clients,
                    "invoices": invoices,
                    "tasks": tasks,
                    "email_insights": []  # TODO: Implement email insights
                }
                
        except Exception as e:
            logger.error(f"Data loading error: {e}")
            return {"clients": [], "invoices": [], "tasks": [], "email_insights": []}
    
    def _show_import_dialog(self):
        """Show data import dialog."""
        st.info("Data import functionality coming soon!")
    
    def _export_data(self):
        """Export data functionality."""
        st.info("Data export functionality coming soon!")


def main():
    """Main dashboard entry point."""
    dashboard = ERPDashboard()
    dashboard.render()


if __name__ == "__main__":
    main()