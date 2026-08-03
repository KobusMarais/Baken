"""Transactional email via SendGrid — architecture.md §6. Password reset only."""
import logging

from sendgrid import SendGridAPIClient
from sendgrid.helpers.mail import Mail

from app.config import settings
from app.constants import RESET_TOKEN_TTL_MIN

logger = logging.getLogger(__name__)


def send_password_reset_email(to_email: str, reset_link: str) -> None:
    message = Mail(
        from_email=settings.email_from_address,
        to_emails=to_email,
        subject="Reset your Baken password",
        plain_text_content=(
            f"Use the link below to reset your Baken password. "
            f"It expires in {RESET_TOKEN_TTL_MIN} minutes.\n\n{reset_link}\n\n"
            f"If you didn't request this, you can ignore this email."
        ),
    )
    client = SendGridAPIClient(settings.sendgrid_api_key)
    response = client.send(message)
    logger.info(
        "password_reset_email_sent",
        extra={"action": "password_reset_email", "status_code": response.status_code},
    )
