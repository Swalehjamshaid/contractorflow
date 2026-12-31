
import os
import secrets
import logging
import re
import json
import urllib.request
import urllib.error

from io import BytesIO
from datetime import datetime, timedelta
from email.message import EmailMessage
from typing import Optional
from pathlib import Path

import config

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

from fastapi import (
    FastAPI, Request, Form, Depends, HTTPException,
    UploadFile, File
)
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles

from starlette.middleware.sessions import SessionMiddleware

from sqlalchemy import (
    create_engine, String, Integer, DateTime, ForeignKey,
    Boolean, Text, Float, select, func, text
)
from sqlalchemy.orm import (
    DeclarativeBase, Mapped, mapped_column,
    sessionmaker, Session
)

from pwdlib import PasswordHash


# ============================================================
# APPLICATION CONFIGURATION
# ============================================================

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO").upper()
)

logger = logging.getLogger("contractorflow")

APP_NAME = config.APP_NAME

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "sqlite:///./contractorflow.db"
)

if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace(
        "postgres://",
        "postgresql://",
        1
    )

if DATABASE_URL.startswith("postgresql://"):
    DATABASE_URL = DATABASE_URL.replace(
        "postgresql://",
        "postgresql+psycopg://",
        1
    )

engine = create_engine(
    DATABASE_URL,
    connect_args={
        "check_same_thread": False
    } if DATABASE_URL.startswith("sqlite") else {},
    pool_pre_ping=True
)

SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    expire_on_commit=False
)

password_hash = PasswordHash.recommended()

app = FastAPI(title=APP_NAME)

app.add_middleware(
    SessionMiddleware,
    secret_key=os.getenv(
        "SECRET_KEY",
        "dev-only-change-this-secret-key-please"
    ),
    https_only=os.getenv("APP_ENV") == "production",
    same_site="lax"
)

BASE_DIR = Path(__file__).resolve().parent

templates = Jinja2Templates(
    directory=str(BASE_DIR / "templates")
)

UPLOAD_DIR = Path(
    os.getenv(
        "UPLOAD_DIR",
        str(BASE_DIR / "uploads")
    )
).expanduser()

UPLOAD_DIR.mkdir(
    parents=True,
    exist_ok=True
)

app.mount(
    "/static",
    StaticFiles(directory=str(BASE_DIR / "static")),
    name="static"
)

app.mount(
    "/uploads",
    StaticFiles(directory=str(UPLOAD_DIR)),
    name="uploads"
)


# ============================================================
# ROLES
# ============================================================

ROLES = [
    "owner_admin",
    "operations_manager",
    "project_manager",
    "site_supervisor",
    "estimator",
    "finance"
]

ROLE_LABELS = {
    "owner_admin": "Owner / Admin",
    "operations_manager": "Operations Manager",
    "project_manager": "Project Manager",
    "site_supervisor": "Site Supervisor",
    "estimator": "Estimator",
    "finance": "Finance"
}


# ============================================================
# DATABASE MODELS
# ============================================================

class Base(DeclarativeBase):
    pass


class Company(Base):
    __tablename__ = "companies"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(180))
    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=datetime.utcnow
    )


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)

    company_id: Mapped[int] = mapped_column(
        ForeignKey("companies.id"),
        index=True
    )

    email: Mapped[str] = mapped_column(
        String(255),
        unique=True,
        index=True
    )

    password_hash: Mapped[str] = mapped_column(String(255))

    role: Mapped[str] = mapped_column(
        String(40),
        default="site_supervisor"
    )

    verified: Mapped[bool] = mapped_column(
        Boolean,
        default=False
    )

    active: Mapped[bool] = mapped_column(
        Boolean,
        default=True
    )

    verify_token: Mapped[Optional[str]] = mapped_column(
        String(128),
        nullable=True
    )

    verify_expires: Mapped[Optional[datetime]] = mapped_column(
        DateTime,
        nullable=True
    )

    full_name: Mapped[str] = mapped_column(
        String(180),
        default=""
    )

    verification_code_hash: Mapped[Optional[str]] = mapped_column(
        String(255),
        nullable=True
    )

    verification_expires_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime,
        nullable=True
    )

    otp_last_sent_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime,
        nullable=True
    )

    otp_window_started_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime,
        nullable=True
    )

    otp_sent_count: Mapped[int] = mapped_column(
        Integer,
        default=0
    )

    otp_attempts: Mapped[int] = mapped_column(
        Integer,
        default=0
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=datetime.utcnow
    )


class Project(Base):
    __tablename__ = "projects"

    id: Mapped[int] = mapped_column(primary_key=True)

    company_id: Mapped[int] = mapped_column(
        ForeignKey("companies.id"),
        index=True
    )

    name: Mapped[str] = mapped_column(String(200))
    client: Mapped[str] = mapped_column(String(180), default="")
    address: Mapped[str] = mapped_column(String(300), default="")
    budget: Mapped[float] = mapped_column(Float, default=0)
    status: Mapped[str] = mapped_column(String(30), default="active")
    start_date: Mapped[str] = mapped_column(String(30), default="")
    end_date: Mapped[str] = mapped_column(String(30), default="")

    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=datetime.utcnow
    )


class Task(Base):
    __tablename__ = "tasks"

    id: Mapped[int] = mapped_column(primary_key=True)

    company_id: Mapped[int] = mapped_column(
        ForeignKey("companies.id"),
        index=True
    )

    project_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("projects.id"),
        nullable=True
    )

    created_by: Mapped[int] = mapped_column(
        ForeignKey("users.id")
    )

    assigned_to: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id"),
        nullable=True
    )

    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(30), default="open")

    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=datetime.utcnow
    )


