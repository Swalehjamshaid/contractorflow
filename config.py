"""
ContractorFlow central configuration.
Most product-wide settings can be changed here without editing application routes.
Environment variables override the corresponding deployment settings where noted.
"""
import os

APP_NAME = os.getenv("APP_NAME", "ContractorFlow")
COMPANY_NAME = os.getenv("COMPANY_NAME", "Your Construction Company")
CURRENCY_CODE = os.getenv("CURRENCY_CODE", "USD")
CURRENCY_SYMBOL = os.getenv("CURRENCY_SYMBOL", "$")
DATE_FORMAT = os.getenv("DATE_FORMAT", "%Y-%m-%d")
TIMEZONE_LABEL = os.getenv("TIMEZONE_LABEL", "America/New_York")
PUBLIC_BASE_URL = os.getenv("PUBLIC_BASE_URL", "").rstrip("/")

# Enable/disable modules from this single file. All core modules are enabled by default.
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
    # Reserved optional modules. Switch on when the corresponding module is implemented.
    "document_center": False,
    "equipment_register": False,
    "material_register": False,
    "schedule_gantt": False,
    "client_portal": False,
    "digital_signatures": False,
    "subscription_billing": False,
    "multi_factor_auth": False,
}

# Custom report columns can be added here; keep keys aligned with existing model attributes.
EXCEL_REPORTS = {
    "include_team": True,
    "include_empty_sheets": True,
    "freeze_headers": True,
    "auto_filter": True,
    "currency_symbol": CURRENCY_SYMBOL,
    "title": "ContractorFlow Company Report",
}

# Company-specific custom labels can be changed here.
LABELS = {
    "project": "Project",
    "client": "Client",
    "daily_report": "Daily Site Report",
    "change_order": "Change Order",
    "expense": "Expense",
    "invoice": "Invoice",
    "payment": "Payment",
}

# Authentication and email-verification controls.
# Secrets (SMTP_PASSWORD, SECRET_KEY) must remain in Railway Variables.
AUTH = {
    "password_min_length": int(os.getenv("PASSWORD_MIN_LENGTH", "8")),
    "otp_digits": int(os.getenv("OTP_LENGTH", "6")),
    "otp_expiry_minutes": int(os.getenv("OTP_EXPIRE_MINUTES", "10")),
    "max_otp_attempts": int(os.getenv("OTP_MAX_ATTEMPTS", "5")),
    "resend_cooldown_seconds": int(os.getenv("OTP_RESEND_COOLDOWN_SECONDS", "60")),
    "max_resends_per_hour": int(os.getenv("OTP_MAX_RESENDS_PER_HOUR", "5")),
}
