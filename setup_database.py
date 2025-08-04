#!/usr/bin/env python3
"""Database setup and demonstration script."""

import os
import sys
from datetime import date, timedelta

# Add the project root to Python path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from ai_erp.database import initialize_database, get_session_context, RepositoryManager
from ai_erp.models.core import Client, Invoice, Task, EmailInsight, InvoiceStatus, TaskStatus


def setup_sample_data():
    """Set up sample data for demonstration."""
    print("Setting up sample data...")
    
    try:
        with get_session_context() as session:
            repo_manager = RepositoryManager(session)
            
            # Create sample clients
            clients_data = [
                {
                    "name": "Acme Corporation",
                    "email": "contact@acme.com",
                    "health_score": 85.0,
                    "total_revenue": 25000.0,
                    "last_contact": date.today() - timedelta(days=3)
                },
                {
                    "name": "TechStart Inc",
                    "email": "hello@techstart.com", 
                    "health_score": 92.0,
                    "total_revenue": 45000.0,
                    "last_contact": date.today() - timedelta(days=1)
                },
                {
                    "name": "Small Business LLC",
                    "email": "info@smallbiz.com",
                    "health_score": 65.0,
                    "total_revenue": 8000.0,
                    "last_contact": date.today() - timedelta(days=14)
                }
            ]
            
            created_clients = []
            for client_data in clients_data:
                client = Client(**client_data)
                created_client = repo_manager.clients.create(client)
                created_clients.append(created_client)
                print(f"  ✓ Created client: {created_client.name}")
            
            # Create sample invoices
            invoices_data = [
                {
                    "client_id": created_clients[0].id,
                    "amount": 5000.0,
                    "due_date": date.today() + timedelta(days=30),
                    "status": InvoiceStatus.SENT
                },
                {
                    "client_id": created_clients[0].id,
                    "amount": 3500.0,
                    "due_date": date.today() - timedelta(days=5),
                    "status": InvoiceStatus.OVERDUE
                },
                {
                    "client_id": created_clients[1].id,
                    "amount": 12000.0,
                    "due_date": date.today() + timedelta(days=15),
                    "status": InvoiceStatus.SENT
                },
                {
                    "client_id": created_clients[2].id,
                    "amount": 2000.0,
                    "due_date": date.today() - timedelta(days=10),
                    "status": InvoiceStatus.OVERDUE
                }
            ]
            
            for invoice_data in invoices_data:
                invoice = Invoice(**invoice_data)
                created_invoice = repo_manager.invoices.create(invoice)
                print(f"  ✓ Created invoice: ${created_invoice.amount} for client {created_invoice.client_id}")
            
            # Create sample tasks
            tasks_data = [
                {
                    "title": "Follow up on Acme proposal",
                    "description": "Review and respond to their Q4 requirements",
                    "client_id": created_clients[0].id,
                    "priority_score": 85.0,
                    "due_date": date.today() + timedelta(days=2),
                    "estimated_hours": 1.5
                },
                {
                    "title": "Prepare TechStart presentation",
                    "description": "Create slides for next week's demo",
                    "client_id": created_clients[1].id,
                    "priority_score": 90.0,
                    "due_date": date.today() + timedelta(days=5),
                    "estimated_hours": 4.0
                },
                {
                    "title": "Chase overdue payment",
                    "description": "Contact Small Business LLC about overdue invoice",
                    "client_id": created_clients[2].id,
                    "priority_score": 95.0,
                    "due_date": date.today() + timedelta(days=1),
                    "estimated_hours": 0.5
                },
                {
                    "title": "Update client health scores",
                    "description": "Review and update all client health metrics",
                    "priority_score": 70.0,
                    "due_date": date.today() + timedelta(days=7),
                    "estimated_hours": 2.0
                }
            ]
            
            for task_data in tasks_data:
                task = Task(**task_data)
                created_task = repo_manager.tasks.create(task)
                print(f"  ✓ Created task: {created_task.title}")
            
            # Create sample email insights
            insights_data = [
                {
                    "client_id": created_clients[0].id,
                    "sentiment_score": 0.7,
                    "action_items": ["Schedule follow-up meeting", "Send updated proposal"],
                    "urgency_level": 3
                },
                {
                    "client_id": created_clients[1].id,
                    "sentiment_score": 0.9,
                    "action_items": ["Prepare demo environment", "Confirm meeting time"],
                    "urgency_level": 4
                },
                {
                    "client_id": created_clients[2].id,
                    "sentiment_score": 0.2,
                    "action_items": ["Address payment concerns", "Offer payment plan"],
                    "urgency_level": 5
                }
            ]
            
            for insight_data in insights_data:
                insight = EmailInsight(**insight_data)
                created_insight = repo_manager.email_insights.create(insight)
                print(f"  ✓ Created email insight for client {created_insight.client_id}")
            
            print(f"\n✓ Sample data setup complete!")
            return True
            
    except Exception as e:
        print(f"✗ Failed to setup sample data: {e}")
        return False


