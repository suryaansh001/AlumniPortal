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