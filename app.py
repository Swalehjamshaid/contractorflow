import os, secrets, logging, re, smtplib, ssl, json
import urllib.request
import urllib.error
import base64
import urllib.parse
from io import BytesIO
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter
import config
from datetime import datetime, timedelta
from email.message import EmailMessage
from email.utils import parseaddr
from typing import Optional
from pathlib import Path
from fastapi import FastAPI, Request, Form, Depends, HTTPException, UploadFile, File
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware
from sqlalchemy import create_engine, String, Integer, DateTime, ForeignKey, Boolean, Text, Float, LargeBinary, select, func, text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker, Session
from pwdlib import PasswordHash

# Railway-friendly logging; never log SMTP credentials or OTP values.
logging.basicConfig(level=os.getenv('LOG_LEVEL', 'INFO').upper())

logger = logging.getLogger('contractorflow')
APP_NAME = config.APP_NAME
DATABASE_URL = os.getenv('DATABASE_URL', '').strip()
if not DATABASE_URL:
    if os.getenv('APP_ENV', '').lower() == 'production':
        raise RuntimeError('DATABASE_URL is required in production. Configure Railway PostgreSQL.')
    DATABASE_URL = 'sqlite:///./contractorflow.db'
if DATABASE_URL.startswith('postgres://'):
    DATABASE_URL = DATABASE_URL.replace('postgres://', 'postgresql://', 1)
if DATABASE_URL.startswith('postgresql://'):
    DATABASE_URL = DATABASE_URL.replace('postgresql://', 'postgresql+psycopg://', 1)
engine = create_engine(
    DATABASE_URL,
    connect_args={'check_same_thread': False} if DATABASE_URL.startswith('sqlite') else {},
    pool_pre_ping=True,
)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
password_hash = PasswordHash.recommended()
app = FastAPI(title=APP_NAME)
app.add_middleware(
    SessionMiddleware,
    secret_key=os.getenv('SECRET_KEY', 'dev-only-change-this-secret-key-please'),
    https_only=os.getenv('APP_ENV') == 'production',
    same_site='lax',
)
BASE_DIR = Path(__file__).resolve().parent

# Ensure directories exist before Starlette mounts them. StaticFiles raises
# RuntimeError during import if the directory is missing on Railway.
TEMPLATES_DIR = BASE_DIR / 'templates'
STATIC_DIR = BASE_DIR / 'static'
TEMPLATES_DIR.mkdir(parents=True, exist_ok=True)
STATIC_DIR.mkdir(parents=True, exist_ok=True)

templates = Jinja2Templates(directory=str(TEMPLATES_DIR))
UPLOAD_DIR = Path(os.getenv('UPLOAD_DIR', str(BASE_DIR / 'uploads'))).expanduser()
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
app.mount('/static', StaticFiles(directory=str(STATIC_DIR), check_dir=False), name='static')
app.mount('/uploads', StaticFiles(directory=str(UPLOAD_DIR), check_dir=False), name='uploads')
ROLES = ['owner_admin', 'operations_manager', 'project_manager', 'site_supervisor', 'estimator', 'finance']
ROLE_LABELS = {
    'owner_admin': 'Owner / Admin',
    'operations_manager': 'Operations Manager',
    'project_manager': 'Project Manager',
    'site_supervisor': 'Site Supervisor',
    'estimator': 'Estimator',
    'finance': 'Finance',
}


class Base(DeclarativeBase):
    pass


class Company(Base):
    __tablename__ = 'companies'
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(180))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class User(Base):
    __tablename__ = 'users'
    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey('companies.id'), index=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(40), default='site_supervisor')
    verified: Mapped[bool] = mapped_column(Boolean, default=False)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    verify_token: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    verify_expires: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    full_name: Mapped[str] = mapped_column(String(180), default='')
    verification_code_hash: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    verification_expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    otp_last_sent_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    otp_window_started_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    otp_sent_count: Mapped[int] = mapped_column(Integer, default=0)
    otp_attempts: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class Project(Base):
    __tablename__ = 'projects'
    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey('companies.id'), index=True)
    name: Mapped[str] = mapped_column(String(200))
    client: Mapped[str] = mapped_column(String(180), default='')
    address: Mapped[str] = mapped_column(String(300), default='')
    budget: Mapped[float] = mapped_column(Float, default=0)
    status: Mapped[str] = mapped_column(String(30), default='active')
    start_date: Mapped[str] = mapped_column(String(30), default='')
    end_date: Mapped[str] = mapped_column(String(30), default='')
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class Task(Base):
    __tablename__ = 'tasks'
    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey('companies.id'), index=True)
    project_id: Mapped[Optional[int]] = mapped_column(ForeignKey('projects.id'), nullable=True)
    created_by: Mapped[int] = mapped_column(ForeignKey('users.id'))
    assigned_to: Mapped[Optional[int]] = mapped_column(ForeignKey('users.id'), nullable=True)
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text, default='')
    status: Mapped[str] = mapped_column(String(30), default='open')
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class DailyReport(Base):
    __tablename__ = 'daily_reports'
    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey('companies.id'), index=True)
    project_id: Mapped[int] = mapped_column(ForeignKey('projects.id'))
    report_date: Mapped[str] = mapped_column(String(30))
    weather: Mapped[str] = mapped_column(String(100), default='')
    work_done: Mapped[str] = mapped_column(Text)
    labor_hours: Mapped[float] = mapped_column(Float, default=0)
    materials: Mapped[str] = mapped_column(Text, default='')
    equipment: Mapped[str] = mapped_column(Text, default='')
    photo_name: Mapped[str] = mapped_column(String(255), default='')
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class ReportAttachment(Base):
    __tablename__ = 'report_attachments'
    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey('companies.id'), index=True)
    report_id: Mapped[int] = mapped_column(ForeignKey('daily_reports.id', ondelete='CASCADE'), index=True)
    filename: Mapped[str] = mapped_column(String(255))
    content_type: Mapped[str] = mapped_column(String(120), default='application/octet-stream')
    data: Mapped[bytes] = mapped_column(LargeBinary)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class ChangeOrder(Base):
    __tablename__ = 'change_orders'
    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey('companies.id'), index=True)
    project_id: Mapped[int] = mapped_column(ForeignKey('projects.id'))
    title: Mapped[str] = mapped_column(String(200))
    details: Mapped[str] = mapped_column(Text, default='')
    amount: Mapped[float] = mapped_column(Float, default=0)
    status: Mapped[str] = mapped_column(String(30), default='pending')
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class Invoice(Base):
    __tablename__ = 'invoices'
    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey('companies.id'), index=True)
    project_id: Mapped[int] = mapped_column(ForeignKey('projects.id'))
    invoice_number: Mapped[str] = mapped_column(String(60))
    description: Mapped[str] = mapped_column(Text, default='')
    amount: Mapped[float] = mapped_column(Float, default=0)
    due_date: Mapped[str] = mapped_column(String(30), default='')
    status: Mapped[str] = mapped_column(String(30), default='unpaid')
    quickbooks_invoice_id: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class Payment(Base):
    __tablename__ = 'payments'
    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey('companies.id'), index=True)
    invoice_id: Mapped[int] = mapped_column(ForeignKey('invoices.id'))
    amount: Mapped[float] = mapped_column(Float, default=0)
    paid_date: Mapped[str] = mapped_column(String(30), default='')
    method: Mapped[str] = mapped_column(String(80), default=''); note: Mapped[str] = mapped_column(Text, default='')


class Expense(Base):
    __tablename__ = 'expenses'
    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey('companies.id'), index=True)
    project_id: Mapped[int] = mapped_column(ForeignKey('projects.id'))
    category: Mapped[str] = mapped_column(String(100))
    description: Mapped[str] = mapped_column(Text, default='')
    amount: Mapped[float] = mapped_column(Float, default=0)
    expense_date: Mapped[str] = mapped_column(String(30), default='')


# Safe, additive schema repair for databases created by earlier ContractorFlow
# versions. create_all() creates missing tables but does not add columns to
# existing tables. This migration adds only missing model columns; it never

# drops tables, truncates rows, or overwrites existing values.
from sqlalchemy import inspect
from sqlalchemy.sql.sqltypes import Integer as SAInteger, Float as SAFloat, Boolean as SABoolean, String as SAString, Text as SAText, DateTime as SADateTime


def _migration_default(column):
    # Defaults are used only when adding a NOT NULL column to a populated table.
    if isinstance(column.type, SABoolean):
        return 'FALSE' if engine.dialect.name == 'postgresql' else '0'
    if isinstance(column.type, (SAInteger, SAFloat)):
        return '0'
    if isinstance(column.type, (SAString, SAText)):
        return "''"
    # Date/time fields are nullable when added to legacy tables.
    return None



class AIWorkDraft(Base):
    __tablename__ = 'ai_work_drafts'
    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey('companies.id'), index=True)
    created_by: Mapped[int] = mapped_column(ForeignKey('users.id'))
    module: Mapped[str] = mapped_column(String(60), index=True)
    prompt: Mapped[str] = mapped_column(Text)
    result_json: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(30), default='pending', index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    reviewed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)


class Estimate(Base):
    __tablename__ = 'estimates'
    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey('companies.id'), index=True)
    project_id: Mapped[Optional[int]] = mapped_column(ForeignKey('projects.id'), nullable=True)
    title: Mapped[str] = mapped_column(String(200))
    scope: Mapped[str] = mapped_column(Text, default='')
    line_items_json: Mapped[str] = mapped_column(Text, default='[]')
    subtotal: Mapped[float] = mapped_column(Float, default=0)
    contingency_pct: Mapped[float] = mapped_column(Float, default=0)
    total: Mapped[float] = mapped_column(Float, default=0)
    status: Mapped[str] = mapped_column(String(30), default='draft')
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class ScheduleItem(Base):
    __tablename__ = 'schedule_items'
    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey('companies.id'), index=True)
    project_id: Mapped[int] = mapped_column(ForeignKey('projects.id'), index=True)
    title: Mapped[str] = mapped_column(String(200))
    start_date: Mapped[str] = mapped_column(String(30))
    end_date: Mapped[str] = mapped_column(String(30))
    progress: Mapped[float] = mapped_column(Float, default=0)
    predecessor: Mapped[str] = mapped_column(String(200), default='')
    assigned_to: Mapped[str] = mapped_column(String(180), default='')
    status: Mapped[str] = mapped_column(String(30), default='planned')
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class Subcontractor(Base):
    __tablename__ = 'subcontractors'
    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey('companies.id'), index=True)
    name: Mapped[str] = mapped_column(String(180))
    trade: Mapped[str] = mapped_column(String(120), default='')
    contact_name: Mapped[str] = mapped_column(String(180), default='')
    email: Mapped[str] = mapped_column(String(255), default='')
    phone: Mapped[str] = mapped_column(String(80), default='')
    license_number: Mapped[str] = mapped_column(String(120), default='')
    insurance_expiry: Mapped[str] = mapped_column(String(30), default='')
    status: Mapped[str] = mapped_column(String(30), default='active')
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class ClientPortalAccess(Base):
    __tablename__ = 'client_portal_access'
    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey('companies.id'), index=True)
    project_id: Mapped[int] = mapped_column(ForeignKey('projects.id'), index=True)
    client_email: Mapped[str] = mapped_column(String(255), index=True)
    token_hash: Mapped[str] = mapped_column(String(128), unique=True, index=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class QuickBooksConnection(Base):
    __tablename__ = 'quickbooks_connections'
    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey('companies.id'), unique=True, index=True)
    realm_id: Mapped[str] = mapped_column(String(120))
    access_token: Mapped[str] = mapped_column(Text)
    refresh_token: Mapped[str] = mapped_column(Text)
    expires_at: Mapped[datetime] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

