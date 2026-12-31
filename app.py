import os, secrets, smtplib, logging, re, ssl
from io import BytesIO
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter
import config
from datetime import datetime, timedelta
from email.message import EmailMessage
from typing import Optional
from pathlib import Path
from fastapi import FastAPI, Request, Form, Depends, HTTPException, UploadFile, File
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware
from sqlalchemy import create_engine, String, Integer, DateTime, ForeignKey, Boolean, Text, Float, select, func, text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker, Session
from pwdlib import PasswordHash

logger=logging.getLogger('contractorflow')
APP_NAME=config.APP_NAME
DATABASE_URL=os.getenv('DATABASE_URL','sqlite:///./contractorflow.db')
if DATABASE_URL.startswith('postgres://'): DATABASE_URL=DATABASE_URL.replace('postgres://','postgresql://',1)
if DATABASE_URL.startswith('postgresql://'): DATABASE_URL=DATABASE_URL.replace('postgresql://','postgresql+psycopg://',1)
engine=create_engine(DATABASE_URL,connect_args={'check_same_thread':False} if DATABASE_URL.startswith('sqlite') else {},pool_pre_ping=True)
SessionLocal=sessionmaker(bind=engine,autoflush=False,expire_on_commit=False)
password_hash=PasswordHash.recommended()
app=FastAPI(title=APP_NAME)
app.add_middleware(SessionMiddleware,secret_key=os.getenv('SECRET_KEY','dev-only-change-this-secret-key-please'),https_only=os.getenv('APP_ENV')=='production',same_site='lax')
BASE_DIR = Path(__file__).resolve().parent
templates=Jinja2Templates(directory=str(BASE_DIR / 'templates'))
UPLOAD_DIR=Path(os.getenv('UPLOAD_DIR', str(BASE_DIR / 'uploads'))).expanduser(); UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
app.mount('/static', StaticFiles(directory=str(BASE_DIR / 'static')), name='static')
app.mount('/uploads',StaticFiles(directory=str(UPLOAD_DIR)),name='uploads')
ROLES=['owner_admin','operations_manager','project_manager','site_supervisor','estimator','finance']
ROLE_LABELS={'owner_admin':'Owner / Admin','operations_manager':'Operations Manager','project_manager':'Project Manager','site_supervisor':'Site Supervisor','estimator':'Estimator','finance':'Finance'}
class Base(DeclarativeBase): pass
class Company(Base):
 __tablename__='companies'; id:Mapped[int]=mapped_column(primary_key=True); name:Mapped[str]=mapped_column(String(180)); created_at:Mapped[datetime]=mapped_column(DateTime,default=datetime.utcnow)
class User(Base):
 __tablename__='users'; id:Mapped[int]=mapped_column(primary_key=True); company_id:Mapped[int]=mapped_column(ForeignKey('companies.id'),index=True); email:Mapped[str]=mapped_column(String(255),unique=True,index=True); password_hash:Mapped[str]=mapped_column(String(255)); role:Mapped[str]=mapped_column(String(40),default='site_supervisor'); verified:Mapped[bool]=mapped_column(Boolean,default=False); active:Mapped[bool]=mapped_column(Boolean,default=True); verify_token:Mapped[Optional[str]]=mapped_column(String(128),nullable=True); verify_expires:Mapped[Optional[datetime]]=mapped_column(DateTime,nullable=True); full_name:Mapped[str]=mapped_column(String(180),default=''); verification_code_hash:Mapped[Optional[str]]=mapped_column(String(255),nullable=True); verification_expires_at:Mapped[Optional[datetime]]=mapped_column(DateTime,nullable=True); otp_last_sent_at:Mapped[Optional[datetime]]=mapped_column(DateTime,nullable=True); otp_window_started_at:Mapped[Optional[datetime]]=mapped_column(DateTime,nullable=True); otp_sent_count:Mapped[int]=mapped_column(Integer,default=0); otp_attempts:Mapped[int]=mapped_column(Integer,default=0); created_at:Mapped[datetime]=mapped_column(DateTime,default=datetime.utcnow)
class Project(Base):
 __tablename__='projects'; id:Mapped[int]=mapped_column(primary_key=True); company_id:Mapped[int]=mapped_column(ForeignKey('companies.id'),index=True); name:Mapped[str]=mapped_column(String(200)); client:Mapped[str]=mapped_column(String(180),default=''); address:Mapped[str]=mapped_column(String(300),default=''); budget:Mapped[float]=mapped_column(Float,default=0); status:Mapped[str]=mapped_column(String(30),default='active'); start_date:Mapped[str]=mapped_column(String(30),default=''); end_date:Mapped[str]=mapped_column(String(30),default=''); created_at:Mapped[datetime]=mapped_column(DateTime,default=datetime.utcnow)
class Task(Base):
 __tablename__='tasks'; id:Mapped[int]=mapped_column(primary_key=True); company_id:Mapped[int]=mapped_column(ForeignKey('companies.id'),index=True); project_id:Mapped[Optional[int]]=mapped_column(ForeignKey('projects.id'),nullable=True); created_by:Mapped[int]=mapped_column(ForeignKey('users.id')); assigned_to:Mapped[Optional[int]]=mapped_column(ForeignKey('users.id'),nullable=True); title:Mapped[str]=mapped_column(String(200)); description:Mapped[str]=mapped_column(Text,default=''); status:Mapped[str]=mapped_column(String(30),default='open'); created_at:Mapped[datetime]=mapped_column(DateTime,default=datetime.utcnow)