def demonstrate_queries():
    """Demonstrate various database queries."""
    print("\nDemonstrating database queries...")
    
    try:
        with get_session_context() as session:
            repo_manager = RepositoryManager(session)
            
            # Client queries
            print("\n--- Client Queries ---")
            all_clients = repo_manager.clients.list_all()
            print(f"Total clients: {len(all_clients)}")
            
            at_risk_clients = repo_manager.clients.get_at_risk_clients(health_threshold=70.0)
            print(f"At-risk clients (health < 70): {len(at_risk_clients)}")
            for client in at_risk_clients:
                print(f"  - {client.name}: {client.health_score}% health")
            
            high_value_clients = repo_manager.clients.get_high_value_clients(revenue_threshold=20000.0)
            print(f"High-value clients (revenue >= $20k): {len(high_value_clients)}")
            for client in high_value_clients:
                print(f"  - {client.name}: ${client.total_revenue:,.2f}")
            
            # Invoice queries
            print("\n--- Invoice Queries ---")
            overdue_invoices = repo_manager.invoices.get_overdue_invoices()
            print(f"Overdue invoices: {len(overdue_invoices)}")
            
            total_overdue = repo_manager.invoices.get_total_overdue_amount()
            print(f"Total overdue amount: ${total_overdue:,.2f}")
            
            sent_invoices = repo_manager.invoices.get_by_status(InvoiceStatus.SENT)
            print(f"Sent invoices: {len(sent_invoices)}")
            
            # Task queries
            print("\n--- Task Queries ---")
            high_priority_tasks = repo_manager.tasks.get_high_priority_tasks(limit=3)
            print(f"Top 3 priority tasks:")
            for task in high_priority_tasks:
                print(f"  - {task.title}: {task.priority_score} priority")
            
            overdue_tasks = repo_manager.tasks.get_overdue_tasks()
            print(f"Overdue tasks: {len(overdue_tasks)}")
            
            todo_tasks = repo_manager.tasks.get_by_status(TaskStatus.TODO)
            print(f"TODO tasks: {len(todo_tasks)}")
            
            # Email insight queries
            print("\n--- Email Insight Queries ---")
            if all_clients:
                client_insights = repo_manager.email_insights.get_by_client(all_clients[0].id)
                print(f"Insights for {all_clients[0].name}: {len(client_insights)}")
                
                avg_sentiment = repo_manager.email_insights.get_average_sentiment_by_client(all_clients[0].id)
                if avg_sentiment is not None:
                    print(f"Average sentiment: {avg_sentiment:.2f}")
            
            return True
            
    except Exception as e:
        print(f"✗ Query demonstration failed: {e}")
        return False


def main():
    """Main setup function."""
    print("=== AI ERP Database Setup ===\n")
    
    # Initialize database
    print("1. Initializing database...")
    result = initialize_database(reset=True)
    
    if not result["success"]:
        print(f"✗ Database initialization failed: {result['error']}")
        return 1
    
    print("✓ Database initialized successfully")
    print(f"  - Database file: {result['database_info'].get('database_url', 'N/A')}")
    print(f"  - File size: {result['database_info'].get('file_size_mb', 0):.2f} MB")
    
    # Setup sample data
    print("\n2. Setting up sample data...")
    if not setup_sample_data():
        return 1
    
    # Demonstrate queries
    print("\n3. Demonstrating queries...")
    if not demonstrate_queries():
        return 1
    
    print("\n🎉 Database setup complete!")
    print("\nYou can now:")
    print("- Run 'python3 test_database_manual.py' to test the implementation")
    print("- Use the database in your application")
    print("- Explore the data using SQLite tools")
    
    return 0


if __name__ == "__main__":
    sys.exit(main())