# Create tables only after every SQLAlchemy model has been declared.
# This ensures ai_work_drafts is included on a fresh database.
Base.metadata.create_all(engine)


def _repair_existing_schema():
    inspector = inspect(engine)
    with engine.begin() as conn:
        for table in Base.metadata.sorted_tables:
            if not inspector.has_table(table.name):
                continue
            existing = {item['name'] for item in inspect(conn).get_columns(table.name)}
            for column in table.columns:
                if column.name in existing or column.primary_key:
                    continue
                type_sql = column.type.compile(dialect=engine.dialect)
                # Legacy rows cannot safely be assigned a company/project/user
                # foreign key. Add those columns nullable; new writes still set them.
                is_foreign_key = bool(list(column.foreign_keys))
                nullable = column.nullable or is_foreign_key
                definition = f'"{column.name}" {type_sql}'
                default_sql = _migration_default(column)
                if not nullable and default_sql is not None:
                    definition += f' NOT NULL DEFAULT {default_sql}'
                elif nullable:
                    definition += ' NULL'
                conn.execute(text(f'ALTER TABLE "{table.name}" ADD COLUMN {definition}'))
                logger.warning('Added missing database column %s.%s; existing rows were preserved.', table.name, column.name)


_repair_existing_schema()


def db():
    s = SessionLocal()
    try:
        yield s
    finally:
        s.close()


def current_user(request, s):
    uid = request.session.get('uid')
    u = s.get(User, uid) if uid else None
    return u if u and u.active and u.verified else None


def require_user(request, s):
    u = current_user(request, s)
    if not u:
        raise HTTPException(401, 'Please sign in with a verified account.')
    return u


def _resolve_smtp_from(smtp_user: str) -> str:
    """Resolve the verified sender address and optional display name."""
    candidate = (
        os.getenv('EMAIL_FROM', '').strip()
        or os.getenv('SMTP_FROM', '').strip()
        or smtp_user
    )
    display_name, addr = parseaddr(candidate)
    if not addr:
        addr = smtp_user
    sender_name = os.getenv('SMTP_FROM_NAME', '').strip()
    if sender_name:
        display_name = sender_name
    return f"{display_name} <{addr}>" if display_name else addr