class DailyReport(Base):
 __tablename__='daily_reports'; id:Mapped[int]=mapped_column(primary_key=True); company_id:Mapped[int]=mapped_column(ForeignKey('companies.id'),index=True); project_id:Mapped[int]=mapped_column(ForeignKey('projects.id')); report_date:Mapped[str]=mapped_column(String(30)); weather:Mapped[str]=mapped_column(String(100),default=''); work_done:Mapped[str]=mapped_column(Text); labor_hours:Mapped[float]=mapped_column(Float,default=0); materials:Mapped[str]=mapped_column(Text,default=''); equipment:Mapped[str]=mapped_column(Text,default=''); photo_name:Mapped[str]=mapped_column(String(255),default=''); created_at:Mapped[datetime]=mapped_column(DateTime,default=datetime.utcnow)
class ChangeOrder(Base):
 __tablename__='change_orders'; id:Mapped[int]=mapped_column(primary_key=True); company_id:Mapped[int]=mapped_column(ForeignKey('companies.id'),index=True); project_id:Mapped[int]=mapped_column(ForeignKey('projects.id')); title:Mapped[str]=mapped_column(String(200)); details:Mapped[str]=mapped_column(Text,default=''); amount:Mapped[float]=mapped_column(Float,default=0); status:Mapped[str]=mapped_column(String(30),default='pending'); created_at:Mapped[datetime]=mapped_column(DateTime,default=datetime.utcnow)
class Invoice(Base):
 __tablename__='invoices'; id:Mapped[int]=mapped_column(primary_key=True); company_id:Mapped[int]=mapped_column(ForeignKey('companies.id'),index=True); project_id:Mapped[int]=mapped_column(ForeignKey('projects.id')); invoice_number:Mapped[str]=mapped_column(String(60)); description:Mapped[str]=mapped_column(Text,default=''); amount:Mapped[float]=mapped_column(Float,default=0); due_date:Mapped[str]=mapped_column(String(30),default=''); status:Mapped[str]=mapped_column(String(30),default='unpaid'); created_at:Mapped[datetime]=mapped_column(DateTime,default=datetime.utcnow)
class Payment(Base):
 __tablename__='payments'; id:Mapped[int]=mapped_column(primary_key=True); company_id:Mapped[int]=mapped_column(ForeignKey('companies.id'),index=True); invoice_id:Mapped[int]=mapped_column(ForeignKey('invoices.id')); amount:Mapped[float]=mapped_column(Float,default=0); paid_date:Mapped[str]=mapped_column(String(30),default=''); method:Mapped[str]=mapped_column(String(80),default=''); note:Mapped[str]=mapped_column(Text,default='')
class Expense(Base):
 __tablename__='expenses'; id:Mapped[int]=mapped_column(primary_key=True); company_id:Mapped[int]=mapped_column(ForeignKey('companies.id'),index=True); project_id:Mapped[int]=mapped_column(ForeignKey('projects.id')); category:Mapped[str]=mapped_column(String(100)); description:Mapped[str]=mapped_column(Text,default=''); amount:Mapped[float]=mapped_column(Float,default=0); expense_date:Mapped[str]=mapped_column(String(30),default='')
Base.metadata.create_all(engine)
# Safe additive migration for existing ContractorFlow databases. Never drops or recreates data.
with engine.begin() as conn:
 for column, definition in [
  ('full_name', "VARCHAR(180) NOT NULL DEFAULT ''"),
  ('verification_code_hash', "VARCHAR(255)"),
  ('verification_expires_at', "TIMESTAMP"),
  ('otp_last_sent_at', "TIMESTAMP"),
  ('otp_window_started_at', "TIMESTAMP"),
  ('otp_sent_count', "INTEGER NOT NULL DEFAULT 0"),
  ('otp_attempts', "INTEGER NOT NULL DEFAULT 0"),
 ]:
  conn.execute(text(f"ALTER TABLE users ADD COLUMN IF NOT EXISTS {column} {definition}"))

def db():
 s=SessionLocal()
 try: yield s
 finally: s.close()
def current_user(request,s):
 uid=request.session.get('uid'); u=s.get(User,uid) if uid else None
 return u if u and u.active and u.verified else None
def require_user(request,s):
 u=current_user(request,s)
 if not u: raise HTTPException(401,'Please sign in with a verified account.')
 return u
