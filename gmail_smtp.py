"""Generic SMTP transport used by ContractorFlow (Brevo recommended)."""
import logging
import os
import smtplib
import ssl
from email.message import EmailMessage
from email.utils import parseaddr

logger = logging.getLogger("contractorflow.smtp")

def _resolve_sender(user: str) -> str:
    raw = os.getenv("EMAIL_FROM", "").strip() or os.getenv("SMTP_FROM", "").strip() or user
    display, address = parseaddr(raw)
    address = address or user
    display = os.getenv("SMTP_FROM_NAME", "").strip() or display
    return f"{display} <{address}>" if display else address

def send_message(message: EmailMessage, recipient: str) -> bool:
    provider = os.getenv("EMAIL_PROVIDER", "smtp").strip().lower()
    host = os.getenv("SMTP_HOST", "smtp-relay.brevo.com" if provider == "brevo" else "").strip()
    user = os.getenv("SMTP_USER", "").strip()
    password = os.getenv("SMTP_PASSWORD", "").strip()
    recipient = recipient.strip()
    if not all((host, user, password, recipient)):
        logger.error("SMTP configuration incomplete (provider=%s)", provider)
        return False
    try:
        port = int(os.getenv("SMTP_PORT", "587"))
    except ValueError:
        logger.error("SMTP_PORT must be an integer")
        return False
    sender = _resolve_sender(user)
    if message.get("From"):
        message.replace_header("From", sender)
    else:
        message["From"] = sender
    if message.get("To"):
        message.replace_header("To", recipient)
    else:
        message["To"] = recipient
    context = ssl.create_default_context()
    use_ssl = os.getenv("SMTP_USE_SSL", "false").lower() in {"1", "true", "yes", "on"}
    use_tls = os.getenv("SMTP_USE_TLS", "true").lower() in {"1", "true", "yes", "on"}
    try:
        if use_ssl:
            with smtplib.SMTP_SSL(host, port, context=context, timeout=30) as smtp:
                smtp.ehlo(); smtp.login(user, password)
                refused = smtp.send_message(message)
        else:
            with smtplib.SMTP(host, port, timeout=30) as smtp:
                smtp.ehlo()
                if use_tls:
                    smtp.starttls(context=context); smtp.ehlo()
                smtp.login(user, password)
                refused = smtp.send_message(message)
        if refused:
            logger.error("SMTP recipients refused: %s", ", ".join(refused))
            return False
        logger.info("SMTP provider accepted email (provider=%s)", provider)
        return True
    except smtplib.SMTPAuthenticationError as exc:
        response = exc.smtp_error.decode(errors="replace") if isinstance(exc.smtp_error, bytes) else str(exc.smtp_error)
        logger.error("SMTP authentication failed: code=%s response=%s", exc.smtp_code, response)
        return False
    except Exception:
        logger.exception("SMTP send failed (provider=%s)", provider)
        return False
