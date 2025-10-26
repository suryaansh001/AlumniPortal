# ============================================
# celery_app.py
# ============================================
from celery import Celery
from database import settings

celery_app = Celery(
    "alumni_portal",
    broker=settings.REDIS_URL,
    backend=settings.REDIS_URL
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
)

# ============================================
# tasks.py
# ============================================
from celery_app import celery_app
from email_service import send_email
from database import SessionLocal
from models import EmailLog, EmailStatus
from datetime import datetime
from sqlalchemy.orm import Session

@celery_app.task(bind=True, max_retries=3)
def send_bulk_email_task(self, email_log_id: str):
    """Async task to send bulk emails"""
    db = SessionLocal()
    
    try:
        email_log = db.query(EmailLog).filter(EmailLog.id == email_log_id).first()
        
        if not email_log:
            return {"status": "error", "message": "Email log not found"}
        
        # Update status to sending
        email_log.status = EmailStatus.QUEUED
        db.commit()
        
        success_count = 0
        failed_count = 0
        
        # Send emails to all recipients
        for recipient in email_log.recipients:
            try:
                send_email(
                    to_email=recipient,
                    subject=email_log.subject,
                    body=email_log.body
                )
                success_count += 1
            except Exception as e:
                print(f"Failed to send email to {recipient}: {str(e)}")
                failed_count += 1
        
        # Update email log status
        if failed_count == 0:
            email_log.status = EmailStatus.SENT
        else:
            email_log.status = EmailStatus.FAILED
        
        email_log.sent_at = datetime.utcnow()
        db.commit()
        
        return {
            "status": "completed",
            "success_count": success_count,
            "failed_count": failed_count
        }
        
    except Exception as e:
        email_log.status = EmailStatus.FAILED
        db.commit()
        
        # Retry the task
        raise self.retry(exc=e, countdown=60)
        
    finally:
        db.close()

# ============================================
# email_service.py
# ============================================
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from database import settings
from typing import List, Optional

def send_email(
    to_email: str,
    subject: str,
    body: str,
    html_body: Optional[str] = None
):
    """Send individual email using SMTP"""
    
    # Create message
    message = MIMEMultipart("alternative")
    message["Subject"] = subject
    message["From"] = settings.SMTP_USER
    message["To"] = to_email
    
    # Add plain text body
    text_part = MIMEText(body, "plain")
    message.attach(text_part)
    
    # Add HTML body if provided
    if html_body:
        html_part = MIMEText(html_body, "html")
        message.attach(html_part)
    
    # Send email
    try:
        with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT) as server:
            server.starttls()
            server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
            server.send_message(message)
        
        return True
    except Exception as e:
        print(f"Failed to send email: {str(e)}")
        raise e

def send_bulk_email(
    recipients: List[str],
    subject: str,
    body: str,
    html_body: Optional[str] = None
):
    """Send bulk emails"""
    results = {
        "success": [],
        "failed": []
    }
    
    for recipient in recipients:
        try:
            send_email(recipient, subject, body, html_body)
            results["success"].append(recipient)
        except Exception as e:
            results["failed"].append({
                "email": recipient,
                "error": str(e)
            })
    
    return results

def create_html_template(body: str, title: str = "Alumni Portal") -> str:
    """Create HTML email template"""
    html = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="utf-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>{title}</title>
        <style>
            body {{
                font-family: Arial, sans-serif;
                line-height: 1.6;
                color: #333;
                max-width: 600px;
                margin: 0 auto;
                padding: 20px;
            }}
            .header {{
                background-color: #4F46E5;
                color: white;
                padding: 20px;
                text-align: center;
                border-radius: 5px 5px 0 0;
            }}
            .content {{
                background-color: #f9f9f9;
                padding: 30px;
                border-radius: 0 0 5px 5px;
            }}
            .footer {{
                text-align: center;
                margin-top: 20px;
                font-size: 12px;
                color: #666;
            }}
            a {{
                color: #4F46E5;
                text-decoration: none;
            }}
        </style>
    </head>
    <body>
        <div class="header">
            <h1>{title}</h1>
        </div>
        <div class="content">
            {body}
        </div>
        <div class="footer">
            <p>This email was sent from the Alumni Portal</p>
            <p>&copy; 2025 Alumni Portal. All rights reserved.</p>
        </div>
    </body>
    </html>
    """
    return html

# ============================================
# alembic/env.py (Database Migrations)
# ============================================
"""
To set up Alembic for database migrations:

1. Initialize Alembic:
   alembic init alembic

2. Update alembic.ini with your database URL

3. Update alembic/env.py to import your models:
"""

from logging.config import fileConfig
from sqlalchemy import engine_from_config
from sqlalchemy import pool
from alembic import context
import sys
import os

# Add parent directory to path
sys.path.append(os.path.dirname(os.path.dirname(__file__)))

from database import settings
from models import Base

# this is the Alembic Config object
config = context.config

# Set sqlalchemy.url from settings
config.set_main_option("sqlalchemy.url", settings.DATABASE_URL)

# Interpret the config file for Python logging
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# Import all models for autogenerate
target_metadata = Base.metadata

def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode."""
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()

