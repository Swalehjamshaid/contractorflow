
"""
ContractorFlow central configuration.

Most product-wide settings can be changed here.
Environment variables override deployment settings where applicable.

IMPORTANT:
- Keep API keys and secrets in Railway Variables.
- Never hardcode passwords, API keys, or SECRET_KEY in this file.
"""

import os


# ============================================================
# APPLICATION SETTINGS
# ============================================================

APP_NAME = os.getenv("APP_NAME", "ContractorFlow")
COMPANY_NAME = os.getenv("COMPANY_NAME", "Your Construction Company")

CURRENCY_CODE = os.getenv("CURRENCY_CODE", "USD")
CURRENCY_SYMBOL = os.getenv("CURRENCY_SYMBOL", "$")

DATE_FORMAT = os.getenv("DATE_FORMAT", "%Y-%m-%d")
TIMEZONE_LABEL = os.getenv("TIMEZONE_LABEL", "America/New_York")

PUBLIC_BASE_URL = os.getenv(
    "PUBLIC_BASE_URL", ""
).rstrip("/")


# ============================================================
# FEATURE MODULES
# ============================================================

FEATURES = {
    "projects": True,
    "tasks": True,
    "team": True,
    "daily_reports": True,
    "change_orders": True,
    "expenses": True,
    "invoices": True,
    "payments": True,
    "excel_reports": True,

    # Optional modules
    "document_center": False,
    "equipment_register": False,
    "material_register": False,
    "schedule_gantt": False,
    "client_portal": False,
    "digital_signatures": False,
    "subscription_billing": False,
    "multi_factor_auth": False,
}


# ============================================================
# EXCEL REPORT SETTINGS
# ============================================================

EXCEL_REPORTS = {
    "include_team": True,
    "include_empty_sheets": True,
    "freeze_headers": True,
    "auto_filter": True,
    "currency_symbol": CURRENCY_SYMBOL,
    "title": "ContractorFlow Company Report",
}


# ============================================================
# CUSTOM APPLICATION LABELS
# ============================================================

LABELS = {
    "project": "Project",
    "client": "Client",
    "daily_report": "Daily Site Report",
    "change_order": "Change Order",
    "expense": "Expense",
    "invoice": "Invoice",
    "payment": "Payment",
}


# ============================================================
# AUTHENTICATION SETTINGS
# ============================================================

AUTH = {
    "password_min_length": int(
        os.getenv("PASSWORD_MIN_LENGTH", "8")
    ),

    "otp_digits": int(
        os.getenv("OTP_LENGTH", "6")
    ),

    "otp_expiry_minutes": int(
        os.getenv("OTP_EXPIRE_MINUTES", "10")
    ),

    "max_otp_attempts": int(
        os.getenv("OTP_MAX_ATTEMPTS", "5")
    ),

    "resend_cooldown_seconds": int(
        os.getenv("OTP_RESEND_COOLDOWN_SECONDS", "60")
    ),

    "max_resends_per_hour": int(
        os.getenv("OTP_MAX_RESENDS_PER_HOUR", "5")
    ),
}


# ============================================================
# EMAIL DELIVERY SETTINGS
# ============================================================

# Supported provider in this configuration: brevo_api
EMAIL_PROVIDER = os.getenv(
    "EMAIL_PROVIDER", "brevo_api"
).strip().lower()


# Brevo HTTPS API endpoint
BREVO_API_URL = os.getenv(
    "BREVO_API_URL",
    "https://api.brevo.com/v3/smtp/email"
).strip()


# General Brevo API key.
# Keep the actual key in Railway Variables, never in this file.
BREVO_API_KEY = os.getenv(
    "BREVO_API_KEY", ""
).strip()


# Sender must be verified/authorized in your Brevo account.
EMAIL_FROM = os.getenv(
    "EMAIL_FROM",
    "ContractorFlow <roy.jamshaid@gmail.com>"
).strip()


# ============================================================
# EMAIL VERIFICATION SETTINGS
# ============================================================

EMAIL_VERIFICATION_ENABLED = (
    os.getenv("EMAIL_VERIFICATION_ENABLED", "true")
    .strip()
    .lower() in ("1", "true", "yes", "on")
)


# ============================================================
# CONFIGURATION VALIDATION
# ============================================================

def validate_email_configuration():
    """
    Validate email configuration without exposing credentials.
    Returns (success, message).
    """

    if not EMAIL_VERIFICATION_ENABLED:
        return True, "Email verification is disabled."

    if EMAIL_PROVIDER in ("brevo_api", "brevo-api", "api"):
        if not BREVO_API_KEY:
            return False, "BREVO_API_KEY is missing."

        if not BREVO_API_URL.startswith("https://"):
            return False, "Brevo API URL must use HTTPS."

        if not EMAIL_FROM:
            return False, "EMAIL_FROM is missing."

        return True, "Brevo API configuration is present."

    return False, (
        f"Unsupported email provider: {EMAIL_PROVIDER}"
    )
