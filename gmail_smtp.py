
"""
Gmail SMTP transport for ContractorFlow.

Credentials are read from environment variables.
Never hard-code or log SMTP passwords or OTP codes.
"""

import logging
import os
import smtplib
import ssl

from email.message import EmailMessage

logger = logging.getLogger("contractorflow.smtp")


def send_message(message: EmailMessage, recipient: str) -> bool:
    """Send an email using Gmail SSL (465) or STARTTLS (587)."""

    host = os.getenv("SMTP_HOST", "smtp.gmail.com").strip()
    user = os.getenv("SMTP_USER", "").strip()

    password = (
        os.getenv("SMTP_PASSWORD", "").strip()
        or os.getenv("SMTP_PASS", "").strip()
    )

    sender = os.getenv("SMTP_FROM", "").strip() or user

    use_ssl = os.getenv(
        "SMTP_USE_SSL", "true"
    ).strip().lower() in {"1", "true", "yes", "on"}

    default_port = 465 if use_ssl else 587

    try:
        port = int(os.getenv("SMTP_PORT", str(default_port)))
    except ValueError:
        logger.error("SMTP configuration error: invalid SMTP_PORT")
        return False

    recipient = recipient.strip()

    if not all([host, user, password, sender, recipient]):
        logger.error(
            "SMTP configuration incomplete: "
            "host=%s user_configured=%s password_configured=%s "
            "sender_configured=%s recipient_configured=%s",
            host,
            bool(user),
            bool(password),
            bool(sender),
            bool(recipient),
        )
        return False

    # Avoid duplicate email headers.
    message.replace_header("From", sender) if "From" in message else message.__setitem__("From", sender)
    message.replace_header("To", recipient) if "To" in message else message.__setitem__("To", recipient)

    context = ssl.create_default_context()

    logger.info(
        "SMTP connection starting: host=%s port=%s ssl=%s",
        host, port, use_ssl
    )

    try:
        if use_ssl:
            with smtplib.SMTP_SSL(
                host,
                port,
                context=context,
                timeout=30
            ) as smtp:
                smtp.ehlo()
                logger.info("Gmail SSL connection established")

                smtp.login(user, password)
                logger.info("Gmail SMTP authentication successful")

                refused = smtp.send_message(message)

        else:
            with smtplib.SMTP(
                host,
                port,
                timeout=30
            ) as smtp:
                smtp.ehlo()
                smtp.starttls(context=context)
                smtp.ehlo()

                logger.info("Gmail STARTTLS connection established")

                smtp.login(user, password)
                logger.info("Gmail SMTP authentication successful")

                refused = smtp.send_message(message)

        if refused:
            logger.error(
                "SMTP recipient refused: %s",
                ", ".join(refused.keys())
            )
            return False

        logger.info(
            "GMAIL SMTP ACCEPTED EMAIL: recipient=%s",
            recipient
        )
        return True

    except smtplib.SMTPAuthenticationError as error:
        logger.error(
            "GMAIL AUTHENTICATION FAILED: code=%s response=%s",
            error.smtp_code,
            error.smtp_error.decode(errors="replace")
            if isinstance(error.smtp_error, bytes)
            else str(error.smtp_error)
        )

    except smtplib.SMTPRecipientsRefused as error:
        logger.error(
            "GMAIL RECIPIENT REFUSED: %s",
            error.recipients
        )

    except smtplib.SMTPConnectError as error:
        logger.error(
            "GMAIL CONNECTION FAILED: %s",
            str(error)
        )

    except Exception:
        logger.exception(
            "GMAIL SMTP SEND FAILED: recipient=%s",
            recipient
        )

    return False