def run_migrations_online() -> None:
    """Run migrations in 'online' mode."""
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata
        )

        with context.begin_transaction():
            context.run_migrations()

if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()

# ============================================
# utils.py - Utility Functions
# ============================================
from typing import Dict, Any, List
import csv
import io
from models import Alumni
from sqlalchemy.orm import Session

def import_alumni_from_csv(file_content: bytes, db: Session) -> Dict[str, Any]:
    """Import alumni from CSV file"""
    
    csv_file = io.StringIO(file_content.decode('utf-8'))
    csv_reader = csv.DictReader(csv_file)
    
    success_count = 0
    error_count = 0
    errors = []
    
    for row in csv_reader:
        try:
            # Validate required fields
            if not all([row.get('first_name'), row.get('last_name'), 
                       row.get('email'), row.get('batch_year')]):
                errors.append({
                    "row": row,
                    "error": "Missing required fields"
                })
                error_count += 1
                continue
            
            # Check if alumni already exists
            existing = db.query(Alumni).filter(Alumni.email == row['email']).first()
            if existing:
                errors.append({
                    "row": row,
                    "error": f"Email {row['email']} already exists"
                })
                error_count += 1
                continue
            
            # Create alumni record
            alumni = Alumni(
                first_name=row['first_name'],
                last_name=row['last_name'],
                email=row['email'],
                phone_number=row.get('phone_number'),
                batch_year=int(row['batch_year']),
                degree=row.get('degree', 'BTech'),
                branch=row.get('branch', ''),
                company_name=row.get('company_name'),
                current_position=row.get('current_position'),
                industry=row.get('industry'),
                city=row.get('city'),
                country=row.get('country'),
                linkedin_url=row.get('linkedin_url'),
                is_verified=True
            )
            
            db.add(alumni)
            success_count += 1
            
        except Exception as e:
            errors.append({
                "row": row,
                "error": str(e)
            })
            error_count += 1
    
    try:
        db.commit()
    except Exception as e:
        db.rollback()
        return {
            "status": "error",
            "message": f"Failed to commit changes: {str(e)}"
        }
    
    return {
        "status": "success",
        "success_count": success_count,
        "error_count": error_count,
        "errors": errors[:10]  # Return first 10 errors only
    }

def export_alumni_to_csv(alumni_list: List[Alumni]) -> str:
    """Export alumni to CSV format"""
    
    output = io.StringIO()
    fieldnames = [
        'first_name', 'last_name', 'email', 'phone_number',
        'batch_year', 'degree', 'branch', 'company_name',
        'current_position', 'industry', 'city', 'country',
        'linkedin_url', 'is_verified'
    ]
    
    writer = csv.DictWriter(output, fieldnames=fieldnames)
    writer.writeheader()
    
    for alumni in alumni_list:
        writer.writerow({
            'first_name': alumni.first_name,
            'last_name': alumni.last_name,
            'email': alumni.email,
            'phone_number': alumni.phone_number,
            'batch_year': alumni.batch_year,
            'degree': alumni.degree,
            'branch': alumni.branch,
            'company_name': alumni.company_name,
            'current_position': alumni.current_position,
            'industry': alumni.industry,
            'city': alumni.city,
            'country': alumni.country,
            'linkedin_url': alumni.linkedin_url,
            'is_verified': alumni.is_verified
        })
    
    return output.getvalue()

# ============================================
# middleware.py - Custom Middleware
# ============================================
from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware
import time
import logging

logger = logging.getLogger(__name__)

class LoggingMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        start_time = time.time()
        
        # Log request
        logger.info(f"Request: {request.method} {request.url.path}")
        
        response = await call_next(request)
        
        # Log response time
        process_time = time.time() - start_time
        logger.info(f"Response: {response.status_code} - Time: {process_time:.2f}s")
        
        response.headers["X-Process-Time"] = str(process_time)
        return response

class RateLimitMiddleware(BaseHTTPMiddleware):
    """Simple rate limiting middleware"""
    
    def __init__(self, app, calls: int = 100, period: int = 60):
        super().__init__(app)
        self.calls = calls
        self.period = period
        self.cache = {}
    
    async def dispatch(self, request: Request, call_next):
        # Get client IP
        client_ip = request.client.host
        current_time = time.time()
        
        # Clean old entries
        self.cache = {
            ip: timestamps 
            for ip, timestamps in self.cache.items() 
            if timestamps[-1] > current_time - self.period
        }
        
        # Check rate limit
        if client_ip in self.cache:
            timestamps = self.cache[client_ip]
            timestamps = [t for t in timestamps if t > current_time - self.period]
            
            if len(timestamps) >= self.calls:
                from fastapi.responses import JSONResponse
                return JSONResponse(
                    status_code=429,
                    content={"detail": "Too many requests"}
                )
            
            timestamps.append(current_time)
            self.cache[client_ip] = timestamps
        else:
            self.cache[client_ip] = [current_time]
        
        response = await call_next(request)
        return response