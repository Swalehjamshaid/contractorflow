"""Gmail SMTP transport shared by ContractorFlow and the Colab test.

Credentials are read only from environment variables. Never hard-code or log
an App Password or a verification code.
"""
import logging
import os
import smtplib
import ssl
from email.message import EmailMessage

logger = logging.getLogger("contractorflow.smtp")


def send_message(message: EmailMessage, recipient: str) -> bool:
    """Send an EmailMessage through Gmail SSL (465) or STARTTLS (587)."""
    host = os.getenv("SMTP_HOST", "smtp.gmail.com").strip()
    user = os.getenv("SMTP_USER", "").strip()
    password = (os.getenv("SMTP_PASSWORD", "").strip()
                or os.getenv("SMTP_PASS", "").strip())
    sender = os.getenv("SMTP_FROM", "").strip() or user
    recipient = recipient.strip()

    use_ssl = os.getenv("SMTP_USE_SSL", "true").strip().lower() in {
        "1", "true", "yes", "on"
    }
    default_port = "465" if use_ssl else "587"
    try:
        port = int(os.getenv("SMTP_PORT", default_port))
    except ValueError:
        logger.error("SMTP configuration error: SMTP_PORT must be an integer")
        return False

    if not all((host, user, password, sender, recipient)):
        logger.error(
            "SMTP configuration incomplete: host=%s port=%s ssl=%s "
            "user_configured=%s password_configured=%s "
            "sender_configured=%s recipient_configured=%s",
            host, port, use_ssl, bool(user), bool(password),
            bool(sender), bool(recipient),
        )
        return False

    # Replace existing headers instead of creating duplicate From/To headers.
    if "From" in message:
        message.replace_header("From", sender)
    else:
        message["From"] = sender
    if "To" in message:
        message.replace_header("To", recipient)
    else:
        message["To"] = recipient

    context = ssl.create_default_context()
    logger.info("SMTP connection starting: host=%s port=%s ssl=%s", host, port, use_ssl)

    try:
        if use_ssl:
            with smtplib.SMTP_SSL(host, port, context=context, timeout=30) as smtp:
                smtp.ehlo()
                logger.info("Gmail SSL connection established")
                smtp.login(user, password)
                logger.info("Gmail SMTP authentication successful")
                refused = smtp.send_message(message)
        else:
            with smtplib.SMTP(host, port, timeout=30) as smtp:
                smtp.ehlo()
                smtp.starttls(context=context)
                smtp.ehlo()
                logger.info("Gmail STARTTLS connection established")
                smtp.login(user, password)
                logger.info("Gmail SMTP authentication successful")
                refused = smtp.send_message(message)

        if refused:
            logger.error("SMTP recipient refused: %s", ", ".join(refused.keys()))
            return False

        logger.info("GMAIL SMTP ACCEPTED EMAIL: recipient=%s", recipient)
        return True

    except smtplib.SMTPAuthenticationError as error:
        response = (error.smtp_error.decode(errors="replace")
                    if isinstance(error.smtp_error, bytes)
                    else str(error.smtp_error))
        logger.error("GMAIL AUTHENTICATION FAILED: code=%s response=%s",
                     error.smtp_code, response)
    except smtplib.SMTPRecipientsRefused as error:
        logger.error("GMAIL RECIPIENT REFUSED: %s", error.recipients)
    except smtplib.SMTPConnectError as error:
        logger.error("GMAIL CONNECTION FAILED: %s", str(error))
    except (TimeoutError, OSError) as error:
        logger.exception("GMAIL NETWORK/TLS FAILURE: %s", type(error).__name__)
    except Exception:
        logger.exception("GMAIL SMTP SEND FAILED: recipient=%s", recipient)

    return False