class DailyReport(Base):
    __tablename__ = "daily_reports"

    id: Mapped[int] = mapped_column(primary_key=True)

    company_id: Mapped[int] = mapped_column(
        ForeignKey("companies.id"),
        index=True
    )

    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id")
    )

    report_date: Mapped[str] = mapped_column(String(30))
    weather: Mapped[str] = mapped_column(String(100), default="")
    work_done: Mapped[str] = mapped_column(Text)
    labor_hours: Mapped[float] = mapped_column(Float, default=0)
    materials: Mapped[str] = mapped_column(Text, default="")
    equipment: Mapped[str] = mapped_column(Text, default="")
    photo_name: Mapped[str] = mapped_column(String(255), default="")

    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=datetime.utcnow
    )


class ChangeOrder(Base):
    __tablename__ = "change_orders"

    id: Mapped[int] = mapped_column(primary_key=True)

    company_id: Mapped[int] = mapped_column(
        ForeignKey("companies.id"),
        index=True
    )

    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id")
    )

    title: Mapped[str] = mapped_column(String(200))
    details: Mapped[str] = mapped_column(Text, default="")
    amount: Mapped[float] = mapped_column(Float, default=0)
    status: Mapped[str] = mapped_column(String(30), default="pending")

    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=datetime.utcnow
    )


class Invoice(Base):
    __tablename__ = "invoices"

    id: Mapped[int] = mapped_column(primary_key=True)

    company_id: Mapped[int] = mapped_column(
        ForeignKey("companies.id"),
        index=True
    )

    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id")
    )

    invoice_number: Mapped[str] = mapped_column(String(60))
    description: Mapped[str] = mapped_column(Text, default="")
    amount: Mapped[float] = mapped_column(Float, default=0)
    due_date: Mapped[str] = mapped_column(String(30), default="")
    status: Mapped[str] = mapped_column(String(30), default="unpaid")

    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=datetime.utcnow
    )


class Payment(Base):
    __tablename__ = "payments"

    id: Mapped[int] = mapped_column(primary_key=True)

    company_id: Mapped[int] = mapped_column(
        ForeignKey("companies.id"),
        index=True
    )

    invoice_id: Mapped[int] = mapped_column(
        ForeignKey("invoices.id")
    )

    amount: Mapped[float] = mapped_column(Float, default=0)
    paid_date: Mapped[str] = mapped_column(String(30), default="")
    method: Mapped[str] = mapped_column(String(80), default="")
    note: Mapped[str] = mapped_column(Text, default="")


class Expense(Base):
    __tablename__ = "expenses"

    id: Mapped[int] = mapped_column(primary_key=True)

    company_id: Mapped[int] = mapped_column(
        ForeignKey("companies.id"),
        index=True
    )

    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id")
    )

    category: Mapped[str] = mapped_column(String(100))
    description: Mapped[str] = mapped_column(Text, default="")
    amount: Mapped[float] = mapped_column(Float, default=0)
    expense_date: Mapped[str] = mapped_column(String(30), default="")


# ============================================================
# DATABASE INITIALIZATION AND MIGRATION
# ============================================================

Base.metadata.create_all(engine)

with engine.begin() as conn:

    for column, definition in [
        ("full_name", "VARCHAR(180) NOT NULL DEFAULT ''"),
        ("verification_code_hash", "VARCHAR(255)"),
        ("verification_expires_at", "TIMESTAMP"),
        ("otp_last_sent_at", "TIMESTAMP"),
        ("otp_window_started_at", "TIMESTAMP"),
        ("otp_sent_count", "INTEGER NOT NULL DEFAULT 0"),
        ("otp_attempts", "INTEGER NOT NULL DEFAULT 0"),
    ]:

        conn.execute(
            text(
                f"ALTER TABLE users ADD COLUMN IF NOT EXISTS "
                f"{column} {definition}"
            )
        )


# ============================================================
# DATABASE AND AUTHENTICATION HELPERS
# ============================================================

def db():

    s = SessionLocal()

    try:
        yield s

    finally:
        s.close()


def current_user(request, s):

    uid = request.session.get("uid")

    u = s.get(User, uid) if uid else None

    return u if u and u.active and u.verified else None


def require_user(request, s):

    u = current_user(request, s)

    if not u:
        raise HTTPException(
            401,
            "Please sign in with a verified account."
        )

    return u


# ============================================================
# RESEND EMAIL API
# ============================================================

def _smtp_send_message(msg, recipient):
    """
    Compatibility wrapper retaining the existing application
    function name while using Resend HTTPS instead of SMTP.
    """

    api_key = os.getenv(
        "RESEND_API_KEY",
        ""
    ).strip()

    from_email = os.getenv(
        "EMAIL_FROM",
        ""
    ).strip()

    if not api_key:

        logger.error(
            "RESEND_API_KEY is not configured"
        )

        return False

    if not from_email:

        logger.error(
            "EMAIL_FROM is not configured"
        )

        return False

    try:

        html_content = None
        plain_content = ""

        for part in msg.walk():

            if part.get_content_type() == "text/html":

                html_content = part.get_content()

            elif part.get_content_type() == "text/plain":

                plain_content = part.get_content()

        payload = {
            "from": from_email,
            "to": [recipient],
            "subject": str(
                msg["Subject"] or APP_NAME
            ),
            "text": plain_content
        }

        if html_content:

            payload["html"] = html_content

        request_data = json.dumps(
            payload
        ).encode("utf-8")

        req = urllib.request.Request(
            "https://api.resend.com/emails",
            data=request_data,
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json"
            },
            method="POST"
        )

        logger.info(
            "Sending email through Resend HTTPS API"
        )

        with urllib.request.urlopen(
            req,
            timeout=15
        ) as response:

            result = json.loads(
                response.read().decode("utf-8")
            )

            if response.status in (200, 201):

                logger.info(
                    "Resend accepted email; id=%s",
                    result.get("id", "unknown")
                )

                return True

            logger.error(
                "Resend returned unexpected HTTP status %s",
                response.status
            )

            return False

    except urllib.error.HTTPError as exc:

        details = exc.read().decode(
            "utf-8",
            errors="replace"
        )

        logger.error(
            "Resend HTTP error %s: %s",
            exc.code,
            details[:1000]
        )

        return False

    except urllib.error.URLError as exc:

        logger.error(
            "Resend connection failed: %s",
            exc.reason
        )

        return False

    except Exception:

        logger.exception(
            "Unexpected Resend email delivery error"
        )

        return False