def _smtp_send_message(msg, recipient):
    """
    Deliver mail through Gmail SMTP using implicit TLS (SSL) on port 465
    by default. Supports SMTP_PASSWORD and the legacy SMTP_PASS variable.
    Never logs credentials or verification codes.
    """
    host = os.getenv("SMTP_HOST", "smtp.gmail.com").strip()
    user = os.getenv("SMTP_USER", "").strip()
    password = (
        os.getenv("SMTP_PASSWORD")
        or os.getenv("SMTP_PASS")
        or ""
    ).strip()
    sender = os.getenv("SMTP_FROM", user).strip()

    # ContractorFlow's verified Colab configuration is Gmail SSL/465.
    # Default to that mode so a missing SMTP_USE_SSL variable does not
    # accidentally switch the application to STARTTLS/587.
    ssl_setting = os.getenv("SMTP_USE_SSL", "true").strip().lower()
    use_ssl = ssl_setting in ("1", "true", "yes", "on")
    try:
        port = int(os.getenv("SMTP_PORT", "465" if use_ssl else "587"))
    except (TypeError, ValueError):
        logger.error("SMTP_PORT must be a valid integer.")
        return False

    if not recipient or not all((host, user, password, sender)):
        logger.error(
            "SMTP configuration incomplete. Required: SMTP_HOST, SMTP_USER, "
            "SMTP_PASSWORD (or SMTP_PASS), and SMTP_FROM."
        )
        return False

    if use_ssl and port != 465:
        logger.error("SMTP_USE_SSL=true requires SMTP_PORT=465 for Gmail.")
        return False
    if not use_ssl and port == 465:
        logger.error("Gmail port 465 requires SMTP_USE_SSL=true.")
        return False

    # Ensure a single, valid From/To header.
    msg["From"] = sender
    msg["To"] = recipient

    try:
        context = ssl.create_default_context()

        if use_ssl:
            # Same transport that was successfully tested in Google Colab.
            with smtplib.SMTP_SSL(
                host,
                port,
                context=context,
                timeout=30
            ) as smtp:
                smtp.ehlo()
                smtp.login(user, password)
                refused = smtp.send_message(msg)
        else:
            # Optional Gmail STARTTLS mode on port 587.
            with smtplib.SMTP(host, port, timeout=30) as smtp:
                smtp.ehlo()
                smtp.starttls(context=context)
                smtp.ehlo()
                smtp.login(user, password)
                refused = smtp.send_message(msg)

        if refused:
            logger.error(
                "SMTP refused recipient(s): %s",
                ", ".join(refused.keys())
            )
            return False

        logger.info(
            "SMTP accepted message for recipient %s via %s:%s (SSL=%s).",
            recipient, host, port, use_ssl
        )
        return True

    except smtplib.SMTPAuthenticationError:
        logger.exception(
            "Gmail SMTP authentication failed. Check SMTP_USER and "
            "the Google App Password stored in Railway variables."
        )
        return False
    except smtplib.SMTPRecipientsRefused:
        logger.exception("SMTP server refused recipient %s.", recipient)
        return False
    except (smtplib.SMTPException, OSError, ssl.SSLError):
        logger.exception("SMTP transport failed for recipient %s.", recipient)
        return False
    except Exception:
        logger.exception("Unexpected email delivery failure for %s.", recipient)
        return False


def send_email(to_email, subject, body):
 """Send a plain-text application email, such as a team invitation."""
 msg = EmailMessage()
 msg["Subject"] = subject
 msg.set_content(body)
 return _smtp_send_message(msg, to_email)


def generate_otp():
 return f"{secrets.randbelow(900000)+100000:06d}"

def send_otp_email(to_email, code):
    """Send a six-digit ContractorFlow verification code by email."""
    if not re.fullmatch(r"\\d{6}", str(code)):
        logger.error("Refusing to send an OTP that is not exactly six digits.")
        return False

    subject = f"{APP_NAME} email verification code"
    expiry = int(config.AUTH.get("otp_expiry_minutes", 10))
    body = (
        f"Welcome to {APP_NAME}.\\n\\n"
        f"Your email verification code is: {code}\\n\\n"
        f"This code expires in {expiry} minutes. "
        "If you did not request this account, you can ignore this email.\\n"
        "For your security, never share this code with anyone."
    )

    msg = EmailMessage()
    msg["Subject"] = subject
    msg.set_content(body)
    msg.add_alternative(
        f"""<html><body style="font-family:Arial,sans-serif;color:#172033">
        <div style="max-width:520px;margin:auto;padding:28px;border:1px solid #e5e7eb;border-radius:12px">
          <h2>{APP_NAME}</h2>
          <p>Use this code to verify your email address:</p>
          <div style="font-size:32px;letter-spacing:8px;font-weight:bold;padding:18px;background:#f3f6fa;text-align:center">{code}</div>
          <p>This code expires in {expiry} minutes.</p>
          <p>If you did not request this account, ignore this email. Never share this code.</p>
        </div></body></html>""",
        subtype="html"
    )
    return _smtp_send_message(msg, to_email)


def issue_otp(u,s):
 now=datetime.utcnow()
 cooldown=int(config.AUTH.get("resend_cooldown_seconds",60))
 hourly_max=int(config.AUTH.get("max_resends_per_hour",5))
 if u.otp_last_sent_at and (now-u.otp_last_sent_at).total_seconds()<cooldown:
  raise HTTPException(429,f"Please wait {cooldown} seconds before requesting another code.")
 if not u.otp_window_started_at or (now-u.otp_window_started_at).total_seconds()>=3600:
  u.otp_window_started_at=now; u.otp_sent_count=0
 if (u.otp_sent_count or 0)>=hourly_max:
  raise HTTPException(429,"Verification resend limit reached. Try again later.")
 code=generate_otp()
 u.verification_code_hash=password_hash.hash(code)
 u.verification_expires_at=now+timedelta(minutes=int(config.AUTH.get("otp_expiry_minutes",10)))
 u.otp_last_sent_at=now; u.otp_sent_count=(u.otp_sent_count or 0)+1; u.otp_attempts=0
 s.commit()
 return code

