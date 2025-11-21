"""
Standalone Email Microservice for Render
This service handles all email sending via SMTP
"""

from fastapi import FastAPI, HTTPException, Header, status
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, EmailStr
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.base import MIMEBase
from email import encoders
import logging
import os
from typing import Optional, Literal
import ssl
import base64

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="ThinkRaft Email Service",
    description="Microservice for sending emails via SMTP",
    version="1.0.0"
)

# CORS Configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Restrict this in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Environment Configuration
SMTP_SERVER = os.getenv("SMTP_SERVER", "smtp.gmail.com")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_EMAIL = os.getenv("SMTP_EMAIL")
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD")
API_SECRET_KEY = os.getenv("API_SECRET_KEY", "a91ef84b3689b37873ad6fbba5a31cd975d6e8212a853ea4da659f50a8a12c08")

# Validate configuration
if not all([SMTP_EMAIL, SMTP_PASSWORD]):
    logger.error("SMTP credentials not configured!")
    raise RuntimeError("Missing SMTP configuration")

# Request Models
class OTPEmailRequest(BaseModel):
    to_email: EmailStr
    otp: str
    purpose: Literal["verify", "reset"]

class WelcomeEmailRequest(BaseModel):
    to_email: EmailStr
    name: Optional[str] = None

class ResultEmailRequest(BaseModel):
    to_email: EmailStr
    result_data: dict
    format: Literal["pdf", "docx"] = "pdf"
    attachment_base64: Optional[str] = None  # Base64 encoded file

# Security: API Key validation
def verify_api_key(x_api_key: str = Header(...)):
    if x_api_key != API_SECRET_KEY:
        logger.warning(f"Unauthorized access attempt with key: {x_api_key[:10]}...")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid API key"
        )
    return True

# Helper function to send emails
def send_email_smtp(
    to_email: str,
    subject: str,
    html_body: str,
    plain_body: str,
    attachment_data: Optional[bytes] = None,
    attachment_name: Optional[str] = None,
    attachment_type: Optional[str] = None
) -> bool:
    """Send email via SMTP with optional attachment"""
    try:
        # Create message
        message = MIMEMultipart("alternative")
        message["Subject"] = subject
        message["From"] = SMTP_EMAIL
        message["To"] = to_email
        
        # Add plain text and HTML parts
        part1 = MIMEText(plain_body, "plain")
        part2 = MIMEText(html_body, "html")
        message.attach(part1)
        message.attach(part2)
        
        # Add attachment if provided
        if attachment_data and attachment_name:
            part = MIMEBase("application", "octet-stream")
            part.set_payload(attachment_data)
            encoders.encode_base64(part)
            part.add_header(
                "Content-Disposition",
                f"attachment; filename= {attachment_name}",
            )
            message.attach(part)
        
        # Create SSL context
        context = ssl.create_default_context()
        
        # Send email
        with smtplib.SMTP(SMTP_SERVER, SMTP_PORT, timeout=30) as server:
            server.ehlo()
            server.starttls(context=context)
            server.ehlo()
            server.login(SMTP_EMAIL, SMTP_PASSWORD)
            server.send_message(message)
        
        logger.info(f"Email sent successfully to {to_email}")
        return True
        
    except Exception as e:
        logger.error(f"Failed to send email to {to_email}: {type(e).__name__} - {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to send email: {str(e)}"
        )

# Endpoints
@app.get("/")
async def root():
    """Health check endpoint"""
    return {
        "service": "ThinkRaft Email Service",
        "status": "operational",
        "smtp_server": SMTP_SERVER,
        "smtp_port": SMTP_PORT
    }

@app.get("/health")
async def health_check():
    """Detailed health check"""
    return {
        "status": "healthy",
        "smtp_configured": bool(SMTP_EMAIL and SMTP_PASSWORD),
        "smtp_server": SMTP_SERVER
    }

