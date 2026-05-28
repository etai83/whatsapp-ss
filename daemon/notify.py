"""Email notifications for critical failures (e.g. WhatsApp session expiry)."""
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from loguru import logger
import sys
sys.path.insert(0, '.')
from app.lib.config import get_settings


def send_alert(subject: str, body: str) -> bool:
    """Send an email alert. Returns True on success."""
    settings = get_settings()
    if not settings.smtp_user or not settings.notify_email:
        logger.warning("Email notifications not configured. Skipping alert.")
        return False
    try:
        msg = MIMEMultipart('alternative')
        msg['Subject'] = f"[Archive Lens] {subject}"
        msg['From'] = settings.smtp_user
        msg['To'] = settings.notify_email
        html_body = f"""
        <html><body style="font-family:Inter,sans-serif;padding:24px;background:#f8f9fa">
          <div style="max-width:500px;margin:0 auto;background:white;border-radius:16px;padding:24px;border:1px solid #e7e8e9">
            <h2 style="color:#005bbf;margin-top:0">\U0001f6a8 Archive Lens Alert</h2>
            <p style="color:#191c1d">{body}</p>
            <hr style="border:none;border-top:1px solid #e7e8e9"/>
            <p style="color:#727785;font-size:12px">This is an automated alert from your Archive Lens sync daemon.</p>
          </div>
        </body></html>
        """
        msg.attach(MIMEText(html_body, 'html'))
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port) as server:
            server.starttls()
            server.login(settings.smtp_user, settings.smtp_password)
            server.sendmail(settings.smtp_user, settings.notify_email, msg.as_string())
        logger.info(f"Alert email sent: {subject}")
        return True
    except Exception as e:
        logger.error(f"Failed to send alert email: {e}")
        return False


def notify_session_expired(retry_count: int) -> None:
    send_alert(
        "WhatsApp session expired — action required",
        f"Your WhatsApp Web session has expired after {retry_count} retry attempt(s). "
        "Please re-scan the QR code to restore the sync daemon connection."
    )


def notify_sync_failed(error: str) -> None:
    send_alert(
        "Sync failed",
        f"The daily sync encountered a critical error and could not complete.\n\nError: {error}"
    )
