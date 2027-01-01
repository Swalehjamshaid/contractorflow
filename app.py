"""
ContractorFlow — isolated Brevo registration test app.

TEST ONLY:
- This app tests registration, OTP generation, Brevo API submission and OTP verification.
- It uses a separate `email_registration_tests` table.
- It does NOT modify the existing ContractorFlow companies/users tables.
- It is not a replacement for the full ContractorFlow production application.

Railway start command for this temporary test:
    uvicorn app:app --host 0.0.0.0 --port $PORT
"""

import os
import re
import json
import secrets
import hashlib
import logging
import urllib.request
import urllib.error
from datetime import datetime, timedelta
from html import escape

from fastapi import FastAPI, Form, HTTPException
from fastapi.responses import HTMLResponse
from sqlalchemy import create_engine, String, Integer, DateTime, select
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker
from pwdlib import PasswordHash

logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO").upper())
logger = logging.getLogger("contractorflow_brevo_test")

APP_NAME = os.getenv("APP_NAME", "ContractorFlow")
DATABASE_URL = os.getenv("DATABASE_URL", "").strip()
if not DATABASE_URL:
    raise RuntimeError("DATABASE_URL is missing. Set it in Railway Variables.")

if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql://", 1)
if DATABASE_URL.startswith("postgresql://"):
    DATABASE_URL = DATABASE_URL.replace(
        "postgresql://", "postgresql+psycopg://", 1
    )