def public_base_url(request):
 configured=(config.PUBLIC_BASE_URL or os.getenv('PUBLIC_BASE_URL','').strip().rstrip('/'))
 return configured or str(request.base_url).rstrip('/')
def page(request,name,**ctx): return templates.TemplateResponse(name,{'request':request,'app_name':APP_NAME,'role_labels':ROLE_LABELS,**ctx})
def project_for(s,u,pid):
 p=s.get(Project,pid)
 if not p or p.company_id!=u.company_id: raise HTTPException(404,'Project not found')
 return p
@app.get('/health')
def health():
 return {'status':'ok','service':'contractorflow'}

@app.get('/ready')
def readiness(s:Session=Depends(db)):
 s.execute(select(1))
 return {'status':'ready','database':'connected'}

@app.get('/reports/excel')
def export_excel_report(request:Request,s:Session=Depends(db)):
 u=require_user(request,s)
 if not config.FEATURES.get('excel_reports',True):
  raise HTTPException(404,'Excel reports are disabled in config.py')
 wb=Workbook()
 summary=wb.active
 summary.title='Executive Summary'
 projects=list(s.scalars(select(Project).where(Project.company_id==u.company_id).order_by(Project.id)))
 tasks=list(s.scalars(select(Task).where(Task.company_id==u.company_id).order_by(Task.id)))
 daily=list(s.scalars(select(DailyReport).where(DailyReport.company_id==u.company_id).order_by(DailyReport.id)))
 changes=list(s.scalars(select(ChangeOrder).where(ChangeOrder.company_id==u.company_id).order_by(ChangeOrder.id)))
 expenses=list(s.scalars(select(Expense).where(Expense.company_id==u.company_id).order_by(Expense.id)))
 invoices=list(s.scalars(select(Invoice).where(Invoice.company_id==u.company_id).order_by(Invoice.id)))
 payments=list(s.scalars(select(Payment).where(Payment.company_id==u.company_id).order_by(Payment.id)))
 users=list(s.scalars(select(User).where(User.company_id==u.company_id).order_by(User.id)))
 total_budget=sum(float(p.budget or 0) for p in projects)
 total_expenses=sum(float(x.amount or 0) for x in expenses)
 total_invoiced=sum(float(x.amount or 0) for x in invoices)
 total_paid=sum(float(x.amount or 0) for x in payments)
 summary_rows=[
  [config.EXCEL_REPORTS.get('title','ContractorFlow Report')],
  ['Company', s.get(Company,u.company_id).name if s.get(Company,u.company_id) else ''],
  ['Generated at',datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')],
  ['Currency',config.CURRENCY_CODE],
  [],
  ['Metric','Value'],
  ['Projects',len(projects)],
  ['Tasks',len(tasks)],
  ['Daily site reports',len(daily)],
  ['Change orders',len(changes)],
  ['Pending change orders',sum(1 for x in changes if x.status=='pending')],
  ['Total project budgets',total_budget],
  ['Total expenses',total_expenses],
  ['Total invoiced',total_invoiced],
  ['Payments received',total_paid],
  ['Outstanding invoices',max(0,total_invoiced-total_paid)],
  ['Team members',len(users)],
 ]
 for row in summary_rows: summary.append(row)
 def add_sheet(title,headers,rows):
  ws=wb.create_sheet(title)
  ws.append(headers)
  for row in rows: ws.append(list(row))
  if config.EXCEL_REPORTS.get('freeze_headers',True): ws.freeze_panes='A2'
  if config.EXCEL_REPORTS.get('auto_filter',True) and ws.max_row>1: ws.auto_filter.ref=ws.dimensions
  return ws
 add_sheet('Projects',['ID','Project','Client','Address','Budget','Status','Start Date','End Date','Created At'],
  [(p.id,p.name,p.client,p.address,p.budget,p.status,p.start_date,p.end_date,p.created_at.strftime('%Y-%m-%d') if p.created_at else '') for p in projects])
 add_sheet('Tasks',['ID','Project ID','Title','Description','Status','Created By','Assigned To','Created At'],
  [(t.id,t.project_id,t.title,t.description,t.status,t.created_by,t.assigned_to,t.created_at.strftime('%Y-%m-%d') if t.created_at else '') for t in tasks])
 add_sheet('Daily Reports',['ID','Project ID','Date','Weather','Work Completed','Labour Hours','Materials','Equipment','Attachment'],
  [(x.id,x.project_id,x.report_date,x.weather,x.work_done,x.labor_hours,x.materials,x.equipment,x.photo_name) for x in daily])
 add_sheet('Change Orders',['ID','Project ID','Title','Details','Amount','Status','Created At'],
  [(x.id,x.project_id,x.title,x.details,x.amount,x.status,x.created_at.strftime('%Y-%m-%d') if x.created_at else '') for x in changes])
 add_sheet('Expenses',['ID','Project ID','Category','Description','Amount','Date'],
  [(x.id,x.project_id,x.category,x.description,x.amount,x.expense_date) for x in expenses])
 add_sheet('Invoices',['ID','Project ID','Invoice Number','Description','Amount','Due Date','Status','Created At'],
  [(x.id,x.project_id,x.invoice_number,x.description,x.amount,x.due_date,x.status,x.created_at.strftime('%Y-%m-%d') if x.created_at else '') for x in invoices])
 add_sheet('Payments',['ID','Invoice ID','Amount','Paid Date','Method','Note'],
  [(x.id,x.invoice_id,x.amount,x.paid_date,x.method,x.note) for x in payments])
 if config.EXCEL_REPORTS.get('include_team',True):
  add_sheet('Team',['ID','Email','Role','Verified','Active','Joined'],
   [(x.id,x.email,ROLE_LABELS.get(x.role,x.role),bool(x.verified),bool(x.active),x.created_at.strftime('%Y-%m-%d') if x.created_at else '') for x in users])
 # Style all worksheets consistently and make columns readable.
 for ws in wb.worksheets:
  ws.sheet_view.showGridLines=False
  for cell in ws[1]:
   cell.font=Font(bold=True,color='FFFFFF',size=12)
   cell.fill=PatternFill('solid',fgColor='17365D')
   cell.alignment=Alignment(vertical='center',wrap_text=True)
  ws.row_dimensions[1].height=24
  for col in ws.columns:
   letter=get_column_letter(col[0].column)
   max_len=max((len(str(c.value)) if c.value is not None else 0) for c in col)
   ws.column_dimensions[letter].width=min(max(max_len+2,12),48)
   for cell in col[1:]:
    cell.alignment=Alignment(vertical='top',wrap_text=True)
  if ws.title=='Executive Summary':
   for cell in ws[1]:
    cell.font=Font(bold=True,size=16,color='FFFFFF')
    cell.fill=PatternFill('solid',fgColor='17365D')
   for row in range(7,ws.max_row+1):
    ws.cell(row,1).font=Font(bold=True,color='17365D')
  if ws.max_row>1 and ws.title!='Executive Summary':
   ws.auto_filter.ref=ws.dimensions
 output=BytesIO()
 wb.save(output)
 output.seek(0)
 from fastapi.responses import StreamingResponse
 filename='contractorflow-report-'+datetime.utcnow().strftime('%Y%m%d-%H%M%S')+'.xlsx'
 return StreamingResponse(output,media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
  headers={'Content-Disposition':f'attachment; filename="{filename}"'})
@app.get('/',response_class=HTMLResponse)
def home(request:Request,s:Session=Depends(db)):
 if current_user(request,s): return RedirectResponse('/dashboard',303)
 return page(request,'home.html')
@app.get('/register',response_class=HTMLResponse)
def register_page(request:Request): return page(request,'register.html',error=None)

@app.post('/register',response_class=HTMLResponse)
def register(request:Request,company_name:str=Form(''),email:str=Form(...),password:str=Form(...),full_name:str=Form(''),company:str=Form(''),s:Session=Depends(db)):
 email=email.strip().lower(); company_name=(company_name or company).strip(); full_name=full_name.strip()
 if not company_name: return page(request,'register.html',error='Enter your company name.')
 if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+",email): return page(request,'register.html',error='Enter a valid email address.')
 if len(password)<int(config.AUTH.get("password_min_length",8)): return page(request,'register.html',error=f"Use a password with at least {config.AUTH.get('password_min_length',8)} characters.")
 existing=s.scalar(select(User).where(func.lower(User.email)==email))
 if existing:
  if not existing.verified and existing.active:
   return RedirectResponse('/verify-email?email='+email,303)
  return page(request,'register.html',error='This email is already registered. Please sign in.')
 c=Company(name=company_name); s.add(c); s.flush()
 u=User(company_id=c.id,email=email,password_hash=password_hash.hash(password),role='owner_admin',verified=False,active=True,full_name=full_name)
 s.add(u); s.flush()
 try: code=issue_otp(u,s)
 except HTTPException as e:
  s.rollback(); return page(request,'register.html',error=e.detail)
 sent=send_otp_email(email,code)
 if not sent:
  return page(request,'message.html',title='Email delivery failed',message='Your account is pending verification, but the email provider did not accept the message. Check SMTP settings and use Resend code.',extra='',email=email)
 return RedirectResponse('/verify-email?email='+email,303)

@app.get('/verify-email',response_class=HTMLResponse)
def verify_email_page(request:Request,email:str=''):
 return page(request,'verify_email.html',email=email,error=None,notice=None)

@app.post('/verify-email',response_class=HTMLResponse)
def verify_email_form(request:Request,email:str=Form(...),code:str=Form(...),s:Session=Depends(db)):
 email=email.strip().lower(); code=code.strip()
 u=s.scalar(select(User).where(func.lower(User.email)==email,User.active==True))
 if not u: return page(request,'verify_email.html',email=email,error='Unable to verify this account. Check the email address or register again.',notice=None)
 if u.verified: return page(request,'message.html',title='Already verified',message='This email address is already verified. You can sign in.',extra='')
 if not re.fullmatch(r"\d{6}",code): return page(request,'verify_email.html',email=email,error='Enter the six-digit code.',notice=None)
 if not u.verification_code_hash or not u.verification_expires_at or u.verification_expires_at<datetime.utcnow():
  return page(request,'verify_email.html',email=email,error='This code has expired. Request a new code.',notice=None)
 max_attempts=int(config.AUTH.get("max_otp_attempts",5))
 if (u.otp_attempts or 0)>=max_attempts:
  return page(request,'verify_email.html',email=email,error='Too many incorrect attempts. Request a new code.',notice=None)
 if not password_hash.verify(code,u.verification_code_hash):
  u.otp_attempts=(u.otp_attempts or 0)+1; s.commit()
  return page(request,'verify_email.html',email=email,error='Incorrect verification code.',notice=None)
 u.verified=True; u.verification_code_hash=None; u.verification_expires_at=None; u.otp_attempts=0
 u.verify_token=None; u.verify_expires=None
 s.commit()
 return page(request,'message.html',title='Registration successful',message='Your email is verified and your ContractorFlow account is registered. You can now sign in.',extra='')

@app.post('/resend-verification',response_class=HTMLResponse)
def resend_verification(request:Request,email:str=Form(...),s:Session=Depends(db)):
 email=email.strip().lower(); u=s.scalar(select(User).where(func.lower(User.email)==email,User.active==True))
 generic='If an active, unverified account exists for this email, a new verification code will be sent.'
 if not u or u.verified: return page(request,'message.html',title='Check your email',message=generic,extra='')
 try: code=issue_otp(u,s)
 except HTTPException as e: return page(request,'verify_email.html',email=email,error=str(e.detail),notice=None)
 if send_otp_email(email,code):
  return page(request,'verify_email.html',email=email,error=None,notice='A new six-digit code has been sent.')
 return page(request,'verify_email.html',email=email,error='Email delivery failed. Check SMTP settings and try again.',notice=None)

# Versioned JSON API for mobile/web clients. Codes are never returned by these endpoints.
from pydantic import BaseModel, EmailStr, Field
class RegisterPayload(BaseModel):
 full_name:str=Field(default="",max_length=180)
 email:EmailStr
 password:str=Field(min_length=8,max_length=128)
 company_name:str=Field(min_length=1,max_length=180)
class VerifyPayload(BaseModel):
 email:EmailStr
 code:str=Field(pattern=r"^\d{6}$")
class ResendPayload(BaseModel):
 email:EmailStr

@app.post('/api/v1/auth/register')
def api_register(payload:RegisterPayload,s:Session=Depends(db)):
 email=str(payload.email).lower()
 if s.scalar(select(User).where(func.lower(User.email)==email)):
  raise HTTPException(409,"Email is already registered or pending verification.")
 c=Company(name=payload.company_name.strip()); s.add(c); s.flush()
 u=User(company_id=c.id,email=email,password_hash=password_hash.hash(payload.password),role='owner_admin',verified=False,full_name=payload.full_name.strip())
 s.add(u); s.flush()
 try: code=issue_otp(u,s)
 except HTTPException: raise
 if not send_otp_email(email,code):
  raise HTTPException(503,"Email delivery failed. Check SMTP configuration and request a new code.")
 return {"message":"Verification code sent. Complete email verification to activate your account.","email":email}

@app.post('/api/v1/auth/verify-email')
def api_verify(payload:VerifyPayload,s:Session=Depends(db)):
 u=s.scalar(select(User).where(func.lower(User.email)==str(payload.email).lower()))
 if not u: raise HTTPException(400,"Invalid email or verification code.")
 if u.verified: raise HTTPException(409,"Email is already verified.")
 if not u.verification_code_hash or not u.verification_expires_at or u.verification_expires_at<datetime.utcnow():
  raise HTTPException(400,"Verification code expired. Request a new code.")
 if (u.otp_attempts or 0)>=int(config.AUTH.get("max_otp_attempts",5)):
  raise HTTPException(429,"Too many incorrect attempts. Request a new code.")
 if not password_hash.verify(payload.code,u.verification_code_hash):
  u.otp_attempts=(u.otp_attempts or 0)+1; s.commit()
  raise HTTPException(400,"Invalid verification code.")
 u.verified=True; u.verification_code_hash=None; u.verification_expires_at=None; u.otp_attempts=0; s.commit()
 return {"message":"User registered successfully","is_verified":True}

@app.post('/api/v1/auth/resend-verification')
def api_resend(payload:ResendPayload,s:Session=Depends(db)):
 email=str(payload.email).lower(); u=s.scalar(select(User).where(func.lower(User.email)==email))
 generic={"message":"If an active, unverified account exists, a new verification code will be sent."}
 if not u or u.verified: return generic
 try: code=issue_otp(u,s)
 except HTTPException as e: raise e
 if not send_otp_email(email,code): raise HTTPException(503,"Email delivery failed. Check SMTP settings.")
 return generic

@app.get('/login',response_class=HTMLResponse)
def login_page(request:Request):return page(request,'login.html',error=None)
@app.post('/login')
def login(request:Request,email:str=Form(...),password:str=Form(...),s:Session=Depends(db)):
 u=s.scalar(select(User).where(User.email==email.strip().lower()))
 if not u or not password_hash.verify(password,u.password_hash):return page(request,'login.html',error='Incorrect email or password.')
 if not u.active:return page(request,'login.html',error='Your account is disabled.')
 if not u.verified:return page(request,'login.html',error='Please verify your email before signing in.')
 request.session.clear();request.session['uid']=u.id;return RedirectResponse('/dashboard',303)
@app.post('/logout')
def logout(request:Request):request.session.clear();return RedirectResponse('/',303)
@app.get('/dashboard',response_class=HTMLResponse)
def dashboard(request:Request,s:Session=Depends(db)):
 u=require_user(request,s); projects=list(s.scalars(select(Project).where(Project.company_id==u.company_id).order_by(Project.id.desc()))); users=list(s.scalars(select(User).where(User.company_id==u.company_id,User.active==True)))
 totals={'projects':len(projects),'tasks':s.scalar(select(func.count(Task.id)).where(Task.company_id==u.company_id)) or 0,'reports':s.scalar(select(func.count(DailyReport.id)).where(DailyReport.company_id==u.company_id)) or 0,'pending':s.scalar(select(func.count(ChangeOrder.id)).where(ChangeOrder.company_id==u.company_id,ChangeOrder.status=='pending')) or 0,'invoiced':s.scalar(select(func.coalesce(func.sum(Invoice.amount),0)).where(Invoice.company_id==u.company_id)) or 0,'expenses':s.scalar(select(func.coalesce(func.sum(Expense.amount),0)).where(Expense.company_id==u.company_id)) or 0}
 tasks=list(s.scalars(select(Task).where(Task.company_id==u.company_id).order_by(Task.id.desc()).limit(8)))
 return page(request,'dashboard.html',user=u,projects=projects,users=users,tasks=tasks,totals=totals,roles=ROLES)
@app.post('/projects')
def add_project(request:Request,name:str=Form(...),client:str=Form(''),address:str=Form(''),budget:float=Form(0),start_date:str=Form(''),end_date:str=Form(''),s:Session=Depends(db)):
 u=require_user(request,s)
 if u.role not in ['owner_admin','operations_manager','project_manager']:raise HTTPException(403,'Not permitted')
 s.add(Project(company_id=u.company_id,name=name.strip(),client=client,address=address,budget=budget,start_date=start_date,end_date=end_date));s.commit();return RedirectResponse('/dashboard',303)
@app.post('/tasks')
def create_task(request:Request,title:str=Form(...),description:str=Form(''),assigned_to:str=Form(''),project_id:str=Form(''),s:Session=Depends(db)):
 u=require_user(request,s)
 if u.role not in ['owner_admin','operations_manager','project_manager']:raise HTTPException(403,'Not permitted')
 assignee=int(assigned_to) if assigned_to else None
 if assignee and (not s.get(User,assignee) or s.get(User,assignee).company_id!=u.company_id):raise HTTPException(400,'Invalid assignee')
 pid=int(project_id) if project_id else None
 if pid:project_for(s,u,pid)
 s.add(Task(company_id=u.company_id,created_by=u.id,assigned_to=assignee,project_id=pid,title=title,description=description));s.commit();return RedirectResponse('/dashboard',303)
@app.post('/tasks/{tid}/status')
def task_status(tid:int,request:Request,status:str=Form(...),s:Session=Depends(db)):
 u=require_user(request,s);t=s.get(Task,tid)
 if not t or t.company_id!=u.company_id:raise HTTPException(404,'Task not found')
 if status not in ['open','in_progress','done']:raise HTTPException(400,'Invalid status')
 if u.role not in ['owner_admin','operations_manager','project_manager'] and t.assigned_to!=u.id:raise HTTPException(403,'Not permitted')
 t.status=status;s.commit();return RedirectResponse('/dashboard',303)
@app.post('/admin/users')
def invite_user(request:Request,email:str=Form(...),role:str=Form(...),s:Session=Depends(db)):
 u=require_user(request,s)
 if u.role!='owner_admin':raise HTTPException(403,'Only owner can invite users')
 email=email.strip().lower()
 if role not in ROLES or role=='owner_admin' or s.scalar(select(User).where(User.email==email)):raise HTTPException(400,'Invalid role or email already registered')
 token=secrets.token_urlsafe(32);v=User(company_id=u.company_id,email=email,password_hash=password_hash.hash(secrets.token_urlsafe(32)),role=role,verified=False,verify_token=token,verify_expires=datetime.utcnow()+timedelta(hours=24));s.add(v);s.commit();url=str(request.base_url).rstrip('/')+'/accept-invite/'+token
 sent=send_email(email,'ContractorFlow invitation',f'You are invited as {ROLE_LABELS[role]}. Set your password: {url}')
 if not sent: return RedirectResponse('/dashboard?notice=SMTP+not+configured',303)
 return RedirectResponse('/dashboard?notice=Invitation+sent',303)
@app.get('/accept-invite/{token}',response_class=HTMLResponse)
def accept_page(token:str,request:Request,s:Session=Depends(db)):
 u=s.scalar(select(User).where(User.verify_token==token))
 if not u or not u.verify_expires or u.verify_expires<datetime.utcnow():return page(request,'message.html',title='Invite expired',message='Ask your admin to invite you again.',extra='')
 return page(request,'accept_invite.html',token=token,error=None,email=u.email)
@app.post('/accept-invite/{token}')
def accept_invite(token:str,request:Request,password:str=Form(...),s:Session=Depends(db)):
 u=s.scalar(select(User).where(User.verify_token==token))
 if not u or not u.verify_expires or u.verify_expires<datetime.utcnow():return page(request,'message.html',title='Invite expired',message='Ask your admin to invite you again.',extra='')
 if len(password)<10:return page(request,'accept_invite.html',token=token,error='Use at least 10 characters.',email=u.email)
 u.password_hash=password_hash.hash(password);u.verified=True;u.verify_token=None;u.verify_expires=None;s.commit();return RedirectResponse('/login',303)
@app.get('/module/{kind}',response_class=HTMLResponse)
def module_page(kind:str,request:Request,s:Session=Depends(db)):
 u=require_user(request,s); allowed=['reports','change-orders','expenses','invoices','payments']
 if kind not in allowed:raise HTTPException(404,'Page not found')
 projects=list(s.scalars(select(Project).where(Project.company_id==u.company_id)));items=[];title='';fields=[]
 if kind=='reports':title='Daily Site Reports';items=list(s.scalars(select(DailyReport).where(DailyReport.company_id==u.company_id).order_by(DailyReport.id.desc())));fields=['project','date','weather','work','labor','materials','equipment','photo']
 elif kind=='change-orders':title='Change Orders';items=list(s.scalars(select(ChangeOrder).where(ChangeOrder.company_id==u.company_id).order_by(ChangeOrder.id.desc())));fields=['project','title','details','amount','status']
 elif kind=='expenses':title='Project Expenses';items=list(s.scalars(select(Expense).where(Expense.company_id==u.company_id).order_by(Expense.id.desc())));fields=['project','category','description','amount','date']
 elif kind=='invoices':title='Invoices';items=list(s.scalars(select(Invoice).where(Invoice.company_id==u.company_id).order_by(Invoice.id.desc())));fields=['project','number','description','amount','due','status']
 elif kind=='payments':title='Payments';items=list(s.scalars(select(Payment).where(Payment.company_id==u.company_id).order_by(Payment.id.desc())));fields=['invoice','amount','date','method','note']
 invoices=list(s.scalars(select(Invoice).where(Invoice.company_id==u.company_id)))
 return page(request,'module.html',user=u,kind=kind,title=title,items=items,projects=projects,invoices=invoices,fields=fields)
@app.post('/module/reports')
async def add_report(request:Request,project_id:int=Form(...),report_date:str=Form(...),weather:str=Form(''),work_done:str=Form(...),labor_hours:float=Form(0),materials:str=Form(''),equipment:str=Form(''),photo:UploadFile=File(None),s:Session=Depends(db)):
 u=require_user(request,s);project_for(s,u,project_id);filename=''
 if photo and photo.filename:
  suffix=Path(photo.filename).suffix.lower()
  if suffix not in ['.jpg','.jpeg','.png','.webp','.pdf']:raise HTTPException(400,'Only image/PDF files allowed')
  filename=secrets.token_hex(12)+suffix;(UPLOAD_DIR/filename).write_bytes(await photo.read())
 s.add(DailyReport(company_id=u.company_id,project_id=project_id,report_date=report_date,weather=weather,work_done=work_done,labor_hours=labor_hours,materials=materials,equipment=equipment,photo_name=filename));s.commit();return RedirectResponse('/module/reports',303)
@app.post('/module/change-orders')
def add_co(request:Request,project_id:int=Form(...),title:str=Form(...),details:str=Form(''),amount:float=Form(0),s:Session=Depends(db)):
 u=require_user(request,s);project_for(s,u,project_id);s.add(ChangeOrder(company_id=u.company_id,project_id=project_id,title=title,details=details,amount=amount));s.commit();return RedirectResponse('/module/change-orders',303)
@app.post('/change-orders/{cid}/status')
def co_status(cid:int,request:Request,status:str=Form(...),s:Session=Depends(db)):
 u=require_user(request,s);c=s.get(ChangeOrder,cid)
 if not c or c.company_id!=u.company_id:raise HTTPException(404,'Not found')
 if status not in ['pending','approved','rejected']:raise HTTPException(400,'Invalid status')
 c.status=status;s.commit();return RedirectResponse('/module/change-orders',303)
@app.post('/module/expenses')
def add_exp(request:Request,project_id:int=Form(...),category:str=Form(...),description:str=Form(''),amount:float=Form(...),expense_date:str=Form(''),s:Session=Depends(db)):
 u=require_user(request,s);project_for(s,u,project_id);s.add(Expense(company_id=u.company_id,project_id=project_id,category=category,description=description,amount=amount,expense_date=expense_date));s.commit();return RedirectResponse('/module/expenses',303)
@app.post('/module/invoices')
def add_invoice(request:Request,project_id:int=Form(...),invoice_number:str=Form(...),description:str=Form(''),amount:float=Form(...),due_date:str=Form(''),s:Session=Depends(db)):
 u=require_user(request,s);project_for(s,u,project_id);s.add(Invoice(company_id=u.company_id,project_id=project_id,invoice_number=invoice_number,description=description,amount=amount,due_date=due_date));s.commit();return RedirectResponse('/module/invoices',303)
@app.post('/module/payments')
def add_payment(request:Request,invoice_id:int=Form(...),amount:float=Form(...),paid_date:str=Form(''),method:str=Form(''),note:str=Form(''),s:Session=Depends(db)):
 u=require_user(request,s);i=s.get(Invoice,invoice_id)
 if not i or i.company_id!=u.company_id:raise HTTPException(404,'Invoice not found')
 s.add(Payment(company_id=u.company_id,invoice_id=invoice_id,amount=amount,paid_date=paid_date,method=method,note=note));s.flush();paid=s.scalar(select(func.coalesce(func.sum(Payment.amount),0)).where(Payment.invoice_id==invoice_id));i.status='paid' if paid>=i.amount else 'partially_paid';s.commit();return RedirectResponse('/module/payments',303)