def send_email(to_email, subject, body):
    """Send a plain-text application email."""

    msg = EmailMessage()

    msg["Subject"] = subject

    msg.set_content(body)

    return _smtp_send_message(
        msg,
        to_email
    )


# ============================================================
# EMAIL OTP
# ============================================================

def generate_otp():

    return f"{secrets.randbelow(900000) + 100000:06d}"


def send_otp_email(to_email, code):
    """Send six-digit email verification code."""

    subject = f"{APP_NAME} email verification code"

    expiry = int(
        config.AUTH.get(
            "otp_expiry_minutes",
            10
        )
    )

    body = f"""Welcome to {APP_NAME}.

Your email verification code is: {code}

This code expires in {expiry} minutes.

If you did not request this account, ignore this email.

Never share this code with anyone.
"""

    msg = EmailMessage()

    msg["Subject"] = subject

    msg.set_content(body)

    msg.add_alternative(
        f"""
        <html>
        <body style="font-family:Arial,sans-serif;color:#172033">

        <div style="
            max-width:520px;
            margin:auto;
            padding:28px;
            border:1px solid #e5e7eb;
            border-radius:12px
        ">

        <h2>{APP_NAME}</h2>

        <p>Use this code to verify your email address:</p>

        <div style="
            font-size:32px;
            letter-spacing:8px;
            font-weight:bold;
            padding:18px;
            background:#f3f6fa;
            text-align:center
        ">
            {code}
        </div>

        <p>This code expires in {expiry} minutes.</p>

        <p>
        If you did not request this account, ignore this email.
        Never share this code with anyone.
        </p>

        </div>

        </body>
        </html>
        """,
        subtype="html"
    )

    return _smtp_send_message(
        msg,
        to_email
    )


def issue_otp(u, s):

    now = datetime.utcnow()

    cooldown = int(
        config.AUTH.get(
            "resend_cooldown_seconds",
            60
        )
    )

    hourly_max = int(
        config.AUTH.get(
            "max_resends_per_hour",
            5
        )
    )

    if (
        u.otp_last_sent_at
        and (now - u.otp_last_sent_at).total_seconds() < cooldown
    ):

        raise HTTPException(
            429,
            f"Please wait {cooldown} seconds before requesting another code."
        )

    if (
        not u.otp_window_started_at
        or (now - u.otp_window_started_at).total_seconds() >= 3600
    ):

        u.otp_window_started_at = now
        u.otp_sent_count = 0

    if (u.otp_sent_count or 0) >= hourly_max:

        raise HTTPException(
            429,
            "Verification resend limit reached. Try again later."
        )

    code = generate_otp()

    u.verification_code_hash = password_hash.hash(code)

    u.verification_expires_at = (
        now + timedelta(
            minutes=int(
                config.AUTH.get(
                    "otp_expiry_minutes",
                    10
                )
            )
        )
    )

    u.otp_last_sent_at = now

    u.otp_sent_count = (u.otp_sent_count or 0) + 1

    u.otp_attempts = 0

    s.commit()

    return code


# ============================================================
# COMMON HELPERS
# ============================================================

def public_base_url(request):

    configured = (
        config.PUBLIC_BASE_URL
        or os.getenv(
            "PUBLIC_BASE_URL",
            ""
        ).strip().rstrip("/")
    )

    return configured or str(request.base_url).rstrip("/")


def page(request, name, **ctx):

    return templates.TemplateResponse(
        name,
        {
            "request": request,
            "app_name": APP_NAME,
            "role_labels": ROLE_LABELS,
            **ctx
        }
    )


def project_for(s, u, pid):

    p = s.get(Project, pid)

    if not p or p.company_id != u.company_id:

        raise HTTPException(
            404,
            "Project not found"
        )

    return p


# ============================================================
# HEALTH CHECKS
# ============================================================

@app.get("/health")
def health():

    return {
        "status": "ok",
        "service": "contractorflow"
    }


@app.get("/ready")
def readiness(s: Session = Depends(db)):

    s.execute(select(1))

    return {
        "status": "ready",
        "database": "connected"
    }


# ============================================================
# EXCEL REPORT
# ============================================================