engine = create_engine(DATABASE_URL, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
password_hash = PasswordHash.recommended()

BREVO_API_KEY = os.getenv("BREVO_API_KEY", "").strip()
BREVO_API_URL = os.getenv(
    "BREVO_API_URL", "https://api.brevo.com/v3/smtp/email"
).strip()
EMAIL_FROM = os.getenv("EMAIL_FROM", "").strip()
OTP_MINUTES = int(os.getenv("OTP_EXPIRE_MINUTES", "10"))
OTP_PEPPER = os.getenv("SECRET_KEY", "")
if not OTP_PEPPER:
    raise RuntimeError("SECRET_KEY is missing. Set a strong secret in Railway Variables.")

app = FastAPI(title=f"{APP_NAME} — Brevo Registration Test")


class Base(DeclarativeBase):
    pass


class EmailRegistrationTest(Base):
    __tablename__ = "email_registration_tests"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    email: Mapped[str] = mapped_column(String(255), index=True)
    company_name: Mapped[str] = mapped_column(String(180))
    otp_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


# Creates only the dedicated test table; does not drop or alter existing app tables.
Base.metadata.create_all(engine)


def send_brevo_email(recipient: str, otp: str) -> tuple[bool, str]:
    if not BREVO_API_KEY:
        return False, "BREVO_API_KEY is missing in Railway Variables."
    if not EMAIL_FROM:
        return False, "EMAIL_FROM is missing in Railway Variables."
    if not BREVO_API_URL.startswith("https://"):
        return False, "BREVO_API_URL must begin with https://."

    match = re.fullmatch(r"\s*(.*?)\s*<([^<>]+)>\s*", EMAIL_FROM)
    if match:
        sender_name = match.group(1).strip() or APP_NAME
        sender_email = match.group(2).strip()
    else:
        sender_name = APP_NAME
        sender_email = EMAIL_FROM

    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", sender_email):
        return False, "EMAIL_FROM is not a valid sender email address."

    payload = {
        "sender": {"name": sender_name, "email": sender_email},
        "to": [{"email": recipient}],
        "subject": f"{APP_NAME} registration test — verification code",
        "textContent": (
            f"Your {APP_NAME} test verification code is {otp}. "
            f"It expires in {OTP_MINUTES} minutes. Do not share this code."
        ),
        "htmlContent": (
            f"<p>Your {escape(APP_NAME)} test verification code is:</p>"
            f"<h1 style='letter-spacing:6px'>{otp}</h1>"
            f"<p>It expires in {OTP_MINUTES} minutes. Do not share this code.</p>"
        ),
    }
    req = urllib.request.Request(
        BREVO_API_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "api-key": BREVO_API_KEY,
            "accept": "application/json",
            "content-type": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as response:
            response_body = response.read().decode("utf-8", errors="replace")
            if 200 <= response.status < 300:
                logger.info(
                    "BREVO_TEST_ACCEPTED status=%s recipient=%s",
                    response.status, recipient
                )
                return True, f"Brevo accepted the email (HTTP {response.status})."
            logger.error("BREVO_TEST_UNEXPECTED_STATUS status=%s", response.status)
            return False, f"Brevo returned unexpected HTTP status {response.status}."
    except urllib.error.HTTPError as exc:
        # Brevo's response body is useful for diagnosis; never log the API key or OTP.
        body = exc.read().decode("utf-8", errors="replace")
        logger.error("BREVO_TEST_REJECTED status=%s response=%s", exc.code, body[:1200])
        return False, f"Brevo rejected the request (HTTP {exc.code}): {body[:500]}"
    except urllib.error.URLError as exc:
        reason = str(exc.reason)[:300]
        logger.error("BREVO_TEST_NETWORK_ERROR reason=%s", reason)
        return False, f"Network error contacting Brevo: {reason}"
    except Exception as exc:
        logger.exception("BREVO_TEST_SEND_EXCEPTION type=%s", type(exc).__name__)
        return False, f"Unexpected email sending error: {type(exc).__name__}."


def page(body: str, title: str = "ContractorFlow Brevo Test") -> HTMLResponse:
    return HTMLResponse(
        f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{escape(title)}</title>
<style>
body{{font-family:Arial,sans-serif;background:#f3f6fb;margin:0;padding:32px;color:#172033}}
main{{max-width:520px;margin:30px auto;background:white;padding:28px;border-radius:14px;box-shadow:0 8px 28px #17203312}}
h1{{font-size:24px;margin-top:0}}label{{display:block;margin:14px 0 6px;font-weight:600}}
input{{box-sizing:border-box;width:100%;padding:12px;border:1px solid #cbd5e1;border-radius:8px;font-size:16px}}
button{{margin-top:20px;padding:12px 18px;border:0;border-radius:8px;background:#17365d;color:white;font-size:16px;cursor:pointer}}
.note{{color:#475569;font-size:13px;line-height:1.5}}.result{{padding:12px;background:#eef5ff;border-radius:8px;line-height:1.5;overflow-wrap:anywhere}}
</style></head><body><main>{body}</main></body></html>"""
    )


@app.get("/", response_class=HTMLResponse)
def home():
    return page(
        "<h1>ContractorFlow Brevo registration test</h1>"
        "<p>This temporary test app checks OTP generation, Brevo email submission and verification.</p>"
        "<p><a href='/register'>Open registration test</a></p>"
        "<p class='note'>Test records are stored in a separate email_registration_tests table.</p>"
    )


@app.get("/health")
def health():
    return {
        "status": "ok",
        "service": "contractorflow-brevo-registration-test",
        "brevo_key_configured": bool(BREVO_API_KEY),
        "sender_configured": bool(EMAIL_FROM),
    }


@app.get("/register", response_class=HTMLResponse)
def register_form():
    return page(
        "<h1>Test registration</h1>"
        "<p class='note'>Enter an email address you can access. A six-digit OTP will be generated and sent using Brevo.</p>"
        "<form method='post' action='/register'>"
        "<label>Company name</label><input name='company_name' required maxlength='180'>"
        "<label>Email address</label><input name='email' type='email' required>"
        "<button type='submit'>Register and send OTP</button></form>"
    )


@app.post("/register", response_class=HTMLResponse)
def register(company_name: str = Form(...), email: str = Form(...)):
    company_name = company_name.strip()
    email = email.strip().lower()
    if not company_name:
        return page("<h1>Registration failed</h1><p>Company name is required.</p><a href='/register'>Back</a>")
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        return page("<h1>Registration failed</h1><p>Enter a valid email address.</p><a href='/register'>Back</a>")

    otp = f"{secrets.randbelow(900000) + 100000:06d}"
    db = SessionLocal()
    try:
        row = EmailRegistrationTest(
            email=email,
            company_name=company_name,
            otp_hash=password_hash.hash(otp + OTP_PEPPER),
            expires_at=datetime.utcnow() + timedelta(minutes=OTP_MINUTES),
        )
        db.add(row)
        db.commit()
        db.refresh(row)

        logger.info("TEST_OTP_GENERATED registration_id=%s recipient=%s", row.id, email)
        sent, detail = send_brevo_email(email, otp)
        if not sent:
            logger.error(
                "TEST_REGISTRATION_EMAIL_FAILED registration_id=%s recipient=%s detail=%s",
                row.id, email, detail
            )
            return page(
                "<h1>Email sending failed</h1>"
                f"<div class='result'>{escape(detail)}</div>"
                "<p>Your test record was saved, but email was not accepted. Check Railway logs.</p>"
                "<a href='/register'>Try again</a>"
            )
        logger.info("TEST_REGISTRATION_EMAIL_ACCEPTED registration_id=%s recipient=%s", row.id, email)
        return page(
            "<h1>OTP email accepted by Brevo</h1>"
            f"<div class='result'>{escape(detail)}</div>"
            "<p>Check your inbox and spam folder. Enter the six-digit code below.</p>"
            "<form method='post' action='/verify-email'>"
            f"<input type='hidden' name='registration_id' value='{row.id}'>"
            "<label>Six-digit verification code</label>"
            "<input name='code' inputmode='numeric' pattern='[0-9]{6}' minlength='6' maxlength='6' required>"
            "<button type='submit'>Verify email</button></form>"
        )
    finally:
        db.close()


@app.post("/verify-email", response_class=HTMLResponse)
def verify_email(registration_id: int = Form(...), code: str = Form(...)):
    if not re.fullmatch(r"\d{6}", code.strip()):
        return page("<h1>Verification failed</h1><p>Enter a six-digit code.</p>")
    db = SessionLocal()
    try:
        row = db.get(EmailRegistrationTest, registration_id)
        if not row:
            return page("<h1>Verification failed</h1><p>Test registration not found.</p>")
        if row.verified_at:
            return page("<h1>Already verified</h1><p>This test email has already been verified.</p>")
        if row.expires_at < datetime.utcnow():
            return page("<h1>Code expired</h1><p>Register again to generate a new code.</p>")
        if not password_hash.verify(code.strip() + OTP_PEPPER, row.otp_hash):
            return page("<h1>Incorrect code</h1><p>The code did not match. Try again.</p>")
        row.verified_at = datetime.utcnow()
        db.commit()
        logger.info("TEST_EMAIL_VERIFIED registration_id=%s recipient=%s", row.id, row.email)
        return page(
            "<h1>Registration test successful</h1>"
            f"<p>Email verified for <strong>{escape(row.email)}</strong>.</p>"
            "<p>Brevo email submission and six-digit OTP verification both worked.</p>"
        )
    finally:
        db.close()
