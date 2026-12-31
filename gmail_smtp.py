"""Gmail SMTP transport shared by ContractorFlow and the Colab test.

Credentials are read only from environment variables. Never hard-code or log
an App Password or a verification code.
"""
import logging
import os
import smtplib
import ssl
from email.message import EmailMessage
from email.utils import parseaddr

logger = logging.getLogger("contractorflow.smtp")


def _resolve_sender(user: str) -> str:
    raw_sender = (
        os.getenv("EMAIL_FROM", "").strip()
        or os.getenv("SMTP_FROM", "").strip()
        or user
    )
    display_name, addr = parseaddr(raw_sender)
    if not addr:
        addr = user
    return f"{display_name} <{addr}>" if display_name else addr


def send_message(message: EmailMessage, recipient: str) -> bool:
    """Send an EmailMessage through Gmail SSL (465) or STARTTLS (587)."""
    host = os.getenv("SMTP_HOST", "smtp.gmail.com").strip() or "smtp.gmail.com"
    user = (
        os.getenv("SMTP_USER", "").strip()
        or os.getenv("GMAIL_USER", "").strip()
    )
    password = (
        os.getenv("SMTP_PASSWORD", "").replace(" ", "").strip()
        or os.getenv("SMTP_PASS", "").replace(" ", "").strip()
        or os.getenv("GMAIL_APP_PASSWORD", "").replace(" ", "").strip()
    )
    sender = _resolve_sender(user)
    recipient = recipient.strip()

    use_ssl_raw = os.getenv("SMTP_USE_SSL", "").strip().lower()
    use_ssl = (
        use_ssl_raw in {"1", "true", "yes", "on"}
        if use_ssl_raw
        else os.getenv("SMTP_PORT", "465").strip() == "465"
    )
    default_port = "465" if use_ssl else "587"
    try:
        port = int(os.getenv("SMTP_PORT", default_port).strip() or default_port)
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
    attempts = (
        [("ssl", port), ("starttls", 587)]
        if use_ssl
        else [("starttls", port), ("ssl", 465)]
    )

    for mode, attempt_port in attempts:
        logger.info(
            "SMTP connection starting: host=%s port=%s mode=%s",
            host, attempt_port, mode,
        )
        try:
            if mode == "ssl":
                with smtplib.SMTP_SSL(
                    host, attempt_port, context=context, timeout=30
                ) as smtp:
                    smtp.ehlo()
                    logger.info("Gmail SSL connection established")
                    smtp.login(user, password)
                    logger.info("Gmail SMTP authentication successful")
                    refused = smtp.send_message(message)
            else:
                with smtplib.SMTP(host, attempt_port, timeout=30) as smtp:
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
            response = (
                error.smtp_error.decode(errors="replace")
                if isinstance(error.smtp_error, bytes)
                else str(error.smtp_error)
            )
            logger.error(
                "GMAIL AUTHENTICATION FAILED: code=%s response=%s",
                error.smtp_code, response,
            )
            return False
        except smtplib.SMTPRecipientsRefused as error:
            logger.error("GMAIL RECIPIENT REFUSED: %s", error.recipients)
            return False
        except smtplib.SMTPConnectError as error:
            logger.warning(
                "GMAIL CONNECTION FAILED (%s:%s): %s",
                host, attempt_port, str(error),
            )
        except (TimeoutError, OSError) as error:
            logger.warning(
                "GMAIL NETWORK/TLS FAILURE (%s:%s): %s",
                host, attempt_port, type(error).__name__,
            )
        except Exception:
            logger.exception("GMAIL SMTP SEND FAILED: recipient=%s", recipient)

    logger.error("GMAIL SMTP SEND FAILED across all transports: recipient=%s", recipient)
    return False
