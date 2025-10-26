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