@app.get("/reports/excel")
def export_excel_report(
    request: Request,
    s: Session = Depends(db)
):

    u = require_user(request, s)

    if not config.FEATURES.get("excel_reports", True):

        raise HTTPException(
            404,
            "Excel reports are disabled in config.py"
        )

    wb = Workbook()

    summary = wb.active

    summary.title = "Executive Summary"

    projects = list(
        s.scalars(
            select(Project)
            .where(Project.company_id == u.company_id)
            .order_by(Project.id)
        )
    )

    tasks = list(
        s.scalars(
            select(Task)
            .where(Task.company_id == u.company_id)
            .order_by(Task.id)
        )
    )

    daily = list(
        s.scalars(
            select(DailyReport)
            .where(DailyReport.company_id == u.company_id)
            .order_by(DailyReport.id)
        )
    )

    changes = list(
        s.scalars(
            select(ChangeOrder)
            .where(ChangeOrder.company_id == u.company_id)
            .order_by(ChangeOrder.id)
        )
    )

    expenses = list(
        s.scalars(
            select(Expense)
            .where(Expense.company_id == u.company_id)
            .order_by(Expense.id)
        )
    )

    invoices = list(
        s.scalars(
            select(Invoice)
            .where(Invoice.company_id == u.company_id)
            .order_by(Invoice.id)
        )
    )

    payments = list(
        s.scalars(
            select(Payment)
            .where(Payment.company_id == u.company_id)
            .order_by(Payment.id)
        )
    )

    users = list(
        s.scalars(
            select(User)
            .where(User.company_id == u.company_id)
            .order_by(User.id)
        )
    )

    total_budget = sum(
        float(p.budget or 0)
        for p in projects
    )

    total_expenses = sum(
        float(x.amount or 0)
        for x in expenses
    )

    total_invoiced = sum(
        float(x.amount or 0)
        for x in invoices
    )

    total_paid = sum(
        float(x.amount or 0)
        for x in payments
    )

    summary_rows = [
        [config.EXCEL_REPORTS.get("title", "ContractorFlow Report")],
        [
            "Company",
            s.get(Company, u.company_id).name
            if s.get(Company, u.company_id)
            else ""
        ],
        [
            "Generated at",
            datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC")
        ],
        ["Currency", config.CURRENCY_CODE],
        [],
        ["Metric", "Value"],
        ["Projects", len(projects)],
        ["Tasks", len(tasks)],
        ["Daily site reports", len(daily)],
        ["Change orders", len(changes)],
        [
            "Pending change orders",
            sum(1 for x in changes if x.status == "pending")
        ],
        ["Total project budgets", total_budget],
        ["Total expenses", total_expenses],
        ["Total invoiced", total_invoiced],
        ["Payments received", total_paid],
        [
            "Outstanding invoices",
            max(0, total_invoiced - total_paid)
        ],
        ["Team members", len(users)]
    ]

    for row in summary_rows:

        summary.append(row)

    def add_sheet(title, headers, rows):

        ws = wb.create_sheet(title)

        ws.append(headers)

        for row in rows:

            ws.append(list(row))

        if config.EXCEL_REPORTS.get("freeze_headers", True):

            ws.freeze_panes = "A2"

        if (
            config.EXCEL_REPORTS.get("auto_filter", True)
            and ws.max_row > 1
        ):

            ws.auto_filter.ref = ws.dimensions

        return ws

    add_sheet(
        "Projects",
        [
            "ID", "Project", "Client", "Address",
            "Budget", "Status", "Start Date",
            "End Date", "Created At"
        ],
        [
            (
                p.id, p.name, p.client, p.address,
                p.budget, p.status, p.start_date,
                p.end_date,
                p.created_at.strftime("%Y-%m-%d")
                if p.created_at else ""
            )
            for p in projects
        ]
    )

    add_sheet(
        "Tasks",
        [
            "ID", "Project ID", "Title", "Description",
            "Status", "Created By", "Assigned To", "Created At"
        ],
        [
            (
                t.id, t.project_id, t.title, t.description,
                t.status, t.created_by, t.assigned_to,
                t.created_at.strftime("%Y-%m-%d")
                if t.created_at else ""
            )
            for t in tasks
        ]
    )

    add_sheet(
        "Daily Reports",
        [
            "ID", "Project ID", "Date", "Weather",
            "Work Completed", "Labour Hours",
            "Materials", "Equipment", "Attachment"
        ],
        [
            (
                x.id, x.project_id, x.report_date,
                x.weather, x.work_done, x.labor_hours,
                x.materials, x.equipment, x.photo_name
            )
            for x in daily
        ]
    )

    add_sheet(
        "Change Orders",
        [
            "ID", "Project ID", "Title", "Details",
            "Amount", "Status", "Created At"
        ],
        [
            (
                x.id, x.project_id, x.title, x.details,
                x.amount, x.status,
                x.created_at.strftime("%Y-%m-%d")
                if x.created_at else ""
            )
            for x in changes
        ]
    )

    add_sheet(
        "Expenses",
        [
            "ID", "Project ID", "Category",
            "Description", "Amount", "Date"
        ],
        [
            (
                x.id, x.project_id, x.category,
                x.description, x.amount, x.expense_date
            )
            for x in expenses
        ]
    )

    add_sheet(
        "Invoices",
        [
            "ID", "Project ID", "Invoice Number",
            "Description", "Amount", "Due Date",
            "Status", "Created At"
        ],
        [
            (
                x.id, x.project_id, x.invoice_number,
                x.description, x.amount, x.due_date,
                x.status,
                x.created_at.strftime("%Y-%m-%d")
                if x.created_at else ""
            )
            for x in invoices
        ]
    )

    add_sheet(
        "Payments",
        [
            "ID", "Invoice ID", "Amount",
            "Paid Date", "Method", "Note"
        ],
        [
            (
                x.id, x.invoice_id, x.amount,
                x.paid_date, x.method, x.note
            )
            for x in payments
        ]
    )

    if config.EXCEL_REPORTS.get("include_team", True):

        add_sheet(
            "Team",
            [
                "ID", "Email", "Role",
                "Verified", "Active", "Joined"
            ],
            [
                (
                    x.id, x.email,
                    ROLE_LABELS.get(x.role, x.role),
                    bool(x.verified), bool(x.active),
                    x.created_at.strftime("%Y-%m-%d")
                    if x.created_at else ""
                )
                for x in users
            ]
        )

    for ws in wb.worksheets:

        ws.sheet_view.showGridLines = False

        for cell in ws[1]:

            cell.font = Font(
                bold=True,
                color="FFFFFF",
                size=12
            )

            cell.fill = PatternFill(
                "solid",
                fgColor="17365D"
            )

            cell.alignment = Alignment(
                vertical="center",
                wrap_text=True
            )

        ws.row_dimensions[1].height = 24

        for col in ws.columns:

            letter = get_column_letter(col[0].column)

            max_len = max(
                (
                    len(str(c.value))
                    if c.value is not None
                    else 0
                )
                for c in col
            )

            ws.column_dimensions[letter].width = min(
                max(max_len + 2, 12),
                45
            )

    output = BytesIO()

    wb.save(output)

    output.seek(0)

    from fastapi.responses import StreamingResponse

    return StreamingResponse(
        output,
        media_type=(
            "application/vnd.openxmlformats-officedocument."
            "spreadsheetml.sheet"
        ),
        headers={
            "Content-Disposition":
            'attachment; filename="ContractorFlow_Report.xlsx"'
        }
    )


