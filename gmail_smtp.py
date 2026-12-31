"""Gmail SMTP transport shared by ContractorFlow and the Colab test.

Credentials are read only from environment variables. Never hard-code an
App Password in this file or print it to logs.
"""
import logging
import os
import smtplib
import ssl
from email.message import EmailMessage
from typing import Union

logger = logging.getLogger("contractorflow.smtp")


def send_message(message: EmailMessage, recipient: str) -> bool:
    """Send an EmailMessage through Gmail SSL (465) or STARTTLS (587)."""
    host = os.getenv("SMTP_HOST", "smtp.gmail.com").strip()
    user = os.getenv("SMTP_USER", "").strip()
    password = os.getenv("SMTP_PASSWORD", os.getenv("SMTP_PASS", "")).strip()
    sender = os.getenv("SMTP_FROM", user).strip()
    use_ssl = os.getenv("SMTP_USE_SSL", "true").strip().lower() in {
        "1", "true", "yes", "on"
    }
    default_port = "465" if use_ssl else "587"

    try:
        port = int(os.getenv("SMTP_PORT", default_port))
    except ValueError:
        logger.error("SMTP_PORT must be an integer.")
        return False

    if not all((host, user, password, sender, recipient)):
        logger.error("SMTP configuration is incomplete; check SMTP_HOST, SMTP_USER, SMTP_PASSWORD, SMTP_FROM.")
        return False

    message["From"] = sender
    message["To"] = recipient
    context = ssl.create_default_context()

    try:
        if use_ssl:
            # Same Gmail SSL transport tested in Google Colab: smtp.gmail.com:465.
            with smtplib.SMTP_SSL(host, port, context=context, timeout=30) as smtp:
                smtp.ehlo()
                smtp.login(user, password)
                refused = smtp.send_message(message)
        else:
            # Alternative Gmail transport: STARTTLS on port 587.
            with smtplib.SMTP(host, port, timeout=30) as smtp:
                smtp.ehlo()
                smtp.starttls(context=context)
                smtp.ehlo()
                smtp.login(user, password)
                refused = smtp.send_message(message)

        if refused:
            logger.error("SMTP server refused recipient(s): %s", ", ".join(refused.keys()))
            return False

        logger.info("Gmail SMTP accepted email for recipient=%s", recipient)
        return True
    except Exception:
        # Exception details are useful for Railway logs; credentials and OTP are never logged.
        logger.exception("Gmail SMTP send failed for recipient=%s", recipient)
        return False