def _brevo_api_send_message(msg: EmailMessage, recipient: str) -> bool:
    """Send an EmailMessage through Brevo's HTTPS API (port 443)."""
    api_key = os.getenv('BREVO_API_KEY', '').strip()
    api_url = os.getenv(
        'BREVO_API_URL',
        'https://api.brevo.com/v3/smtp/email'
    ).strip()
    recipient = (recipient or '').strip()

    if not api_key or not recipient:
        logger.error(
            "Brevo API configuration incomplete: api_key_configured=%s "
            "recipient_configured=%s",
            bool(api_key), bool(recipient)
        )
        return False

    # EMAIL_FROM may be either "Name <email@example.com>" or just an address.
    sender_value = (
        os.getenv('EMAIL_FROM', '').strip()
        or os.getenv('SMTP_FROM', '').strip()
        or os.getenv('SMTP_USER', '').strip()
    )
    sender_name, sender_email = parseaddr(sender_value)
    if not sender_email:
        logger.error("Brevo API configuration error: EMAIL_FROM is not a valid email address")
        return False

    # Extract plain-text and HTML alternatives from the EmailMessage.
    text_content = ''
    html_content = ''
    if msg.is_multipart():
        for part in msg.walk():
            if part.get_content_maintype() != 'text':
                continue
            try:
                content = part.get_content()
            except Exception:
                continue
            if part.get_content_subtype() == 'html':
                html_content = content
            elif part.get_content_subtype() == 'plain':
                text_content = content
    else:
        try:
            content = msg.get_content()
        except Exception:
            content = str(msg)
        if msg.get_content_subtype() == 'html':
            html_content = content
        else:
            text_content = content

    payload = {
        'sender': {'email': sender_email},
        'to': [{'email': recipient}],
        'subject': str(msg.get('Subject', 'ContractorFlow notification')),
    }
    if sender_name:
        payload['sender']['name'] = sender_name
    if html_content:
        payload['htmlContent'] = html_content
    if text_content:
        payload['textContent'] = text_content
    if not html_content and not text_content:
        payload['textContent'] = 'ContractorFlow notification'

    request = urllib.request.Request(
        api_url,
        data=json.dumps(payload).encode('utf-8'),
        headers={
            'api-key': api_key,
            'accept': 'application/json',
            'content-type': 'application/json',
        },
        method='POST',
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            response_body = response.read().decode('utf-8', errors='replace')
            if 200 <= response.status < 300:
                logger.info(
                    "Brevo API accepted email: status=%s recipient=%s",
                    response.status, recipient
                )
                return True
            logger.error("Brevo API returned unexpected status: %s", response.status)
            return False
    except urllib.error.HTTPError as error:
        # Do not log request headers or API key.
        response_body = error.read().decode('utf-8', errors='replace')
        logger.error(
            "Brevo API rejected email: status=%s response=%s",
            error.code, response_body[:1000]
        )
        return False
    except Exception as error:
        logger.exception("Brevo API delivery failed: error=%s", type(error).__name__)
        return False


def _smtp_send_message(msg: EmailMessage, recipient: str) -> bool:
    """Send using Brevo HTTPS API or a configured SMTP provider."""
    provider = os.getenv('EMAIL_PROVIDER', config.EMAIL_PROVIDER).strip().lower()

    # IMPORTANT: brevo_api must never enter SMTP configuration validation.
    if provider in {'brevo_api', 'brevo-api', 'api'}:
        return _brevo_api_send_message(msg, recipient)

    default_host = 'smtp-relay.brevo.com' if provider == 'brevo' else ''
    host = os.getenv('SMTP_HOST', default_host).strip()
    smtp_user = os.getenv('SMTP_USER', '').strip()
    # Do not strip internal spaces: provider-issued credentials must be used as supplied.
    smtp_password = os.getenv('SMTP_PASSWORD', '').strip()
    recipient = recipient.strip()

    if not host or not smtp_user or not smtp_password or not recipient:
        logger.error(
            "SMTP configuration incomplete: provider=%s host_configured=%s "
            "user_configured=%s password_configured=%s recipient_configured=%s",
            provider, bool(host), bool(smtp_user), bool(smtp_password), bool(recipient),
        )
        return False

    from_header = _resolve_smtp_from(smtp_user)
    if msg.get('From'):
        msg.replace_header('From', from_header)
    else:
        msg['From'] = from_header
    if msg.get('To'):
        msg.replace_header('To', recipient)
    else:
        msg['To'] = recipient

    try:
        port = int(os.getenv('SMTP_PORT', '587').strip() or '587')
    except ValueError:
        logger.error('SMTP configuration error: SMTP_PORT must be an integer')
        return False

    use_ssl = os.getenv('SMTP_USE_SSL', 'false').strip().lower() in {'1', 'true', 'yes', 'on'}
    use_tls = os.getenv('SMTP_USE_TLS', 'true').strip().lower() in {'1', 'true', 'yes', 'on'}
    context = ssl.create_default_context()

    try:
        if use_ssl:
            with smtplib.SMTP_SSL(host, port, timeout=30, context=context) as server:
                server.ehlo()
                server.login(smtp_user, smtp_password)
                refused = server.send_message(msg)
        else:
            with smtplib.SMTP(host, port, timeout=30) as server:
                server.ehlo()
                if use_tls:
                    server.starttls(context=context)
                    server.ehlo()
                server.login(smtp_user, smtp_password)
                refused = server.send_message(msg)

        if refused:
            logger.error('SMTP recipient refused: %s', ', '.join(refused.keys()))
            return False
        logger.info('SMTP provider accepted email: provider=%s host=%s recipient=%s', provider, host, recipient)
        return True
    except smtplib.SMTPAuthenticationError as error:
        response = error.smtp_error.decode(errors='replace') if isinstance(error.smtp_error, bytes) else str(error.smtp_error)
        logger.error('SMTP authentication failed: provider=%s code=%s response=%s', provider, error.smtp_code, response)
        return False
    except smtplib.SMTPRecipientsRefused as error:
        logger.error('SMTP recipient refused: %s', error.recipients)
        return False
    except Exception as error:
        logger.exception('SMTP delivery failed: provider=%s host=%s error=%s', provider, host, type(error).__name__)
        return False


def send_email(to_email, subject, body):
    """Send a plain-text application email, such as a team invitation."""
    msg = EmailMessage()
    msg["Subject"] = subject
    msg.set_content(body)
    return _smtp_send_message(msg, to_email)


def _env_bool(name: str, default: bool = False) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def email_verification_enabled() -> bool:
    return _env_bool(
        "EMAIL_VERIFICATION_ENABLED",
        bool(getattr(config, "EMAIL_VERIFICATION_ENABLED", True)),
    )


def generate_otp():
    digits = int(os.getenv("OTP_LENGTH", str(config.AUTH.get("otp_digits", 6))))
    if not 4 <= digits <= 8:
        raise RuntimeError("OTP_LENGTH must be between 4 and 8.")
    return str(secrets.randbelow(10 ** digits)).zfill(digits)


def send_otp_email(to_email, code):
    """Send the six-digit email-verification code using the configured email provider."""
    subject = f"{APP_NAME} email verification code"
    expiry = int(os.getenv("OTP_EXPIRE_MINUTES", str(config.AUTH.get("otp_expiry_minutes", 10))))
    body = f"""Welcome to {APP_NAME}.

Your email verification code is: {code}

This code expires in {expiry} minutes. If you did not request this account, you can ignore this email.
For your security, never share this code with anyone."""

    msg = EmailMessage()
    msg["Subject"] = subject
    msg.set_content(body)
    msg.add_alternative(
        f"""<html><body style="font-family:Arial,sans-serif;color:#172033">
 <div style="max-width:520px;margin:auto;padding:28px;border:1px solid #e5e7eb;border-radius:12px">
 <h2>{APP_NAME}</h2><p>Use this code to verify your email address:</p>
 <div style="font-size:32px;letter-spacing:8px;font-weight:bold;padding:18px;background:#f3f6fa;text-align:center">{code}</div>
 <p>This code expires in {expiry} minutes.</p><p>If you did not request this account, ignore this email. Never share this code.</p>
 </div></body></html>""",
        subtype="html",
    )
    return _smtp_send_message(msg, to_email)


def issue_otp(u, s):
    now = datetime.utcnow()
    cooldown = int(os.getenv("OTP_RESEND_COOLDOWN_SECONDS", str(config.AUTH.get("resend_cooldown_seconds", 60))))
    hourly_max = int(os.getenv("OTP_MAX_RESENDS_PER_HOUR", str(config.AUTH.get("max_resends_per_hour", 5))))
    if u.otp_last_sent_at and (now - u.otp_last_sent_at).total_seconds() < cooldown:
        raise HTTPException(429, f"Please wait {cooldown} seconds before requesting another code.")
    if not u.otp_window_started_at or (now - u.otp_window_started_at).total_seconds() >= 3600:
        u.otp_window_started_at = now
        u.otp_sent_count = 0
    if (u.otp_sent_count or 0) >= hourly_max:
        raise HTTPException(429, "Verification resend limit reached. Try again later.")
    code = generate_otp()
    u.verification_code_hash = password_hash.hash(code)
    expiry_minutes = int(os.getenv("OTP_EXPIRE_MINUTES", str(config.AUTH.get("otp_expiry_minutes", 10))))
    u.verification_expires_at = now + timedelta(minutes=expiry_minutes)
    u.otp_last_sent_at = now
    u.otp_sent_count = (u.otp_sent_count or 0) + 1
    u.otp_attempts = 0
    s.commit()
    return code


def public_base_url(request):
    configured = (config.PUBLIC_BASE_URL or os.getenv('PUBLIC_BASE_URL', '').strip().rstrip('/'))
    return configured or str(request.base_url).rstrip('/')


def page(request, name, **ctx):
    return templates.TemplateResponse(name, {'request': request, 'app_name': APP_NAME, 'role_labels': ROLE_LABELS, **ctx})


def project_for(s, u, pid):
    p = s.get(Project, pid)
    if not p or p.company_id != u.company_id:
        raise HTTPException(404, 'Project not found')
    return p



AI_MODULES = {
    'project': 'Create a construction project setup draft with project name, client, location, budget_usd, start_date, target_end_date, scope, assumptions, and missing_information.',
    'estimate': 'Create a preliminary construction cost estimate with line items, quantities, unit assumptions, labour, materials, equipment, subcontractors, contingency, total_usd, exclusions, and assumptions. Do not invent local supplier quotes. If the user explicitly supplies a valid existing project_id and asks to save/create the estimate, include actions with one create_estimate action containing project_id, title, scope, contingency_pct and line_items array of description, quantity, unit_price.',
    'tasks': 'Create a construction work breakdown structure with tasks, phases, suggested roles, dependencies, estimated durations, and milestones. Return an actions array of create_task objects only when the user provided an explicit project_id; include project_id, title and description.',
    'schedule': 'Create a proposed construction schedule with phases, dependencies, durations, milestones, risks, and assumptions. Dates are suggestions only. Return an actions array of create_schedule_item objects only when the user provided an explicit project_id and calendar dates; include project_id, title, start_date, end_date, predecessor, assigned_to.',
    'daily_report': 'Turn site notes into a structured daily construction report with date, weather, work completed, labour, materials, equipment, delays, safety observations, and follow-up actions.',
    'change_order': 'Prepare a change-order draft with requested scope, reason, cost impact estimate, schedule impact, exclusions, and approval checklist.',
    'financial_analysis': 'Analyse the supplied project financial information. Separate known figures from estimates, calculate budget variance where possible, and flag missing inputs. Never claim to be an accountant.',
    'management_report': 'Prepare a concise construction management report with progress, risks, delays, budget status, decisions required, and recommended next actions.',
    'chatbot': 'Answer the user conversationally as a US construction management assistant. Return JSON with keys answer, assumptions, missing_information, and suggested_next_steps. When the user explicitly requests that records be created, include an actions array using only supported action types create_task, create_expense, create_change_order, create_schedule_item. Each action must include a valid existing project_id from company context. Never create financial records from uncertain assumptions.'
}

def _company_ai_context(s: Session, u: User) -> dict:
    """Build a bounded, company-scoped snapshot for Groq. Never include secrets,
    password hashes, verification codes, private attachment bytes, or user emails."""
    projects = list(s.scalars(
        select(Project).where(Project.company_id == u.company_id)
        .order_by(Project.id.desc()).limit(30)
    ))
    tasks = list(s.scalars(
        select(Task).where(Task.company_id == u.company_id)
        .order_by(Task.id.desc()).limit(60)
    ))
    reports = list(s.scalars(
        select(DailyReport).where(DailyReport.company_id == u.company_id)
        .order_by(DailyReport.id.desc()).limit(30)
    ))
    changes = list(s.scalars(
        select(ChangeOrder).where(ChangeOrder.company_id == u.company_id)
        .order_by(ChangeOrder.id.desc()).limit(30)
    ))
    expenses = list(s.scalars(
        select(Expense).where(Expense.company_id == u.company_id)
        .order_by(Expense.id.desc()).limit(60)
    ))
    invoices = list(s.scalars(
        select(Invoice).where(Invoice.company_id == u.company_id)
        .order_by(Invoice.id.desc()).limit(40)
    ))
    payments = list(s.scalars(
        select(Payment).where(Payment.company_id == u.company_id)
        .order_by(Payment.id.desc()).limit(60)
    ))
    users = list(s.scalars(
        select(User).where(User.company_id == u.company_id, User.active == True)
        .order_by(User.id).limit(50)
    ))
    schedules = list(s.scalars(select(ScheduleItem).where(ScheduleItem.company_id == u.company_id).order_by(ScheduleItem.id.desc()).limit(50)))
    estimates = list(s.scalars(select(Estimate).where(Estimate.company_id == u.company_id).order_by(Estimate.id.desc()).limit(30)))
    subcontractors = list(s.scalars(select(Subcontractor).where(Subcontractor.company_id == u.company_id).order_by(Subcontractor.id.desc()).limit(50)))
    project_names = {p.id: p.name for p in projects}
    invoice_numbers = {i.id: i.invoice_number for i in invoices}
    total_budget = sum(float(p.budget or 0) for p in projects)
    total_expenses = sum(float(x.amount or 0) for x in expenses)
    total_invoiced = sum(float(x.amount or 0) for x in invoices)
    total_paid = sum(float(x.amount or 0) for x in payments)
    return {
        "currency": "USD",
        "company": (s.get(Company, u.company_id).name if s.get(Company, u.company_id) else ""),
        "current_user_role": u.role,
        "summary": {
            "projects_in_snapshot": len(projects),
            "tasks_in_snapshot": len(tasks),
            "daily_reports_in_snapshot": len(reports),
            "change_orders_in_snapshot": len(changes),
            "expenses_in_snapshot": len(expenses),
            "invoices_in_snapshot": len(invoices),
            "payments_in_snapshot": len(payments),
            "schedule_items_in_snapshot": len(schedules),
            "estimates_in_snapshot": len(estimates),
            "subcontractors_in_snapshot": len(subcontractors),
            "active_team_members_in_snapshot": len(users),
            "project_budgets_usd": round(total_budget, 2),
            "expenses_usd": round(total_expenses, 2),
            "invoiced_usd": round(total_invoiced, 2),
            "payments_usd": round(total_paid, 2),
            "invoice_balance_usd": round(total_invoiced - total_paid, 2),
        },
        "projects": [
            {"id": p.id, "name": p.name, "client": p.client, "location": p.address,
             "budget_usd": p.budget, "status": p.status,
             "start_date": p.start_date, "target_end_date": p.end_date}
            for p in projects
        ],
        "tasks": [
            {"id": t.id, "project": project_names.get(t.project_id, "Unassigned"),
             "title": t.title, "description": t.description, "status": t.status,
             "assigned_to_user_id": t.assigned_to}
            for t in tasks
        ],
        "daily_site_reports": [
            {"id": r.id, "project": project_names.get(r.project_id, f"Project #{r.project_id}"),
             "date": r.report_date, "weather": r.weather, "work_completed": r.work_done,
             "labor_hours": r.labor_hours, "materials": r.materials, "equipment": r.equipment}
            for r in reports
        ],
        "change_orders": [
            {"id": c.id, "project": project_names.get(c.project_id, f"Project #{c.project_id}"),
             "title": c.title, "details": c.details, "amount_usd": c.amount, "status": c.status}
            for c in changes
        ],
        "expenses": [
            {"id": e.id, "project": project_names.get(e.project_id, f"Project #{e.project_id}"),
             "category": e.category, "description": e.description,
             "amount_usd": e.amount, "date": e.expense_date}
            for e in expenses
        ],
        "invoices": [
            {"id": i.id, "project": project_names.get(i.project_id, f"Project #{i.project_id}"),
             "invoice_number": i.invoice_number, "description": i.description,
             "amount_usd": i.amount, "due_date": i.due_date, "status": i.status}
            for i in invoices
        ],
        "payments": [
            {"id": p.id, "invoice_number": invoice_numbers.get(p.invoice_id, f"Invoice #{p.invoice_id}"),
             "amount_usd": p.amount, "paid_date": p.paid_date, "method": p.method, "note": p.note}
            for p in payments
        ],
        "schedule_items": [{"id": x.id, "project": project_names.get(x.project_id, ""), "title": x.title, "start_date": x.start_date, "end_date": x.end_date, "progress_pct": x.progress, "status": x.status, "predecessor": x.predecessor} for x in schedules],
        "estimates": [{"id": x.id, "title": x.title, "project": project_names.get(x.project_id, ""), "subtotal_usd": x.subtotal, "contingency_pct": x.contingency_pct, "total_usd": x.total, "status": x.status} for x in estimates],
        "subcontractors": [{"id": x.id, "name": x.name, "trade": x.trade, "status": x.status, "insurance_expiry": x.insurance_expiry} for x in subcontractors],
        "team": [
            {"user_id": member.id, "role": member.role, "name": member.full_name}
            for member in users
        ],
        "context_limits": "Lists are recent bounded snapshots, not necessarily the complete company history.",
    }


def _ai_prompt_with_company_context(s: Session, u: User, module: str, prompt: str) -> str:
    context = _company_ai_context(s, u)
    return (
        "Use the following live ContractorFlow company data as the primary source of truth. "
        "Do not invent or silently fill missing records. Clearly separate recorded facts, "
        "calculations, assumptions, and recommendations. If a relevant dataset is absent "
        "from this bounded snapshot, say that it is not available in the supplied context. "
        "Do not expose personal emails, credentials, authentication data, or attachment contents. "
        "Never write to or claim to have changed the database. Return a reviewable draft only.\n\n"
        "COMPANY CONTEXT JSON:\n" +
        json.dumps(context, ensure_ascii=False, default=str)[:30000] +
        "\n\nWORKFLOW: " + module +
        "\nUSER REQUEST:\n" + prompt[:12000]
    )


def _clean_secret_env(name: str) -> str:
    """Read a Railway secret without accidentally retaining copied quote marks."""
    value = os.getenv(name, '').strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
        value = value[1:-1].strip()
    return value


def groq_generate(module: str, user_prompt: str) -> dict:
    # Railway variable values should be entered without quotes. This also
    # tolerates a value pasted with one matching pair of quote characters.
    api_key = _clean_secret_env('GROQ_API_KEY')
    if not api_key:
        raise HTTPException(503, 'Groq is not configured. Add GROQ_API_KEY in Railway Variables.')
    if module not in AI_MODULES:
        raise HTTPException(400, 'Unsupported AI module.')

    model_name = _clean_secret_env('GROQ_MODEL') or 'openai/gpt-oss-120b'
    system_text = (
        "You are ContractorFlow, an assistant for US construction contractors. "
        "Return valid JSON only, with a top-level object. Do not fabricate facts, "
        "prices, code requirements, permits, approvals, or supplier quotes. "
        "Mark assumptions and missing information clearly. Treat output as a draft "
        "requiring human review. Use USD for money unless the user says otherwise. "
        + AI_MODULES[module]
    )
    payload = {
        'model': model_name,
        'temperature': 0.2,
        'response_format': {'type': 'json_object'},
        'messages': [
            {'role': 'system', 'content': system_text},
            {'role': 'user', 'content': user_prompt[:18000]}
        ]
    }
    request = urllib.request.Request(
        'https://api.groq.com/openai/v1/chat/completions',
        data=json.dumps(payload).encode('utf-8'),
        headers={
            'Authorization': f'Bearer {api_key}',
            'Content-Type': 'application/json',
            'Accept': 'application/json',
            'User-Agent': f'{APP_NAME}/Groq-integration'
        },
        method='POST'
    )
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            raw_body = response.read().decode('utf-8', errors='replace')
            data = json.loads(raw_body)
        content = data['choices'][0]['message']['content']
        parsed = json.loads(content)
        if not isinstance(parsed, dict):
            raise ValueError('Groq did not return a JSON object.')
        return parsed
    except urllib.error.HTTPError as exc:
        body = exc.read().decode('utf-8', errors='replace')[:1500]
        # The response body is useful for diagnosing 401/403. Never log the key.
        logger.error(
            'Groq API rejected request: status=%s model=%s response=%s',
            exc.code, model_name, body
        )
        if exc.code == 401:
            detail = 'Groq rejected the API key configured in Railway (HTTP 401). Check GROQ_API_KEY.'
        elif exc.code == 403:
            detail = (
                'Groq denied the request (HTTP 403). Check the Railway key belongs to '
                'the permitted Groq project and inspect the detailed Railway log.'
            )
        else:
            detail = f'Groq API request failed (HTTP {exc.code}). Check Railway logs for details.'
        raise HTTPException(502, detail)
    except (urllib.error.URLError, TimeoutError):
        logger.exception('Groq connection failed')
        raise HTTPException(502, 'Could not connect to Groq. Please try again.')
    except (KeyError, ValueError, json.JSONDecodeError):
        logger.exception('Invalid response from Groq')
        raise HTTPException(502, 'Groq returned an invalid response. Please retry.')

@app.get('/ai', response_class=HTMLResponse)
def ai_page(request: Request, s: Session = Depends(db)):
    u = require_user(request, s)
    drafts = list(s.scalars(
        select(AIWorkDraft).where(AIWorkDraft.company_id == u.company_id)
        .order_by(AIWorkDraft.id.desc()).limit(50)
    ))
    return page(request, 'ai.html', user=u, drafts=drafts, modules=AI_MODULES)

@app.post('/ai/generate')
def ai_generate(request: Request, module: str = Form(...), prompt: str = Form(...), s: Session = Depends(db)):
    u = require_user(request, s)
    if u.role not in ['owner_admin', 'operations_manager', 'project_manager', 'site_supervisor', 'estimator', 'finance']:
        raise HTTPException(403, 'Not permitted')
    prompt = prompt.strip()
    if len(prompt) < 10:
        raise HTTPException(400, 'Please provide more project information.')
    context_prompt = _ai_prompt_with_company_context(s, u, module, prompt)
    result = groq_generate(module, context_prompt)
    draft = AIWorkDraft(
        company_id=u.company_id, created_by=u.id, module=module,
        prompt=prompt, result_json=json.dumps(result, ensure_ascii=False, indent=2),
        status='pending'
    )
    s.add(draft)
    s.commit()
    return RedirectResponse(f'/ai?draft={draft.id}', 303)

@app.post('/ai/drafts/{draft_id}/review')
def ai_review_draft(draft_id: int, request: Request, decision: str = Form(...), s: Session = Depends(db)):
    u = require_user(request, s)
    draft = s.get(AIWorkDraft, draft_id)
    if not draft or draft.company_id != u.company_id:
        raise HTTPException(404, 'AI draft not found')
    if decision not in {'accepted', 'rejected'}:
        raise HTTPException(400, 'Invalid review decision.')
    if draft.status != 'pending':
        raise HTTPException(409, 'This draft has already been reviewed.')
    draft.status = decision
    draft.reviewed_at = datetime.utcnow()
    s.commit()
    return RedirectResponse('/ai?reviewed=1', 303)



@app.post('/ai/chat')
def ai_chat(request: Request, message: str = Form(...), s: Session = Depends(db)):
    u = require_user(request, s)
    message = message.strip()
    if len(message) < 2:
        raise HTTPException(400, 'Please enter a message.')
    context_prompt = _ai_prompt_with_company_context(s, u, 'chatbot', message)
    answer = groq_generate('chatbot', context_prompt)
    draft = AIWorkDraft(
        company_id=u.company_id, created_by=u.id, module='chatbot',
        prompt=message, result_json=json.dumps(answer, ensure_ascii=False, indent=2),
        status='pending'
    )
    s.add(draft)
    s.commit()
    return RedirectResponse(f'/ai?chat={draft.id}', 303)


@app.get('/health')
def health():
    return {'status': 'ok', 'service': 'contractorflow'}


@app.get('/ready')
def readiness(s: Session = Depends(db)):
    s.execute(select(1))
    return {'status': 'ready', 'database': 'connected'}


@app.get('/reports/excel')
def export_excel_report(request: Request, s: Session = Depends(db)):
    u = require_user(request, s)
    if not config.FEATURES.get('excel_reports', True):
        raise HTTPException(404, 'Excel reports are disabled in config.py')
    wb = Workbook()
    summary = wb.active
    summary.title = 'Executive Summary'
    projects = list(s.scalars(select(Project).where(Project.company_id == u.company_id).order_by(Project.id)))
    tasks = list(s.scalars(select(Task).where(Task.company_id == u.company_id).order_by(Task.id)))
    daily = list(s.scalars(select(DailyReport).where(DailyReport.company_id == u.company_id).order_by(DailyReport.id)))
    changes = list(s.scalars(select(ChangeOrder).where(ChangeOrder.company_id == u.company_id).order_by(ChangeOrder.id)))
    expenses = list(s.scalars(select(Expense).where(Expense.company_id == u.company_id).order_by(Expense.id)))
    invoices = list(s.scalars(select(Invoice).where(Invoice.company_id == u.company_id).order_by(Invoice.id)))
    payments = list(s.scalars(select(Payment).where(Payment.company_id == u.company_id).order_by(Payment.id)))
    users = list(s.scalars(select(User).where(User.company_id == u.company_id).order_by(User.id)))
    total_budget = sum(float(p.budget or 0) for p in projects)
    total_expenses = sum(float(x.amount or 0) for x in expenses)
    total_invoiced = sum(float(x.amount or 0) for x in invoices)
    total_paid = sum(float(x.amount or 0) for x in payments)
    summary_rows = [
        [config.EXCEL_REPORTS.get('title', 'ContractorFlow Report')],
        ['Company', s.get(Company, u.company_id).name if s.get(Company, u.company_id) else ''],
        ['Generated at', datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')],
        ['Currency', config.CURRENCY_CODE],
        [],
        ['Metric', 'Value'],
        ['Projects', len(projects)],
        ['Tasks', len(tasks)],
        ['Daily site reports', len(daily)],
        ['Change orders', len(changes)],
        ['Pending change orders', sum(1 for x in changes if x.status == 'pending')],
        ['Total project budgets', total_budget],
        ['Total expenses', total_expenses],
        ['Total invoiced', total_invoiced],
        ['Payments received', total_paid],
        ['Outstanding invoices', max(0, total_invoiced - total_paid)],
        ['Team members', len(users)],
    ]
    for row in summary_rows:
        summary.append(row)

    def add_sheet(title, headers, rows):
        ws = wb.create_sheet(title)
        ws.append(headers)
        for row in rows:
            ws.append(list(row))
        if config.EXCEL_REPORTS.get('freeze_headers', True):
            ws.freeze_panes = 'A2'
        if config.EXCEL_REPORTS.get('auto_filter', True) and ws.max_row > 1:
            ws.auto_filter.ref = ws.dimensions
        return ws

    add_sheet('Projects', ['ID', 'Project', 'Client', 'Address', 'Budget', 'Status', 'Start Date', 'End Date', 'Created At'],
              [(p.id, p.name, p.client, p.address, p.budget, p.status, p.start_date, p.end_date, p.created_at.strftime('%Y-%m-%d') if p.created_at else '') for p in projects])
    add_sheet('Tasks', ['ID', 'Project ID', 'Title', 'Description', 'Status', 'Created By', 'Assigned To', 'Created At'],
              [(t.id, t.project_id, t.title, t.description, t.status, t.created_by, t.assigned_to, t.created_at.strftime('%Y-%m-%d') if t.created_at else '') for t in tasks])
    add_sheet('Daily Reports', ['ID', 'Project ID', 'Date', 'Weather', 'Work Completed', 'Labour Hours', 'Materials', 'Equipment', 'Attachment'],
              [(x.id, x.project_id, x.report_date, x.weather, x.work_done, x.labor_hours, x.materials, x.equipment, x.photo_name) for x in daily])
    add_sheet('Change Orders', ['ID', 'Project ID', 'Title', 'Details', 'Amount', 'Status', 'Created At'],
              [(x.id, x.project_id, x.title, x.details, x.amount, x.status, x.created_at.strftime('%Y-%m-%d') if x.created_at else '') for x in changes])
    add_sheet('Expenses', ['ID', 'Project ID', 'Category', 'Description', 'Amount', 'Date'],
              [(x.id, x.project_id, x.category, x.description, x.amount, x.expense_date) for x in expenses])
    add_sheet('Invoices', ['ID', 'Project ID', 'Invoice Number', 'Description', 'Amount', 'Due Date', 'Status', 'Created At'],
              [(x.id, x.project_id, x.invoice_number, x.description, x.amount, x.due_date, x.status, x.created_at.strftime('%Y-%m-%d') if x.created_at else '') for x in invoices])
    add_sheet('Payments', ['ID', 'Invoice ID', 'Amount', 'Paid Date', 'Method', 'Note'],
              [(x.id, x.invoice_id, x.amount, x.paid_date, x.method, x.note) for x in payments])
    if config.EXCEL_REPORTS.get('include_team', True):
        add_sheet('Team', ['ID', 'Email', 'Role', 'Verified', 'Active', 'Joined'],
                  [(x.id, x.email, ROLE_LABELS.get(x.role, x.role), bool(x.verified), bool(x.active), x.created_at.strftime('%Y-%m-%d') if x.created_at else '') for x in users])
    for ws in wb.worksheets:
        ws.sheet_view.showGridLines = False
        for cell in ws[1]:
            cell.font = Font(bold=True, color='FFFFFF', size=12)
            cell.fill = PatternFill('solid', fgColor='17365D')
            cell.alignment = Alignment(vertical='center', wrap_text=True)
        ws.row_dimensions[1].height = 24
        for col in ws.columns:
            letter = get_column_letter(col[0].column)
            max_len = max((len(str(c.value)) if c.value is not None else 0) for c in col)
            ws.column_dimensions[letter].width = min(max(max_len + 2, 12), 48)
            for cell in col[1:]:
                cell.alignment = Alignment(vertical='top', wrap_text=True)
        if ws.title == 'Executive Summary':
            for cell in ws[1]:
                cell.font = Font(bold=True, size=16, color='FFFFFF')
                cell.fill = PatternFill('solid', fgColor='17365D')
            for row in range(7, ws.max_row + 1):
                ws.cell(row, 1).font = Font(bold=True, color='17365D')
        if ws.max_row > 1 and ws.title != 'Executive Summary':
            ws.auto_filter.ref = ws.dimensions
    output = BytesIO()
    wb.save(output)
    output.seek(0)
    from fastapi.responses import StreamingResponse
    filename = 'contractorflow-report-' + datetime.utcnow().strftime('%Y%m%d-%H%M%S') + '.xlsx'
    return StreamingResponse(
        output,
        media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        headers={'Content-Disposition': f'attachment; filename="{filename}"'},
    )


@app.get('/', response_class=HTMLResponse)
def home(request: Request, s: Session = Depends(db)):
    if current_user(request, s):
        return RedirectResponse('/dashboard', 303)
    return page(request, 'home.html')


@app.get('/register', response_class=HTMLResponse)
def register_page(request: Request):
    return page(request, 'register.html', error=None)


@app.post('/register', response_class=HTMLResponse)
def register(
    request: Request,
    company_name: str = Form(''),
    email: str = Form(...),
    password: str = Form(...),
    full_name: str = Form(''),
    company: str = Form(''),
    s: Session = Depends(db),
):
    email = email.strip().lower()
    company_name = (company_name or company).strip()
    full_name = full_name.strip()
    if not company_name:
        return page(request, 'register.html', error='Enter your company name.')
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        return page(request, 'register.html', error='Enter a valid email address.')
    if len(password) < int(config.AUTH.get("password_min_length", 8)):
        return page(request, 'register.html', error=f"Use a password with at least {config.AUTH.get('password_min_length', 8)} characters.")
    existing = s.scalar(select(User).where(func.lower(User.email) == email))
    if existing:
        if not existing.verified and existing.active and email_verification_enabled():
            try:
                code = issue_otp(existing, s)
            except HTTPException as e:
                return page(request, 'verify_email.html', email=email, error=str(e.detail), notice=None)
            if send_otp_email(email, code):
                logger.info("Verification OTP resent for existing pending account.")
                return RedirectResponse('/verify-email?email=' + email, 303)
            logger.error("OTP resend failed for existing pending account.")
            return page(request, 'verify_email.html', email=email, error='Email delivery failed. Check the configured email provider and try Resend code.', notice=None)
        return page(request, 'register.html', error='This email is already registered. Please sign in.')
    c = Company(name=company_name)
    s.add(c)
    s.flush()
    u = User(
        company_id=c.id,
        email=email,
        password_hash=password_hash.hash(password),
        role='owner_admin',
        verified=not email_verification_enabled(),
        active=True,
        full_name=full_name,
    )
    s.add(u)
    s.flush()
    if email_verification_enabled():
        try:
            code = issue_otp(u, s)
        except HTTPException as e:
            s.rollback()
            return page(request, 'register.html', error=e.detail)
        sent = send_otp_email(email, code)
        if not sent:
            return page(
                request,
                'message.html',
                title='Email delivery failed',
                message='Your account is pending verification, but the email provider did not accept the message. Check the configured email provider and use Resend code.',
                extra='',
                email=email,
            )
        return RedirectResponse('/verify-email?email=' + email, 303)
    return RedirectResponse('/login', 303)


@app.get('/verify-email', response_class=HTMLResponse)
def verify_email_page(request: Request, email: str = ''):
    return page(request, 'verify_email.html', email=email, error=None, notice=None)


@app.post('/verify-email', response_class=HTMLResponse)
def verify_email_form(request: Request, email: str = Form(...), code: str = Form(...), s: Session = Depends(db)):
    email = email.strip().lower()
    code = code.strip()
    u = s.scalar(select(User).where(func.lower(User.email) == email, User.active == True))
    if not u:
        return page(request, 'verify_email.html', email=email, error='Unable to verify this account. Check the email address or register again.', notice=None)
    if u.verified:
        return page(request, 'message.html', title='Already verified', message='This email address is already verified. You can sign in.', extra='')
    otp_digits = int(os.getenv("OTP_LENGTH", str(config.AUTH.get("otp_digits", 6))))
    if not re.fullmatch(rf"\d{{{otp_digits}}}", code):
        return page(request, 'verify_email.html', email=email, error=f'Enter the {otp_digits}-digit code.', notice=None)
    if not u.verification_code_hash or not u.verification_expires_at or u.verification_expires_at < datetime.utcnow():
        return page(request, 'verify_email.html', email=email, error='This code has expired. Request a new code.', notice=None)
    max_attempts = int(os.getenv("OTP_MAX_ATTEMPTS", str(config.AUTH.get("max_otp_attempts", 5))))
    if (u.otp_attempts or 0) >= max_attempts:
        return page(request, 'verify_email.html', email=email, error='Too many incorrect attempts. Request a new code.', notice=None)
    if not password_hash.verify(code, u.verification_code_hash):
        u.otp_attempts = (u.otp_attempts or 0) + 1
        s.commit()
        return page(request, 'verify_email.html', email=email, error='Incorrect verification code.', notice=None)
    u.verified = True
    u.verification_code_hash = None
    u.verification_expires_at = None
    u.otp_attempts = 0
    u.verify_token = None
    u.verify_expires = None
    s.commit()
    return page(request, 'message.html', title='Registration successful', message='Your email is verified and your ContractorFlow account is registered. You can now sign in.', extra='')


@app.post('/resend-verification', response_class=HTMLResponse)
def resend_verification(request: Request, email: str = Form(...), s: Session = Depends(db)):
    email = email.strip().lower()
    u = s.scalar(select(User).where(func.lower(User.email) == email, User.active == True))
    generic = 'If an active, unverified account exists for this email, a new verification code will be sent.'
    if not u or u.verified:
        return page(request, 'message.html', title='Check your email', message=generic, extra='')
    try:
        code = issue_otp(u, s)
    except HTTPException as e:
        return page(request, 'verify_email.html', email=email, error=str(e.detail), notice=None)
    if send_otp_email(email, code):
        return page(request, 'verify_email.html', email=email, error=None, notice='A new six-digit code has been sent.')
    return page(request, 'verify_email.html', email=email, error='Email delivery failed. Check the configured email provider and try again.', notice=None)


# Versioned JSON API for mobile/web clients. Codes are never returned by these endpoints.
from pydantic import BaseModel, EmailStr, Field


class RegisterPayload(BaseModel):
    full_name: str = Field(default="", max_length=180)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    company_name: str = Field(min_length=1, max_length=180)


class VerifyPayload(BaseModel):
    email: EmailStr
    code: str = Field(pattern=r"^\d{6}$")


class ResendPayload(BaseModel):
    email: EmailStr


@app.post('/api/v1/auth/register')
def api_register(payload: RegisterPayload, s: Session = Depends(db)):
    email = str(payload.email).lower()
    if s.scalar(select(User).where(func.lower(User.email) == email)):
        raise HTTPException(409, "Email is already registered or pending verification.")
    c = Company(name=payload.company_name.strip())
    s.add(c)
    s.flush()
    u = User(company_id=c.id, email=email, password_hash=password_hash.hash(payload.password), role='owner_admin', verified=not email_verification_enabled(), full_name=payload.full_name.strip())
    s.add(u)
    s.flush()
    if email_verification_enabled():
        code = issue_otp(u, s)
        if not send_otp_email(email, code):
            raise HTTPException(503, "Email delivery failed. Check the configured email provider and request a new code.")
        return {"message": "Verification code sent. Complete email verification to activate your account.", "email": email}
    return {"message": "Registration successful. Email verification is disabled.", "email": email}


@app.post('/api/v1/auth/verify-email')
def api_verify(payload: VerifyPayload, s: Session = Depends(db)):
    u = s.scalar(select(User).where(func.lower(User.email) == str(payload.email).lower()))
    if not u:
        raise HTTPException(400, "Invalid email or verification code.")
    if u.verified:
        raise HTTPException(409, "Email is already verified.")
    if not u.verification_code_hash or not u.verification_expires_at or u.verification_expires_at < datetime.utcnow():
        raise HTTPException(400, "Verification code expired. Request a new code.")
    if (u.otp_attempts or 0) >= int(os.getenv("OTP_MAX_ATTEMPTS", str(config.AUTH.get("max_otp_attempts", 5)))):
        raise HTTPException(429, "Too many incorrect attempts. Request a new code.")
    if not password_hash.verify(payload.code, u.verification_code_hash):
        u.otp_attempts = (u.otp_attempts or 0) + 1
        s.commit()
        raise HTTPException(400, "Invalid verification code.")
    u.verified = True
    u.verification_code_hash = None
    u.verification_expires_at = None
    u.otp_attempts = 0
    s.commit()
    return {"message": "User registered successfully", "is_verified": True}


@app.post('/api/v1/auth/resend-verification')
def api_resend(payload: ResendPayload, s: Session = Depends(db)):
    email = str(payload.email).lower()
    u = s.scalar(select(User).where(func.lower(User.email) == email))
    generic = {"message": "If an active, unverified account exists, a new verification code will be sent."}
    if not u or u.verified:
        return generic
    code = issue_otp(u, s)
    if not send_otp_email(email, code):
        raise HTTPException(503, "Email delivery failed. Check the configured email provider settings.")
    return generic


@app.get('/login', response_class=HTMLResponse)
def login_page(request: Request):
    return page(request, 'login.html', error=None)


@app.post('/login')
def login(request: Request, email: str = Form(...), password: str = Form(...), s: Session = Depends(db)):
    u = s.scalar(select(User).where(User.email == email.strip().lower()))
    if not u or not password_hash.verify(password, u.password_hash):
        return page(request, 'login.html', error='Incorrect email or password.')
    if not u.active:
        return page(request, 'login.html', error='Your account is disabled.')
    if not u.verified:
        return page(request, 'login.html', error='Please verify your email before signing in.')
    request.session.clear()
    request.session['uid'] = u.id
    return RedirectResponse('/dashboard', 303)


@app.post('/logout')
def logout(request: Request):
    request.session.clear()
    return RedirectResponse('/', 303)


@app.get('/dashboard', response_class=HTMLResponse)
def dashboard(request: Request, s: Session = Depends(db)):
    u = require_user(request, s)
    try:
        projects = list(s.scalars(select(Project).where(Project.company_id == u.company_id).order_by(Project.id.desc())))
        users = list(s.scalars(select(User).where(User.company_id == u.company_id, User.active == True)))
        totals = {
            'projects': len(projects),
            'tasks': s.scalar(select(func.count(Task.id)).where(Task.company_id == u.company_id)) or 0,
            'reports': s.scalar(select(func.count(DailyReport.id)).where(DailyReport.company_id == u.company_id)) or 0,
            'pending': s.scalar(select(func.count(ChangeOrder.id)).where(ChangeOrder.company_id == u.company_id, ChangeOrder.status == 'pending')) or 0,
            'invoiced': s.scalar(select(func.coalesce(func.sum(Invoice.amount), 0)).where(Invoice.company_id == u.company_id)) or 0,
            'expenses': s.scalar(select(func.coalesce(func.sum(Expense.amount), 0)).where(Expense.company_id == u.company_id)) or 0,
        }
        tasks = list(s.scalars(select(Task).where(Task.company_id == u.company_id).order_by(Task.id.desc()).limit(8)))
    except Exception:
        # Keep the user signed in and expose a useful server-side traceback.
        # Roll back the failed transaction before returning a safe dashboard state.
        logger.exception('Dashboard database query failed for company_id=%s', u.company_id)
        s.rollback()
        projects, users, tasks = [], [], []
        totals = {'projects': 0, 'tasks': 0, 'reports': 0, 'pending': 0, 'invoiced': 0, 'expenses': 0}
        notice = 'Some dashboard data could not be loaded. The error has been recorded for the administrator.'
        return page(request, 'dashboard.html', user=u, projects=projects, users=users, tasks=tasks, totals=totals, roles=ROLES, notice=notice)
    return page(request, 'dashboard.html', user=u, projects=projects, users=users, tasks=tasks, totals=totals, roles=ROLES)


@app.get('/projects', response_class=HTMLResponse)
def projects_page(request: Request, s: Session = Depends(db)):
    """Dedicated project list page; the navigation URL must support GET."""
    u = require_user(request, s)
    projects = list(
        s.scalars(
            select(Project)
            .where(Project.company_id == u.company_id)
            .order_by(Project.id.desc())
        )
    )
    return page(request, 'projects.html', user=u, projects=projects, roles=ROLES)


@app.get('/projects/{project_id}', response_class=HTMLResponse)
def project_detail_page(project_id: int, request: Request, s: Session = Depends(db)):
    u = require_user(request, s)
    project = project_for(s, u, project_id)
    estimates = list(s.scalars(select(Estimate).where(Estimate.company_id == u.company_id, Estimate.project_id == project_id).order_by(Estimate.created_at.desc())))
    tasks = list(s.scalars(select(Task).where(Task.company_id == u.company_id, Task.project_id == project_id).order_by(Task.id.desc())))
    schedule = list(s.scalars(select(ScheduleItem).where(ScheduleItem.company_id == u.company_id, ScheduleItem.project_id == project_id).order_by(ScheduleItem.start_date, ScheduleItem.id)))
    reports = list(s.scalars(select(DailyReport).where(DailyReport.company_id == u.company_id, DailyReport.project_id == project_id).order_by(DailyReport.report_date.desc()).limit(20)))
    changes = list(s.scalars(select(ChangeOrder).where(ChangeOrder.company_id == u.company_id, ChangeOrder.project_id == project_id).order_by(ChangeOrder.created_at.desc())))
    expenses = list(s.scalars(select(Expense).where(Expense.company_id == u.company_id, Expense.project_id == project_id).order_by(Expense.expense_date.desc())))
    invoices = list(s.scalars(select(Invoice).where(Invoice.company_id == u.company_id, Invoice.project_id == project_id).order_by(Invoice.created_at.desc())))
    drafts = list(s.scalars(select(AIWorkDraft).where(AIWorkDraft.company_id == u.company_id, AIWorkDraft.created_by == u.id, AIWorkDraft.module == 'estimate', AIWorkDraft.status == 'pending').order_by(AIWorkDraft.id.desc())))
    expenses_total = sum(float(x.amount or 0) for x in expenses)
    approved_estimate = next((x for x in estimates if x.status == 'accepted'), None)
    budget_basis = float(project.budget or 0) or (float(approved_estimate.total) if approved_estimate else 0)
    return page(request, 'project_detail.html', user=u, project=project, estimates=estimates, tasks=tasks, schedule=schedule, reports=reports, changes=changes, expenses=expenses, invoices=invoices, drafts=drafts, expenses_total=expenses_total, budget_basis=budget_basis)


@app.post('/projects/{project_id}/ai-estimate')
def generate_project_ai_estimate(project_id: int, request: Request, scope: str = Form(...), project_type: str = Form(''), area_sqft: float = Form(0), quality_level: str = Form('standard'), contingency_pct: float = Form(10), s: Session = Depends(db)):
    u = require_user(request, s)
    if u.role not in {'owner_admin', 'operations_manager', 'project_manager', 'estimator'}:
        raise HTTPException(403, 'Your role cannot generate project estimates.')
    project = project_for(s, u, project_id)
    if not scope.strip() or len(scope.strip()) < 20:
        raise HTTPException(400, 'Please provide at least 20 characters describing the project scope.')
    if area_sqft < 0 or not 0 <= contingency_pct <= 100:
        raise HTTPException(400, 'Check the project area and contingency percentage.')
    prompt = (
        f"Prepare a preliminary itemized construction estimate for EXISTING project_id={project.id}. "
        f"Project name: {project.name}. Client: {project.client}. Location: {project.address}. "
        f"Project type: {project_type or 'Not supplied'}. Approximate area: {area_sqft} square feet. "
        f"Quality level: {quality_level}. Scope supplied by user: {scope.strip()}. "
        f"Contingency requested: {contingency_pct}%. Use USD. "
        "Return assumptions, missing_information, exclusions, pricing_basis and a clear warning that local supplier/labour quotes must be verified. "
        "Include exactly one action in actions: {type:create_estimate, project_id:<the supplied id>, title, scope, contingency_pct, line_items:[{description,quantity,unit_price}]}. "
        "Use defensible preliminary allowances only where inputs support them; mark assumptions. Do not claim live market pricing or code compliance."
    )
    result = groq_generate('estimate', _ai_prompt_with_company_context(s, u, 'estimate', prompt))
    # Enforce project scope on the action; AI cannot redirect an estimate to another project.
    actions = result.get('actions')
    if not isinstance(actions, list) or not actions:
        raise HTTPException(502, 'AI returned no structured estimate action. Please retry with more scope detail.')
    for action in actions:
        if isinstance(action, dict) and action.get('type') == 'create_estimate':
            action['project_id'] = project.id
            action.setdefault('contingency_pct', contingency_pct)
    draft = AIWorkDraft(company_id=u.company_id, created_by=u.id, module='estimate', prompt=prompt, result_json=json.dumps(result, ensure_ascii=False, indent=2), status='pending')
    s.add(draft); s.commit()
    return RedirectResponse(f'/projects/{project_id}?estimate_draft={draft.id}', 303)


@app.post('/projects')
def add_project(request: Request, name: str = Form(...), client: str = Form(''), address: str = Form(''), budget: float = Form(0), start_date: str = Form(''), end_date: str = Form(''), s: Session = Depends(db)):
    u = require_user(request, s)
    if u.role not in ['owner_admin', 'operations_manager', 'project_manager']:
        raise HTTPException(403, 'Not permitted')
    clean_name = name.strip()
    if not clean_name:
        raise HTTPException(400, 'Project name is required.')
    if budget < 0:
        raise HTTPException(400, 'Project budget cannot be negative.')
    if start_date and end_date and end_date < start_date:
        raise HTTPException(400, 'Target completion date cannot be before the start date.')
    project = Project(
        company_id=u.company_id,
        name=clean_name,
        client=client.strip(),
        address=address.strip(),
        budget=budget,
        status='active',
        start_date=start_date,
        end_date=end_date,
    )
    try:
        s.add(project)
        s.commit()
        s.refresh(project)
    except Exception:
        s.rollback()
        logger.exception('Project creation failed for company_id=%s', u.company_id)
        raise HTTPException(500, 'Project could not be saved. Check Railway logs for the detailed database error.')
    return RedirectResponse('/projects?created=1', 303)


@app.post('/tasks')
def create_task(request: Request, title: str = Form(...), description: str = Form(''), assigned_to: str = Form(''), project_id: str = Form(''), s: Session = Depends(db)):
    u = require_user(request, s)
    if u.role not in ['owner_admin', 'operations_manager', 'project_manager']:
        raise HTTPException(403, 'Not permitted')
    assignee = int(assigned_to) if assigned_to else None
    if assignee and (not s.get(User, assignee) or s.get(User, assignee).company_id != u.company_id):
        raise HTTPException(400, 'Invalid assignee')
    pid = int(project_id) if project_id else None
    if pid:
        project_for(s, u, pid)
    s.add(Task(company_id=u.company_id, created_by=u.id, assigned_to=assignee, project_id=pid, title=title, description=description))
    s.commit()
    return RedirectResponse('/dashboard', 303)


@app.post('/tasks/{tid}/status')
def task_status(tid: int, request: Request, status: str = Form(...), s: Session = Depends(db)):
    u = require_user(request, s)
    t = s.get(Task, tid)
    if not t or t.company_id != u.company_id:
        raise HTTPException(404, 'Task not found')
    t.status = status.strip()
    s.commit()
    return RedirectResponse('/dashboard', 303)

# ---------------------------------------------------------------------------
# Construction operations modules: simple, company-scoped CRUD workflows.
# ---------------------------------------------------------------------------
from fastapi.responses import StreamingResponse
from pathlib import Path as _Path
import uuid as _uuid

MODULES = {
    'reports': ('Daily Site Reports', DailyReport),
    'change-orders': ('Change Orders', ChangeOrder),
    'expenses': ('Project Expenses', Expense),
    'invoices': ('Customer Invoices', Invoice),
    'payments': ('Payment Records', Payment),
}


def _module_items(s, u, kind):
    model = MODULES[kind][1]
    return list(s.scalars(select(model).where(model.company_id == u.company_id).order_by(model.id.desc())))


@app.get('/module/{kind}', response_class=HTMLResponse)
def module_page(kind: str, request: Request, s: Session = Depends(db)):
    u = require_user(request, s)
    if kind not in MODULES:
        raise HTTPException(404, 'Module not found')
    projects = list(s.scalars(select(Project).where(Project.company_id == u.company_id).order_by(Project.name)))
    invoices = list(s.scalars(select(Invoice).where(Invoice.company_id == u.company_id).order_by(Invoice.id.desc())))
    return page(request, 'module.html', title=MODULES[kind][0], kind=kind,
                projects=projects, invoices=invoices, items=_module_items(s, u, kind), user=u)


@app.post('/module/reports')
def add_daily_report(request: Request, project_id: int = Form(...), report_date: str = Form(...),
                     weather: str = Form(''), work_done: str = Form(...), labor_hours: float = Form(0),
                     materials: str = Form(''), equipment: str = Form(''), photo: UploadFile | None = File(None),
                     s: Session = Depends(db)):
    u = require_user(request, s); project_for(s, u, project_id)
    report = DailyReport(company_id=u.company_id, project_id=project_id, report_date=report_date,
                         weather=weather, work_done=work_done, labor_hours=max(0, labor_hours),
                         materials=materials, equipment=equipment, photo_name='')
    s.add(report)
    s.flush()
    if photo and photo.filename:
        suffix = _Path(photo.filename).suffix.lower()
        if suffix not in {'.png', '.jpg', '.jpeg', '.webp', '.pdf'}:
            s.rollback()
            raise HTTPException(400, 'Only image files and PDFs are allowed.')
        payload = photo.file.read(10 * 1024 * 1024 + 1)
        if len(payload) > 10 * 1024 * 1024:
            s.rollback()
            raise HTTPException(413, 'Attachment exceeds the 10 MB limit.')
        attachment = ReportAttachment(
            company_id=u.company_id,
            report_id=report.id,
            filename=_Path(photo.filename).name[:255],
            content_type=photo.content_type or 'application/octet-stream',
            data=payload,
        )
        s.add(attachment)
        s.flush()
        report.photo_name = str(attachment.id)
    s.commit()
    return RedirectResponse('/module/reports', 303)


@app.get('/attachments/{attachment_id}')
def get_report_attachment(attachment_id: int, request: Request, s: Session = Depends(db)):
    u = require_user(request, s)
    attachment = s.get(ReportAttachment, attachment_id)
    if not attachment or attachment.company_id != u.company_id:
        raise HTTPException(404, 'Attachment not found')
    return Response(
        content=attachment.data,
        media_type=attachment.content_type,
        headers={'Content-Disposition': f'inline; filename="{attachment.filename.replace(chr(34), "")}"'}
    )


@app.post('/module/change-orders')
def add_change_order(request: Request, project_id: int = Form(...), title: str = Form(...),
                     details: str = Form(''), amount: float = Form(...), s: Session = Depends(db)):
    u = require_user(request, s); project_for(s, u, project_id)
    if amount < 0: raise HTTPException(400, 'Amount cannot be negative.')
    s.add(ChangeOrder(company_id=u.company_id, project_id=project_id, title=title.strip(), details=details, amount=amount, status='pending'))
    s.commit(); return RedirectResponse('/module/change-orders', 303)


@app.post('/change-orders/{change_id}/status')
def update_change_order(change_id: int, request: Request, status: str = Form(...), s: Session = Depends(db)):
    u = require_user(request, s)
    item = s.get(ChangeOrder, change_id)
    if not item or item.company_id != u.company_id: raise HTTPException(404, 'Change order not found.')
    if status not in {'pending', 'approved', 'rejected'}: raise HTTPException(400, 'Invalid status.')
    item.status = status; s.commit(); return RedirectResponse('/module/change-orders', 303)


@app.post('/module/expenses')
def add_expense(request: Request, project_id: int = Form(...), category: str = Form(...),
                description: str = Form(''), amount: float = Form(...), expense_date: str = Form(''),
                s: Session = Depends(db)):
    u = require_user(request, s); project_for(s, u, project_id)
    if amount < 0: raise HTTPException(400, 'Amount cannot be negative.')
    s.add(Expense(company_id=u.company_id, project_id=project_id, category=category.strip(),
                  description=description, amount=amount, expense_date=expense_date))
    s.commit(); return RedirectResponse('/module/expenses', 303)


@app.post('/module/invoices')
def add_invoice(request: Request, project_id: int = Form(...), invoice_number: str = Form(...),
                description: str = Form(''), amount: float = Form(...), due_date: str = Form(''),
                s: Session = Depends(db)):
    u = require_user(request, s); project_for(s, u, project_id)
    if amount <= 0: raise HTTPException(400, 'Invoice amount must be greater than zero.')
    if s.scalar(select(Invoice).where(Invoice.company_id == u.company_id, Invoice.invoice_number == invoice_number.strip())):
        raise HTTPException(409, 'Invoice number already exists.')
    s.add(Invoice(company_id=u.company_id, project_id=project_id, invoice_number=invoice_number.strip(),
                  description=description, amount=amount, due_date=due_date, status='unpaid'))
    s.commit(); return RedirectResponse('/module/invoices', 303)


@app.post('/module/payments')
def add_payment(request: Request, invoice_id: int = Form(...), amount: float = Form(...),
                paid_date: str = Form(''), method: str = Form(''), note: str = Form(''),
                s: Session = Depends(db)):
    u = require_user(request, s)
    invoice = s.get(Invoice, invoice_id)
    if not invoice or invoice.company_id != u.company_id: raise HTTPException(404, 'Invoice not found.')
    if amount <= 0: raise HTTPException(400, 'Payment must be greater than zero.')
    s.add(Payment(company_id=u.company_id, invoice_id=invoice_id, amount=amount,
                  paid_date=paid_date, method=method, note=note))
    s.flush()
    paid = s.scalar(select(func.coalesce(func.sum(Payment.amount), 0)).where(Payment.invoice_id == invoice_id)) or 0
    invoice.status = 'paid' if float(paid) >= float(invoice.amount or 0) else 'partial'
    s.commit(); return RedirectResponse('/module/payments', 303)

# ---- Construction operations expansion: estimating, Gantt, subcontractors, client portal, QBO ----
def _company_projects(s, u):
    return list(s.scalars(select(Project).where(Project.company_id == u.company_id).order_by(Project.name)))

@app.get('/estimates', response_class=HTMLResponse)
def estimates_page(request: Request, s: Session = Depends(db)):
    u=require_user(request,s)
    items=list(s.scalars(select(Estimate).where(Estimate.company_id==u.company_id).order_by(Estimate.created_at.desc())))
    return page(request,'estimates.html',items=items,projects=_company_projects(s,u))

@app.post('/estimates')
def create_estimate(request: Request, title: str=Form(...), project_id: str=Form(''), scope: str=Form(''), line_items: str=Form(''), contingency_pct: float=Form(10), s: Session=Depends(db)):
    u=require_user(request,s); pid=int(project_id) if project_id else None
    if pid: project_for(s,u,pid)
    if not 0 <= contingency_pct <= 100: raise HTTPException(400,'Contingency must be between 0 and 100%.')
    try:
        rows=[]; subtotal=0.0
        for line in line_items.splitlines():
            if not line.strip(): continue
            parts=[x.strip() for x in line.split('|')]
            if len(parts)<3: raise ValueError('Use Description | Quantity | Unit price, one item per line.')
            qty=float(parts[1]); price=float(parts[2])
            if qty<0 or price<0: raise ValueError('Quantities and prices cannot be negative.')
            amount=qty*price; subtotal+=amount
            rows.append({'description':parts[0][:180],'quantity':qty,'unit_price':price,'amount':round(amount,2)})
        if not rows: raise ValueError('Add at least one line item.')
    except ValueError as exc: raise HTTPException(400,str(exc))
    total=subtotal*(1+contingency_pct/100)
    s.add(Estimate(company_id=u.company_id,project_id=pid,title=title.strip(),scope=scope,line_items_json=json.dumps(rows),subtotal=subtotal,contingency_pct=contingency_pct,total=total))
    s.commit(); return RedirectResponse('/estimates',303)

@app.post('/estimates/{eid}/status')
def estimate_status(eid:int,request:Request,status:str=Form(...),s:Session=Depends(db)):
    u=require_user(request,s); x=s.get(Estimate,eid)
    if not x or x.company_id!=u.company_id: raise HTTPException(404,'Estimate not found.')
    if status not in {'draft','sent','accepted','declined'}: raise HTTPException(400,'Invalid estimate status.')
    x.status=status; s.commit(); return RedirectResponse('/estimates',303)

@app.get('/schedule', response_class=HTMLResponse)
def schedule_page(request:Request,project_id:int=0,s:Session=Depends(db)):
    u=require_user(request,s); projects=_company_projects(s,u)
    if project_id and not any(p.id==project_id for p in projects): raise HTTPException(404,'Project not found.')
    q=select(ScheduleItem).where(ScheduleItem.company_id==u.company_id)
    if project_id: q=q.where(ScheduleItem.project_id==project_id)
    items=list(s.scalars(q.order_by(ScheduleItem.start_date,ScheduleItem.id)))
    parsed=[]
    for item in items:
        try: parsed.append((item, datetime.strptime(item.start_date,'%Y-%m-%d').date(), datetime.strptime(item.end_date,'%Y-%m-%d').date()))
        except ValueError: continue
    if parsed:
        axis_start=min(x[1] for x in parsed); axis_end=max(x[2] for x in parsed); span=max(1,(axis_end-axis_start).days+1)
        for item, st, en in parsed:
            item.bar_left=round((st-axis_start).days/span*100,2)
            item.bar_width=max(1,round(((en-st).days+1)/span*100,2))
        axis_label=f'{axis_start.isoformat()} — {axis_end.isoformat()}'
    else: axis_label='No dated activities'
    return page(request,'schedule.html',items=items,projects=projects,selected_project=project_id,axis_label=axis_label)

@app.post('/schedule')
def create_schedule_item(request:Request,project_id:int=Form(...),title:str=Form(...),start_date:str=Form(...),end_date:str=Form(...),progress:float=Form(0),predecessor:str=Form(''),assigned_to:str=Form(''),s:Session=Depends(db)):
    u=require_user(request,s); project_for(s,u,project_id)
    if end_date<start_date: raise HTTPException(400,'End date must be on or after start date.')
    if not 0<=progress<=100: raise HTTPException(400,'Progress must be between 0 and 100%.')
    s.add(ScheduleItem(company_id=u.company_id,project_id=project_id,title=title.strip(),start_date=start_date,end_date=end_date,progress=progress,predecessor=predecessor,assigned_to=assigned_to,status='complete' if progress==100 else 'in_progress' if progress else 'planned'))
    s.commit(); return RedirectResponse(f'/schedule?project_id={project_id}',303)

@app.post('/schedule/{sid}/update')
def update_schedule_item(sid:int,request:Request,progress:float=Form(...),status:str=Form(...),s:Session=Depends(db)):
    u=require_user(request,s); x=s.get(ScheduleItem,sid)
    if not x or x.company_id!=u.company_id: raise HTTPException(404,'Schedule item not found.')
    if status not in {'planned','in_progress','blocked','complete'} or not 0<=progress<=100: raise HTTPException(400,'Invalid schedule update.')
    x.progress=progress; x.status=status; s.commit(); return RedirectResponse(f'/schedule?project_id={x.project_id}',303)

@app.get('/subcontractors',response_class=HTMLResponse)
def subcontractors_page(request:Request,s:Session=Depends(db)):
    u=require_user(request,s); items=list(s.scalars(select(Subcontractor).where(Subcontractor.company_id==u.company_id).order_by(Subcontractor.name)))
    return page(request,'subcontractors.html',items=items)

@app.post('/subcontractors')
def add_subcontractor(request:Request,name:str=Form(...),trade:str=Form(''),contact_name:str=Form(''),email:str=Form(''),phone:str=Form(''),license_number:str=Form(''),insurance_expiry:str=Form(''),s:Session=Depends(db)):
    u=require_user(request,s); s.add(Subcontractor(company_id=u.company_id,name=name.strip(),trade=trade,contact_name=contact_name,email=email,phone=phone,license_number=license_number,insurance_expiry=insurance_expiry)); s.commit(); return RedirectResponse('/subcontractors',303)

@app.post('/subcontractors/{sid}/status')
def subcontractor_status(sid:int,request:Request,status:str=Form(...),s:Session=Depends(db)):
    u=require_user(request,s); x=s.get(Subcontractor,sid)
    if not x or x.company_id!=u.company_id: raise HTTPException(404,'Subcontractor not found.')
    if status not in {'active','inactive','on_hold'}: raise HTTPException(400,'Invalid status.')
    x.status=status; s.commit(); return RedirectResponse('/subcontractors',303)

@app.get('/client-portal/manage',response_class=HTMLResponse)
def client_portal_manage(request:Request,s:Session=Depends(db)):
    u=require_user(request,s); projects=_company_projects(s,u)
    access=list(s.scalars(select(ClientPortalAccess).where(ClientPortalAccess.company_id==u.company_id).order_by(ClientPortalAccess.created_at.desc())))
    return page(request,'client_portal_manage.html',projects=projects,access=access)

@app.post('/client-portal/invite')
def client_portal_invite(request:Request,project_id:int=Form(...),client_email:str=Form(...),s:Session=Depends(db)):
    u=require_user(request,s); project=project_for(s,u,project_id)
    token=secrets.token_urlsafe(32); digest=__import__('hashlib').sha256(token.encode()).hexdigest()
    s.add(ClientPortalAccess(company_id=u.company_id,project_id=project_id,client_email=client_email.strip().lower(),token_hash=digest)); s.commit()
    url=f"{public_base_url(request)}/client/{token}"
    body=f"You have been invited to view project updates for {project.name}. Open: {url}"
    try: send_email(client_email.strip(),f'Client portal invitation: {project.name}',body)
    except Exception: logger.exception('Client portal invite email failed')
    return page(request,'client_portal_manage.html',projects=_company_projects(s,u),access=list(s.scalars(select(ClientPortalAccess).where(ClientPortalAccess.company_id==u.company_id))),generated_url=url)

@app.get('/client/{token}',response_class=HTMLResponse)
def client_portal_view(token:str,request:Request,s:Session=Depends(db)):
    digest=__import__('hashlib').sha256(token.encode()).hexdigest()
    access=s.scalar(select(ClientPortalAccess).where(ClientPortalAccess.token_hash==digest,ClientPortalAccess.active==True))
    if not access: raise HTTPException(404,'Portal invitation is invalid or revoked.')
    project=s.get(Project,access.project_id)
    if not project or project.company_id!=access.company_id: raise HTTPException(404,'Project not found.')
    reports=list(s.scalars(select(DailyReport).where(DailyReport.company_id==access.company_id,DailyReport.project_id==project.id).order_by(DailyReport.report_date.desc()).limit(30)))
    orders=list(s.scalars(select(ChangeOrder).where(ChangeOrder.company_id==access.company_id,ChangeOrder.project_id==project.id).order_by(ChangeOrder.created_at.desc())))
    return page(request,'client_portal.html',project=project,reports=reports,orders=orders,client_email=access.client_email)

@app.post('/client-portal/{access_id}/revoke')
def revoke_client_access(access_id:int,request:Request,s:Session=Depends(db)):
    u=require_user(request,s); x=s.get(ClientPortalAccess,access_id)
    if not x or x.company_id!=u.company_id: raise HTTPException(404,'Portal access not found.')
    x.active=False; s.commit(); return RedirectResponse('/client-portal/manage',303)

@app.get('/quickbooks',response_class=HTMLResponse)
def quickbooks_page(request:Request,s:Session=Depends(db)):
    u=require_user(request,s); conn=s.scalar(select(QuickBooksConnection).where(QuickBooksConnection.company_id==u.company_id))
    return page(request,'quickbooks.html',connected=bool(conn and conn.expires_at>datetime.utcnow()),configured=bool(os.getenv('QBO_CLIENT_ID') and os.getenv('QBO_CLIENT_SECRET')),conn=conn)

@app.get('/quickbooks/connect')
def quickbooks_connect(request:Request,s:Session=Depends(db)):
    u=require_user(request,s); cid=os.getenv('QBO_CLIENT_ID','').strip(); redirect=os.getenv('QBO_REDIRECT_URI','').strip()
    if not cid or not os.getenv('QBO_CLIENT_SECRET') or not redirect: raise HTTPException(503,'Configure QBO_CLIENT_ID, QBO_CLIENT_SECRET and QBO_REDIRECT_URI in Railway first.')
    state=secrets.token_urlsafe(24); request.session['qbo_state']=state
    params={'client_id':cid,'response_type':'code','scope':'com.intuit.quickbooks.accounting','redirect_uri':redirect,'state':state}
    return RedirectResponse('https://appcenter.intuit.com/connect/oauth2?'+urllib.parse.urlencode(params),302)

@app.get('/quickbooks/callback')
def quickbooks_callback(request:Request,code:str='',realmId:str='',state:str='',s:Session=Depends(db)):
    u=require_user(request,s)
    if not state or state!=request.session.pop('qbo_state',None): raise HTTPException(400,'QuickBooks OAuth state mismatch.')
    cid=os.getenv('QBO_CLIENT_ID',''); secret=os.getenv('QBO_CLIENT_SECRET',''); redirect=os.getenv('QBO_REDIRECT_URI','')
    if not all([cid,secret,redirect,code,realmId]): raise HTTPException(400,'Missing QuickBooks OAuth configuration or callback values.')
    raw=base64.b64encode(f'{cid}:{secret}'.encode()).decode(); data=urllib.parse.urlencode({'grant_type':'authorization_code','code':code,'redirect_uri':redirect}).encode()
    req=urllib.request.Request('https://oauth.platform.intuit.com/oauth2/v1/tokens/bearer',data=data,headers={'Authorization':'Basic '+raw,'Accept':'application/json','Content-Type':'application/x-www-form-urlencoded'})
    try:
        with urllib.request.urlopen(req,timeout=30) as resp: payload=json.loads(resp.read())
    except Exception: logger.exception('QuickBooks OAuth token exchange failed'); raise HTTPException(502,'QuickBooks authorization failed. Check the redirect URI and app credentials.')
    conn=s.scalar(select(QuickBooksConnection).where(QuickBooksConnection.company_id==u.company_id))
    if not conn: conn=QuickBooksConnection(company_id=u.company_id,realm_id=realmId,access_token=payload['access_token'],refresh_token=payload['refresh_token'],expires_at=datetime.utcnow()+timedelta(seconds=int(payload.get('expires_in',3600))-60)); s.add(conn)
    else: conn.realm_id=realmId; conn.access_token=payload['access_token']; conn.refresh_token=payload['refresh_token']; conn.expires_at=datetime.utcnow()+timedelta(seconds=int(payload.get('expires_in',3600))-60)
    s.commit(); return RedirectResponse('/quickbooks?connected=1',303)

@app.post('/quickbooks/sync')
def quickbooks_sync_invoice(request:Request,invoice_id:int=Form(...),s:Session=Depends(db)):
    u=require_user(request,s); conn=s.scalar(select(QuickBooksConnection).where(QuickBooksConnection.company_id==u.company_id)); inv=s.get(Invoice,invoice_id)
    if not inv or inv.company_id!=u.company_id: raise HTTPException(404,'Invoice not found.')
    if not conn: raise HTTPException(400,'Connect QuickBooks first.')
    if inv.quickbooks_invoice_id: raise HTTPException(409,'This invoice has already been synced to QuickBooks as '+inv.quickbooks_invoice_id+'.')
    if conn.expires_at<=datetime.utcnow():
        cid=os.getenv('QBO_CLIENT_ID',''); secret=os.getenv('QBO_CLIENT_SECRET','')
        raw=base64.b64encode(f'{cid}:{secret}'.encode()).decode()
        refresh_data=urllib.parse.urlencode({'grant_type':'refresh_token','refresh_token':conn.refresh_token}).encode()
        refresh_req=urllib.request.Request('https://oauth.platform.intuit.com/oauth2/v1/tokens/bearer',data=refresh_data,headers={'Authorization':'Basic '+raw,'Accept':'application/json','Content-Type':'application/x-www-form-urlencoded'})
        try:
            with urllib.request.urlopen(refresh_req,timeout=30) as resp: refreshed=json.loads(resp.read())
            conn.access_token=refreshed['access_token']; conn.refresh_token=refreshed.get('refresh_token',conn.refresh_token); conn.expires_at=datetime.utcnow()+timedelta(seconds=int(refreshed.get('expires_in',3600))-60); s.commit()
        except Exception:
            logger.exception('QuickBooks token refresh failed'); raise HTTPException(401,'QuickBooks token refresh failed. Reconnect QuickBooks.')
    project=project_for(s,u,inv.project_id)
    item_id=os.getenv('QBO_DEFAULT_ITEM_ID','').strip(); customer_id=os.getenv('QBO_DEFAULT_CUSTOMER_ID','').strip()
    if not item_id or not customer_id: raise HTTPException(503,'Set QBO_DEFAULT_ITEM_ID and QBO_DEFAULT_CUSTOMER_ID to valid IDs from your QuickBooks company.')
    payload={'Line':[{'Amount':float(inv.amount),'DetailType':'SalesItemLineDetail','Description':inv.description or f'ContractorFlow invoice {inv.invoice_number}','SalesItemLineDetail':{'ItemRef':{'value':item_id}}}],'DocNumber':inv.invoice_number,'CustomerRef':{'value':customer_id},'PrivateNote':f'ContractorFlow project: {project.name}'}
    realm=urllib.parse.quote(conn.realm_id,safe=''); base='https://quickbooks.api.intuit.com/v3/company/'+realm+'/invoice?minorversion=75'
    req=urllib.request.Request(base,data=json.dumps(payload).encode(),headers={'Authorization':'Bearer '+conn.access_token,'Accept':'application/json','Content-Type':'application/json'},method='POST')
    try:
        with urllib.request.urlopen(req,timeout=30) as resp: result=json.loads(resp.read())
    except urllib.error.HTTPError as exc:
        detail=exc.read().decode(errors='replace')[:600]; logger.error('QuickBooks invoice sync failed status=%s body=%s',exc.code,detail); raise HTTPException(502,'QuickBooks invoice sync failed. Review QuickBooks item/customer mapping and connection.')
    remote_id=str(result.get('Invoice',{}).get('Id',''))
    if remote_id: inv.quickbooks_invoice_id=remote_id; s.commit()
    return page(request,'quickbooks.html',connected=True,configured=True,conn=conn,sync_result=remote_id or 'Invoice synced')

@app.post('/ai/drafts/{draft_id}/apply')
def apply_ai_draft(draft_id:int,request:Request,s:Session=Depends(db)):
    u=require_user(request,s)
    if u.role not in {'owner_admin','operations_manager','project_manager','estimator','finance'}: raise HTTPException(403,'Your role cannot apply AI drafts.')
    draft=s.get(AIWorkDraft,draft_id)
    if not draft or draft.company_id!=u.company_id: raise HTTPException(404,'AI draft not found.')
    if draft.status!='pending': raise HTTPException(409,'Only pending drafts can be applied.')
    try: data=json.loads(draft.result_json)
    except Exception: raise HTTPException(400,'Draft JSON is invalid.')
    actions=data.get('actions') if isinstance(data,dict) else None
    if not isinstance(actions,list) or not actions: raise HTTPException(400,'This draft has no supported structured actions. Generate an action-ready draft first.')
    applied=0
    for action in actions:
        if not isinstance(action,dict): continue
        kind=action.get('type')
        if kind=='create_estimate':
            pid=int(action.get('project_id') or 0); project_for(s,u,pid)
            lines=action.get('line_items') or []
            if not isinstance(lines,list) or not lines: continue
            rows=[]; subtotal=0.0
            for line in lines:
                if not isinstance(line,dict): continue
                qty=float(line.get('quantity',0)); price=float(line.get('unit_price',0))
                if qty<0 or price<0: raise HTTPException(400,'AI estimate values cannot be negative.')
                amount=qty*price; subtotal+=amount
                rows.append({'description':str(line.get('description','Item'))[:180],'quantity':qty,'unit_price':price,'amount':round(amount,2)})
            if not rows: continue
            contingency=float(action.get('contingency_pct',10))
            if not 0<=contingency<=100: raise HTTPException(400,'AI estimate contingency is invalid.')
            s.add(Estimate(company_id=u.company_id,project_id=pid,title=str(action.get('title','AI estimate'))[:200],scope=str(action.get('scope','')),line_items_json=json.dumps(rows),subtotal=subtotal,contingency_pct=contingency,total=subtotal*(1+contingency/100)))
        elif kind=='create_task':
            pid=int(action.get('project_id') or 0); project_for(s,u,pid)
            s.add(Task(company_id=u.company_id,project_id=pid,created_by=u.id,title=str(action.get('title','AI task'))[:200],description=str(action.get('description','')),status='open'))
        elif kind=='create_expense':
            pid=int(action.get('project_id') or 0); project_for(s,u,pid); amount=float(action.get('amount',0))
            if amount<0: raise HTTPException(400,'AI expense cannot be negative.')
            s.add(Expense(company_id=u.company_id,project_id=pid,category=str(action.get('category','Other'))[:100],description=str(action.get('description','')),amount=amount,expense_date=datetime.utcnow().date().isoformat()))
        elif kind=='create_change_order':
            pid=int(action.get('project_id') or 0); project_for(s,u,pid); amount=float(action.get('amount',0))
            if amount<0: raise HTTPException(400,'AI change order cannot be negative.')
            s.add(ChangeOrder(company_id=u.company_id,project_id=pid,title=str(action.get('title','AI change order'))[:200],details=str(action.get('details','')),amount=amount,status='pending'))
        elif kind=='create_schedule_item':
            pid=int(action.get('project_id') or 0); project_for(s,u,pid); start=str(action.get('start_date','')); end=str(action.get('end_date',''))
            if not start or not end or end<start: raise HTTPException(400,'AI schedule dates are invalid.')
            s.add(ScheduleItem(company_id=u.company_id,project_id=pid,title=str(action.get('title','AI schedule task'))[:200],start_date=start,end_date=end,progress=0,predecessor=str(action.get('predecessor','')),assigned_to=str(action.get('assigned_to','')),status='planned'))
        else: continue
        applied+=1
    if not applied: raise HTTPException(400,'No supported actions were found in this draft.')
    draft.status='applied'; draft.reviewed_at=datetime.utcnow(); s.commit()
    return RedirectResponse('/ai?applied='+str(applied),303)