# ============================================================
# REGISTRATION
# ============================================================

@app.get("/register", response_class=HTMLResponse)
def register_page(
    request: Request,
    s: Session = Depends(db)
):

    return page(
        request,
        "register.html",
        error=None
    )


@app.post("/register")
def register(
    request: Request,
    company_name: str = Form(...),
    full_name: str = Form(...),
    email: str = Form(...),
    password: str = Form(...),
    s: Session = Depends(db)
):

    company_name = company_name.strip()
    full_name = full_name.strip()
    email = email.strip().lower()

    if not company_name or not full_name or not email:

        return page(
            request,
            "register.html",
            error="Please complete all required fields."
        )

    if not re.match(
        r"^[^@\s]+@[^@\s]+\.[^@\s]+$",
        email
    ):

        return page(
            request,
            "register.html",
            error="Please enter a valid email address."
        )

    if len(password) < 10:

        return page(
            request,
            "register.html",
            error="Password must contain at least 10 characters."
        )

    existing = s.scalar(
        select(User).where(User.email == email)
    )

    if existing:

        if existing.verified:

            return page(
                request,
                "register.html",
                error="This email is already registered. Please log in."
            )

        try:

            code = issue_otp(existing, s)

            if not send_otp_email(email, code):

                return page(
                    request,
                    "register.html",
                    error="Email delivery failed. Please try again later."
                )

            return RedirectResponse(
                "/verify-email",
                status_code=303
            )

        except HTTPException as exc:

            return page(
                request,
                "register.html",
                error=exc.detail
            )

    company = Company(
        name=company_name
    )

    s.add(company)

    s.flush()

    user = User(
        company_id=company.id,
        email=email,
        password_hash=password_hash.hash(password),
        role="owner_admin",
        verified=False,
        active=True,
        full_name=full_name
    )

    s.add(user)

    s.flush()

    try:

        code = issue_otp(user, s)

    except Exception:

        s.rollback()

        logger.exception(
            "Unable to create registration OTP"
        )

        return page(
            request,
            "register.html",
            error="Unable to create verification code. Please try again."
        )

    if not send_otp_email(email, code):

        logger.error(
            "Registration email delivery failed"
        )

        return page(
            request,
            "register.html",
            error=(
                "We could not send your verification email. "
                "Please try again later."
            )
        )

    logger.info(
        "Registration OTP accepted by email provider"
    )

    return RedirectResponse(
        "/verify-email",
        status_code=303
    )


# ============================================================
# EMAIL VERIFICATION
# ============================================================

@app.get("/verify-email", response_class=HTMLResponse)
def verify_email_page(
    request: Request,
    s: Session = Depends(db)
):

    return page(
        request,
        "verify_email.html",
        error=None
    )


@app.post("/verify-email")
def verify_email(
    request: Request,
    email: str = Form(...),
    code: str = Form(...),
    s: Session = Depends(db)
):

    email = email.strip().lower()
    code = code.strip()

    user = s.scalar(
        select(User).where(User.email == email)
    )

    if not user:

        return page(
            request,
            "verify_email.html",
            error="Invalid email or verification code."
        )

    if user.verified:

        return RedirectResponse(
            "/login",
            status_code=303
        )

    if not user.verification_code_hash:

        return page(
            request,
            "verify_email.html",
            error="No active verification code. Please request another."
        )

    if (
        not user.verification_expires_at
        or user.verification_expires_at < datetime.utcnow()
    ):

        return page(
            request,
            "verify_email.html",
            error="Verification code expired. Please request another."
        )

    if user.otp_attempts >= 5:

        return page(
            request,
            "verify_email.html",
            error="Too many incorrect attempts. Request a new code."
        )

    if not password_hash.verify(
        code,
        user.verification_code_hash
    ):

        user.otp_attempts += 1

        s.commit()

        return page(
            request,
            "verify_email.html",
            error="Incorrect verification code."
        )

    user.verified = True

    user.verification_code_hash = None

    user.verification_expires_at = None

    user.otp_attempts = 0

    s.commit()

    return RedirectResponse(
        "/login?verified=1",
        status_code=303
    )


