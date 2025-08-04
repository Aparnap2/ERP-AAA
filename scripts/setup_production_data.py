"""Setup production-ready sample data for AI ERP system."""

import sys
from pathlib import Path
from datetime import date, datetime, timedelta
import random

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from ai_erp.database.engine import get_session
from ai_erp.database.models import ClientORM, InvoiceORM, TaskORM, EmailInsightORM


def create_production_sample_data():
    """Create realistic production sample data."""
    print("🚀 Setting up production sample data...")
    
    with get_session() as session:
        # Clear existing data
        session.query(EmailInsightORM).delete()
        session.query(TaskORM).delete()
        session.query(InvoiceORM).delete()
        session.query(ClientORM).delete()
        session.commit()
        
        # Create realistic clients
        clients_data = [
            {
                "name": "TechStart Solutions",
                "email": "billing@techstart.com",
                "health_score": 85.0,
                "total_revenue": 25000.0,
                "last_contact": date.today() - timedelta(days=5)
            },
            {
                "name": "Growth Marketing Co",
                "email": "accounts@growthmarketing.com", 
                "health_score": 92.0,
                "total_revenue": 18500.0,
                "last_contact": date.today() - timedelta(days=2)
            },
            {
                "name": "Digital Innovations Ltd",
                "email": "finance@digitalinnovations.com",
                "health_score": 65.0,
                "total_revenue": 12000.0,
                "last_contact": date.today() - timedelta(days=15)
            },
            {
                "name": "Startup Accelerator",
                "email": "payments@startupaccel.com",
                "health_score": 78.0,
                "total_revenue": 32000.0,
                "last_contact": date.today() - timedelta(days=8)
            },
            {
                "name": "E-commerce Plus",
                "email": "billing@ecommerceplus.com",
                "health_score": 45.0,
                "total_revenue": 8500.0,
                "last_contact": date.today() - timedelta(days=35)
            },
            {
                "name": "Cloud Services Inc",
                "email": "accounting@cloudservices.com",
                "health_score": 88.0,
                "total_revenue": 28000.0,
                "last_contact": date.today() - timedelta(days=3)
            }
        ]
        
        clients = []
        for client_data in clients_data:
            client = ClientORM(**client_data)
            session.add(client)
            clients.append(client)
        
        session.commit()
        print(f"✅ Created {len(clients)} clients")
        
        # Create realistic invoices
        invoices = []
        
        for client in clients:
            # Create 3-5 invoices per client
            num_invoices = random.randint(3, 5)
            
            for i in range(num_invoices):
                # Generate realistic invoice amounts
                base_amount = client.total_revenue / num_invoices
                amount = base_amount + random.uniform(-500, 1000)
                amount = max(500, round(amount, 2))  # Minimum $500
                
                # Generate dates
                created_date = date.today() - timedelta(days=random.randint(10, 90))
                due_date = created_date + timedelta(days=30)
                
                # Determine status based on due date and client health
                if due_date < date.today():
                    if client.health_score < 60:
                        status = "overdue"
                    else:
                        status = "paid" if random.random() > 0.3 else "overdue"
                else:
                    status = "sent"
                
                # Set paid date for paid invoices
                paid_date = None
                if status == "paid":
                    paid_date = due_date - timedelta(days=random.randint(0, 5))
                
                invoice = InvoiceORM(
                    client_id=client.id,
                    amount=amount,
                    due_date=due_date,
                    status=status,
                    created_date=created_date,
                    paid_date=paid_date
                )
                
                session.add(invoice)
                invoices.append(invoice)
        
        session.commit()
        print(f"✅ Created {len(invoices)} invoices")
        
        # Create realistic tasks
        task_templates = [
            "Review quarterly business report for {client}",
            "Prepare project proposal for {client}",
            "Schedule follow-up call with {client}",
            "Send invoice reminder to {client}",
            "Conduct project kickoff meeting with {client}",
            "Deliver monthly progress report to {client}",
            "Process contract renewal for {client}",
            "Update project timeline for {client}",
            "Prepare client presentation for {client}",
            "Review and approve deliverables for {client}"
        ]
        
        tasks = []
        for client in clients:
            # Create 2-4 tasks per client
            num_tasks = random.randint(2, 4)
            
            for i in range(num_tasks):
                template = random.choice(task_templates)
                title = template.format(client=client.name)
                
                # Generate due dates
                due_date = date.today() + timedelta(days=random.randint(1, 30))
                
                # Calculate priority score based on client health and due date urgency
                days_until_due = (due_date - date.today()).days
                urgency_score = max(0, 40 - days_until_due)  # More urgent = higher score
                client_value_score = min(30, client.total_revenue / 1000)  # Revenue-based
                health_urgency = max(0, (100 - client.health_score) / 3)  # Lower health = higher urgency
                
                priority_score = min(100, urgency_score + client_value_score + health_urgency)
                
                # Random status
                status = random.choice(["todo", "in_progress", "completed"])
                if status == "completed":
                    due_date = date.today() - timedelta(days=random.randint(1, 10))
                
                task = TaskORM(
                    title=title,
                    client_id=client.id,
                    priority_score=round(priority_score, 2),
                    due_date=due_date,
                    status=status,
                    estimated_hours=random.uniform(1, 4)
                )
                
                session.add(task)
                tasks.append(task)
        
        session.commit()
        print(f"✅ Created {len(tasks)} tasks")
        
        # Create email insights
        insights = []
        for client in clients:
            # Create 1-3 email insights per client
            num_insights = random.randint(1, 3)
            
            for i in range(num_insights):
                # Generate sentiment based on client health
                base_sentiment = (client.health_score - 50) / 50  # Convert health to -1 to 1 range
                sentiment = base_sentiment + random.uniform(-0.2, 0.2)
                sentiment = max(-1, min(1, sentiment))  # Clamp to valid range
                
                # Generate urgency level (1-5)
                urgency = random.randint(1, 5)
                if client.health_score < 60:
                    urgency = random.randint(3, 5)  # Higher urgency for at-risk clients
                
                insight = EmailInsightORM(
                    client_id=client.id,
                    sentiment_score=round(sentiment, 3),
                    urgency_level=urgency,
                    processed_at=datetime.now() - timedelta(days=random.randint(0, 7))
                )
                
                session.add(insight)
                insights.append(insight)
        
        session.commit()
        print(f"✅ Created {len(insights)} email insights")
        
        # Summary
        print("\n📊 Production Sample Data Summary:")
        print(f"  • Clients: {len(clients)}")
        print(f"  • Invoices: {len(invoices)}")
        print(f"  • Tasks: {len(tasks)}")
        print(f"  • Email Insights: {len(insights)}")
        
        # Calculate some metrics
        total_revenue = sum(c.total_revenue for c in clients)
        overdue_invoices = [inv for inv in invoices if inv.status == "overdue"]
        overdue_amount = sum(inv.amount for inv in overdue_invoices)
        at_risk_clients = [c for c in clients if c.health_score < 70]
        
        print(f"\n💰 Business Metrics:")
        print(f"  • Total Revenue: ${total_revenue:,.2f}")
        print(f"  • Overdue Amount: ${overdue_amount:,.2f}")
        print(f"  • Overdue Invoices: {len(overdue_invoices)}")
        print(f"  • At-Risk Clients: {len(at_risk_clients)}")
        
        print(f"\n🎯 Ready for AI workflow execution!")


if __name__ == "__main__":
    create_production_sample_data()