@app.post("/send-otp")
async def send_otp_email(
    request: OTPEmailRequest,
    authenticated: bool = Header(None, alias="x-api-key", include_in_schema=False)
):
    """Send OTP email for verification or password reset"""
    # Verify API key
    if not authenticated:
        verify_api_key(authenticated)
    
    try:
        if request.purpose == "verify":
            subject = "Verify Your Email - ThinkRaft"
            plain_body = f"""
Welcome to ThinkRaft!

Your verification OTP is: {request.otp}

This OTP is valid for 10 minutes.

Please use this to complete your registration.

Regards,
ThinkRaft Team
"""
            html_body = f"""
<html>
  <head>
    <style>
      body {{ font-family: Arial, sans-serif; line-height: 1.6; color: #333; }}
      .container {{ max-width: 600px; margin: 0 auto; padding: 20px; }}
      .otp-box {{ background: #f0f0f0; padding: 15px; border-radius: 5px; text-align: center; margin: 20px 0; }}
      .otp {{ font-size: 32px; font-weight: bold; color: #4CAF50; letter-spacing: 5px; }}
      .footer {{ margin-top: 30px; font-size: 12px; color: #666; }}
    </style>
  </head>
  <body>
    <div class="container">
      <h2 style="color: #4CAF50;">Welcome to ThinkRaft!</h2>
      <p>Thank you for registering. Please verify your email address to continue.</p>
      <div class="otp-box">
        <p>Your verification OTP is:</p>
        <div class="otp">{request.otp}</div>
      </div>
      <p><strong>This OTP is valid for 10 minutes.</strong></p>
      <p>If you didn't request this, please ignore this email.</p>
      <div class="footer">
        <p>Best regards,<br><strong>ThinkRaft Team</strong></p>
      </div>
    </div>
  </body>
</html>
"""
        else:  # reset
            subject = "Password Reset - ThinkRaft"
            plain_body = f"""
Hello,

You requested to reset your password.

Your OTP is: {request.otp}

This OTP is valid for 10 minutes.

If you didn't request this, please ignore this email.

Regards,
ThinkRaft Team
"""
            html_body = f"""
<html>
  <head>
    <style>
      body {{ font-family: Arial, sans-serif; line-height: 1.6; color: #333; }}
      .container {{ max-width: 600px; margin: 0 auto; padding: 20px; }}
      .otp-box {{ background: #fff3cd; padding: 15px; border-radius: 5px; text-align: center; margin: 20px 0; border: 2px solid #ffc107; }}
      .otp {{ font-size: 32px; font-weight: bold; color: #FF5722; letter-spacing: 5px; }}
      .warning {{ background: #f8d7da; padding: 10px; border-radius: 5px; color: #721c24; }}
      .footer {{ margin-top: 30px; font-size: 12px; color: #666; }}
    </style>
  </head>
  <body>
    <div class="container">
      <h2 style="color: #FF5722;">Password Reset Request</h2>
      <p>We received a request to reset your password.</p>
      <div class="otp-box">
        <p>Your password reset OTP is:</p>
        <div class="otp">{request.otp}</div>
      </div>
      <p><strong>This OTP is valid for 10 minutes.</strong></p>
      <div class="warning">
        <strong>⚠️ Security Notice:</strong> If you didn't request this password reset, please ignore this email. Your password will remain unchanged.
      </div>
      <div class="footer">
        <p>Best regards,<br><strong>ThinkRaft Team</strong></p>
      </div>
    </div>
  </body>
</html>
"""
        
        send_email_smtp(
            to_email=request.to_email,
            subject=subject,
            html_body=html_body,
            plain_body=plain_body
        )
        
        return {
            "success": True,
            "message": f"OTP email sent to {request.to_email}",
            "purpose": request.purpose
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error in send_otp_email: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )

@app.post("/send-welcome")
async def send_welcome_email(
    request: WelcomeEmailRequest,
    authenticated: bool = Header(None, alias="x-api-key", include_in_schema=False)
):
    """Send welcome email after successful registration"""
    if not authenticated:
        verify_api_key(authenticated)
    
    try:
        name = request.name or "User"
        subject = "Welcome to ThinkRaft! 🎉"
        
        plain_body = f"""
Hello {name},

Your registration with ThinkRaft is complete!

You can now log in and start your learning journey.

Thanks for joining us!

Best regards,
ThinkRaft Team
"""
        
        html_body = f"""
<html>
  <head>
    <style>
      body {{ font-family: Arial, sans-serif; line-height: 1.6; color: #333; }}
      .container {{ max-width: 600px; margin: 0 auto; padding: 20px; }}
      .welcome-box {{ background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; padding: 30px; border-radius: 10px; text-align: center; margin: 20px 0; }}
      .footer {{ margin-top: 30px; font-size: 12px; color: #666; }}
    </style>
  </head>
  <body>
    <div class="container">
      <div class="welcome-box">
        <h1>🎉 Welcome to ThinkRaft!</h1>
        <h3>Hi {name},</h3>
      </div>
      <p>Your registration is complete! We're excited to have you on board.</p>
      <p>You can now log in and explore all our features:</p>
      <ul>
        <li>AI-powered learning tools</li>
        <li>Interactive quizzes</li>
        <li>Progress tracking</li>
        <li>And much more!</li>
      </ul>
      <p style="text-align: center; margin: 30px 0;">
        <a href="https://jmp-245-thinkraft.hf.space" style="background: #4CAF50; color: white; padding: 12px 30px; text-decoration: none; border-radius: 5px; display: inline-block;">
          Get Started
        </a>
      </p>
      <div class="footer">
        <p>Best regards,<br><strong>ThinkRaft Team</strong></p>
      </div>
    </div>
  </body>
</html>
"""
        
        send_email_smtp(
            to_email=request.to_email,
            subject=subject,
            html_body=html_body,
            plain_body=plain_body
        )
        
        return {
            "success": True,
            "message": f"Welcome email sent to {request.to_email}"
        }
        
    except Exception as e:
        logger.error(f"Error in send_welcome_email: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )

@app.post("/send-result")
async def send_result_email(
    request: ResultEmailRequest,
    authenticated: bool = Header(None, alias="x-api-key", include_in_schema=False)
):
    """Send quiz result email with attachment"""
    if not authenticated:
        verify_api_key(authenticated)
    
    try:
        subject = "Your Quiz Result is Here! 📊"
        
        plain_body = """
Hello,

Attached is your quiz result summary. Great job!

Keep up the good work!

Best regards,
ThinkRaft Team
"""
        
        html_body = """
<html>
  <head>
    <style>
      body { font-family: Arial, sans-serif; line-height: 1.6; color: #333; }
      .container { max-width: 600px; margin: 0 auto; padding: 20px; }
      .result-box { background: #e8f5e9; padding: 20px; border-radius: 5px; margin: 20px 0; }
      .footer { margin-top: 30px; font-size: 12px; color: #666; }
    </style>
  </head>
  <body>
    <div class="container">
      <h2 style="color: #4CAF50;">🎉 Your Quiz Results</h2>
      <div class="result-box">
        <p>Great job on completing your quiz!</p>
        <p>Your detailed results are attached to this email.</p>
      </div>
      <p>Keep practicing and improving! 💪</p>
      <div class="footer">
        <p>Best regards,<br><strong>ThinkRaft Team</strong></p>
      </div>
    </div>
  </body>
</html>
"""
        
        # Decode attachment if provided
        attachment_data = None
        attachment_name = None
        if request.attachment_base64:
            attachment_data = base64.b64decode(request.attachment_base64)
            attachment_name = f"quiz_result.{request.format}"
        
        send_email_smtp(
            to_email=request.to_email,
            subject=subject,
            html_body=html_body,
            plain_body=plain_body,
            attachment_data=attachment_data,
            attachment_name=attachment_name,
            attachment_type=f"application/{request.format}"
        )
        
        return {
            "success": True,
            "message": f"Result email sent to {request.to_email}",
            "format": request.format
        }
        
    except Exception as e:
        logger.error(f"Error in send_result_email: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)