# ============================================================
# RESEND OTP
# ============================================================

@app.post("/resend-verification")
def resend_verification(
    request: Request,
    email: str = Form(...),
    s: Session = Depends(db)
):

    email = email.strip().lower()

    user = s.scalar(
        select(User).where(User.email == email)
    )

    if not user:

        return page(
            request,
            "verify_email.html",
            error="Account not found."
        )

    if user.verified:

        return RedirectResponse(
            "/login",
            status_code=303
        )

    try:

        code = issue_otp(user, s)

    except HTTPException as exc:

        return page(
            request,
            "verify_email.html",
            error=exc.detail
        )

    if not send_otp_email(email, code):

        return page(
            request,
            "verify_email.html",
            error="Unable to send verification email. Please try again."
        )

    return page(
        request,
        "verify_email.html",
        error=None,
        message="A new verification code has been sent."
    )


# ============================================================
# LOGIN AND LOGOUT
# ============================================================

@app.get("/login", response_class=HTMLResponse)
def login_page(
    request: Request
):

    return page(
        request,
        "login.html",
        error=None
    )


@app.post("/login")
def login(
    request: Request,
    email: str = Form(...),
    password: str = Form(...),
    s: Session = Depends(db)
):

    email = email.strip().lower()

    user = s.scalar(
        select(User).where(User.email == email)
    )

    if not user or not password_hash.verify(
        password,
        user.password_hash
    ):

        return page(
            request,
            "login.html",
            error="Invalid email or password."
        )

    if not user.active:

        return page(
            request,
            "login.html",
            error="Your account is inactive."
        )

    if not user.verified:

        return page(
            request,
            "login.html",
            error="Please verify your email before logging in."
        )

    request.session["uid"] = user.id

    return RedirectResponse(
        "/dashboard",
        status_code=303
    )


@app.get("/logout")
def logout(request: Request):

    request.session.clear()

    return RedirectResponse(
        "/login",
        status_code=303
    )


# ============================================================
# DASHBOARD
# ============================================================

@app.get("/dashboard", response_class=HTMLResponse)
def dashboard(
    request: Request,
    s: Session = Depends(db)
):

    u = require_user(request, s)

    projects = list(
        s.scalars(
            select(Project)
            .where(Project.company_id == u.company_id)
            .order_by(Project.id.desc())
        )
    )

    users = list(
        s.scalars(
            select(User)
            .where(
                User.company_id == u.company_id,
                User.active == True
            )
        )
    )

    totals = {
        "projects": len(projects),

        "tasks": s.scalar(
            select(func.count(Task.id))
            .where(Task.company_id == u.company_id)
        ) or 0,

        "reports": s.scalar(
            select(func.count(DailyReport.id))
            .where(DailyReport.company_id == u.company_id)
        ) or 0,

        "pending": s.scalar(
            select(func.count(ChangeOrder.id))
            .where(
                ChangeOrder.company_id == u.company_id,
                ChangeOrder.status == "pending"
            )
        ) or 0,

        "invoiced": s.scalar(
            select(func.coalesce(func.sum(Invoice.amount), 0))
            .where(Invoice.company_id == u.company_id)
        ) or 0,

        "expenses": s.scalar(
            select(func.coalesce(func.sum(Expense.amount), 0))
            .where(Expense.company_id == u.company_id)
        ) or 0
    }

    tasks = list(
        s.scalars(
            select(Task)
            .where(Task.company_id == u.company_id)
            .order_by(Task.id.desc())
            .limit(8)
        )
    )

    return page(
        request,
        "dashboard.html",
        user=u,
        projects=projects,
        users=users,
        tasks=tasks,
        totals=totals,
        roles=ROLES
    )


# ============================================================
# PROJECTS
# ============================================================

@app.post("/projects")
def add_project(
    request: Request,
    name: str = Form(...),
    client: str = Form(""),
    address: str = Form(""),
    budget: float = Form(0),
    start_date: str = Form(""),
    end_date: str = Form(""),
    s: Session = Depends(db)
):

    u = require_user(request, s)

    if u.role not in [
        "owner_admin",
        "operations_manager",
        "project_manager"
    ]:

        raise HTTPException(
            403,
            "Not permitted"
        )

    s.add(
        Project(
            company_id=u.company_id,
            name=name.strip(),
            client=client,
            address=address,
            budget=budget,
            start_date=start_date,
            end_date=end_date
        )
    )

    s.commit()

    return RedirectResponse(
        "/dashboard",
        status_code=303
    )


# ============================================================
# TASKS
# ============================================================

@app.post("/tasks")
def create_task(
    request: Request,
    title: str = Form(...),
    description: str = Form(""),
    assigned_to: str = Form(""),
    project_id: str = Form(""),
    s: Session = Depends(db)
):

    u = require_user(request, s)

    if u.role not in [
        "owner_admin",
        "operations_manager",
        "project_manager"
    ]:

        raise HTTPException(
            403,
            "Not permitted"
        )

    assignee = int(assigned_to) if assigned_to else None

    if assignee:

        assigned_user = s.get(User, assignee)

        if (
            not assigned_user
            or assigned_user.company_id != u.company_id
        ):

            raise HTTPException(
                400,
                "Invalid assignee"
            )

    pid = int(project_id) if project_id else None

    if pid:

        project_for(s, u, pid)

    s.add(
        Task(
            company_id=u.company_id,
            created_by=u.id,
            assigned_to=assignee,
            project_id=pid,
            title=title,
            description=description
        )
    )

    s.commit()

    return RedirectResponse(
        "/dashboard",
        status_code=303
    )


@app.post("/tasks/{tid}/status")
def task_status(
    tid: int,
    request: Request,
    status: str = Form(...),
    s: Session = Depends(db)
):

    u = require_user(request, s)

    t = s.get(Task, tid)

    if not t or t.company_id != u.company_id:

        raise HTTPException(
            404,
            "Task not found"
        )

    if status not in [
        "open",
        "in_progress",
        "done"
    ]:

        raise HTTPException(
            400,
            "Invalid status"
        )

    if (
        u.role not in [
            "owner_admin",
            "operations_manager",
            "project_manager"
        ]
        and t.assigned_to != u.id
    ):

        raise HTTPException(
            403,
            "Not permitted"
        )

    t.status = status

    s.commit()

    return RedirectResponse(
        "/dashboard",
        status_code=303
    )


# ============================================================
# ADMIN USER INVITATIONS
# ============================================================

@app.post("/admin/users")
def invite_user(
    request: Request,
    email: str = Form(...),
    role: str = Form(...),
    s: Session = Depends(db)
):

    u = require_user(request, s)

    if u.role != "owner_admin":

        raise HTTPException(
            403,
            "Only owner can invite users"
        )

    email = email.strip().lower()

    if (
        role not in ROLES
        or role == "owner_admin"
        or s.scalar(
            select(User).where(User.email == email)
        )
    ):

        raise HTTPException(
            400,
            "Invalid role or email already registered"
        )

    token = secrets.token_urlsafe(32)

    v = User(
        company_id=u.company_id,
        email=email,
        password_hash=password_hash.hash(
            secrets.token_urlsafe(32)
        ),
        role=role,
        verified=False,
        verify_token=token,
        verify_expires=datetime.utcnow() + timedelta(hours=24)
    )

    s.add(v)

    s.commit()

    url = (
        str(request.base_url).rstrip("/")
        + "/accept-invite/"
        + token
    )

    sent = send_email(
        email,
        "ContractorFlow invitation",
        (
            f"You are invited as {ROLE_LABELS[role]}. "
            f"Set your password: {url}"
        )
    )

    if not sent:

        return RedirectResponse(
            "/dashboard?notice=Email+not+configured",
            status_code=303
        )

    return RedirectResponse(
        "/dashboard?notice=Invitation+sent",
        status_code=303
    )


@app.get(
    "/accept-invite/{token}",
    response_class=HTMLResponse
)
def accept_page(
    token: str,
    request: Request,
    s: Session = Depends(db)
):

    u = s.scalar(
        select(User).where(
            User.verify_token == token
        )
    )

    if (
        not u
        or not u.verify_expires
        or u.verify_expires < datetime.utcnow()
    ):

        return page(
            request,
            "message.html",
            title="Invite expired",
            message="Ask your admin to invite you again.",
            extra=""
        )

    return page(
        request,
        "accept_invite.html",
        token=token,
        error=None,
        email=u.email
    )


@app.post("/accept-invite/{token}")
def accept_invite(
    token: str,
    request: Request,
    password: str = Form(...),
    s: Session = Depends(db)
):

    u = s.scalar(
        select(User).where(
            User.verify_token == token
        )
    )

    if (
        not u
        or not u.verify_expires
        or u.verify_expires < datetime.utcnow()
    ):

        return page(
            request,
            "message.html",
            title="Invite expired",
            message="Ask your admin to invite you again.",
            extra=""
        )

    if len(password) < 10:

        return page(
            request,
            "accept_invite.html",
            token=token,
            error="Use at least 10 characters.",
            email=u.email
        )

    u.password_hash = password_hash.hash(password)

    u.verified = True

    u.verify_token = None

    u.verify_expires = None

    s.commit()

    return RedirectResponse(
        "/login",
        status_code=303
    )


# ============================================================
# MODULE PAGES
# ============================================================

@app.get("/module/{kind}", response_class=HTMLResponse)
def module_page(
    kind: str,
    request: Request,
    s: Session = Depends(db)
):

    u = require_user(request, s)

    allowed = [
        "reports",
        "change-orders",
        "expenses",
        "invoices",
        "payments"
    ]

    if kind not in allowed:

        raise HTTPException(
            404,
            "Page not found"
        )

    projects = list(
        s.scalars(
            select(Project)
            .where(Project.company_id == u.company_id)
        )
    )

    items = []
    title = ""
    fields = []

    if kind == "reports":

        title = "Daily Site Reports"

        items = list(
            s.scalars(
                select(DailyReport)
                .where(DailyReport.company_id == u.company_id)
                .order_by(DailyReport.id.desc())
            )
        )

        fields = [
            "project", "date", "weather", "work",
            "labor", "materials", "equipment", "photo"
        ]

    elif kind == "change-orders":

        title = "Change Orders"

        items = list(
            s.scalars(
                select(ChangeOrder)
                .where(ChangeOrder.company_id == u.company_id)
                .order_by(ChangeOrder.id.desc())
            )
        )

        fields = [
            "project", "title", "details",
            "amount", "status"
        ]

    elif kind == "expenses":

        title = "Project Expenses"

        items = list(
            s.scalars(
                select(Expense)
                .where(Expense.company_id == u.company_id)
                .order_by(Expense.id.desc())
            )
        )

        fields = [
            "project", "category", "description",
            "amount", "date"
        ]

    elif kind == "invoices":

        title = "Invoices"

        items = list(
            s.scalars(
                select(Invoice)
                .where(Invoice.company_id == u.company_id)
                .order_by(Invoice.id.desc())
            )
        )

        fields = [
            "project", "number", "description",
            "amount", "due", "status"
        ]

    elif kind == "payments":

        title = "Payments"

        items = list(
            s.scalars(
                select(Payment)
                .where(Payment.company_id == u.company_id)
                .order_by(Payment.id.desc())
            )
        )

        fields = [
            "invoice", "amount", "date",
            "method", "note"
        ]

    invoices = list(
        s.scalars(
            select(Invoice)
            .where(Invoice.company_id == u.company_id)
        )
    )

    return page(
        request,
        "module.html",
        user=u,
        kind=kind,
        title=title,
        items=items,
        projects=projects,
        invoices=invoices,
        fields=fields
    )


# ============================================================
# DAILY REPORTS
# ============================================================

@app.post("/module/reports")
async def add_report(
    request: Request,
    project_id: int = Form(...),
    report_date: str = Form(...),
    weather: str = Form(""),
    work_done: str = Form(...),
    labor_hours: float = Form(0),
    materials: str = Form(""),
    equipment: str = Form(""),
    photo: UploadFile = File(None),
    s: Session = Depends(db)
):

    u = require_user(request, s)

    project_for(s, u, project_id)

    filename = ""

    if photo and photo.filename:

        suffix = Path(
            photo.filename
        ).suffix.lower()

        if suffix not in [
            ".jpg",
            ".jpeg",
            ".png",
            ".webp",
            ".pdf"
        ]:

            raise HTTPException(
                400,
                "Only image/PDF files allowed"
            )

        filename = secrets.token_hex(12) + suffix

        (UPLOAD_DIR / filename).write_bytes(
            await photo.read()
        )

    s.add(
        DailyReport(
            company_id=u.company_id,
            project_id=project_id,
            report_date=report_date,
            weather=weather,
            work_done=work_done,
            labor_hours=labor_hours,
            materials=materials,
            equipment=equipment,
            photo_name=filename
        )
    )

    s.commit()

    return RedirectResponse(
        "/module/reports",
        status_code=303
    )


# ============================================================
# CHANGE ORDERS
# ============================================================

@app.post("/module/change-orders")
def add_co(
    request: Request,
    project_id: int = Form(...),
    title: str = Form(...),
    details: str = Form(""),
    amount: float = Form(0),
    s: Session = Depends(db)
):

    u = require_user(request, s)

    project_for(s, u, project_id)

    s.add(
        ChangeOrder(
            company_id=u.company_id,
            project_id=project_id,
            title=title,
            details=details,
            amount=amount
        )
    )

    s.commit()

    return RedirectResponse(
        "/module/change-orders",
        status_code=303
    )


@app.post("/change-orders/{cid}/status")
def co_status(
    cid: int,
    request: Request,
    status: str = Form(...),
    s: Session = Depends(db)
):

    u = require_user(request, s)

    c = s.get(ChangeOrder, cid)

    if not c or c.company_id != u.company_id:

        raise HTTPException(
            404,
            "Not found"
        )

    if status not in [
        "pending",
        "approved",
        "rejected"
    ]:

        raise HTTPException(
            400,
            "Invalid status"
        )

    c.status = status

    s.commit()

    return RedirectResponse(
        "/module/change-orders",
        status_code=303
    )


# ============================================================
# EXPENSES
# ============================================================

@app.post("/module/expenses")
def add_exp(
    request: Request,
    project_id: int = Form(...),
    category: str = Form(...),
    description: str = Form(""),
    amount: float = Form(...),
    expense_date: str = Form(""),
    s: Session = Depends(db)
):

    u = require_user(request, s)

    project_for(s, u, project_id)

    s.add(
        Expense(
            company_id=u.company_id,
            project_id=project_id,
            category=category,
            description=description,
            amount=amount,
            expense_date=expense_date
        )
    )

    s.commit()

    return RedirectResponse(
        "/module/expenses",
        status_code=303
    )


# ============================================================
# INVOICES
# ============================================================

@app.post("/module/invoices")
def add_invoice(
    request: Request,
    project_id: int = Form(...),
    invoice_number: str = Form(...),
    description: str = Form(""),
    amount: float = Form(...),
    due_date: str = Form(""),
    s: Session = Depends(db)
):

    u = require_user(request, s)

    project_for(s, u, project_id)

    s.add(
        Invoice(
            company_id=u.company_id,
            project_id=project_id,
            invoice_number=invoice_number,
            description=description,
            amount=amount,
            due_date=due_date
        )
    )

    s.commit()

    return RedirectResponse(
        "/module/invoices",
        status_code=303
    )


# ============================================================
# PAYMENTS
# ============================================================

@app.post("/module/payments")
def add_payment(
    request: Request,
    invoice_id: int = Form(...),
    amount: float = Form(...),
    paid_date: str = Form(""),
    method: str = Form(""),
    note: str = Form(""),
    s: Session = Depends(db)
):

    u = require_user(request, s)

    i = s.get(Invoice, invoice_id)

    if not i or i.company_id != u.company_id:

        raise HTTPException(
            404,
            "Invoice not found"
        )

    s.add(
        Payment(
            company_id=u.company_id,
            invoice_id=invoice_id,
            amount=amount,
            paid_date=paid_date,
            method=method,
            note=note
        )
    )

    s.flush()

    paid = s.scalar(
        select(func.coalesce(func.sum(Payment.amount), 0))
        .where(Payment.invoice_id == invoice_id)
    )

    i.status = (
        "paid"
        if paid >= i.amount
        else "partially_paid"
    )

    s.commit()

    return RedirectResponse(
        "/module/payments",
        status_code=303
    )
