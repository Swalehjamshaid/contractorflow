import os, secrets, smtplib, hashlib, shutil
from decimal import Decimal, InvalidOperation
from datetime import datetime, timedelta, date
from email.message import EmailMessage
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, Request, Form, Depends, UploadFile, File, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.middleware.sessions import SessionMiddleware
from sqlalchemy import create_engine, String, Integer, DateTime, Date, ForeignKey, Boolean, Text, Numeric, select, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker, Session
from pwdlib import PasswordHash

APP_NAME="ContractorFlow"
APP_ENV=os.getenv("APP_ENV","development").lower()
if APP_ENV=="production":
    if not os.getenv("DATABASE_URL"):
        raise RuntimeError("DATABASE_URL is required in production. Add a Railway PostgreSQL variable reference.")
    if not os.getenv("SECRET_KEY") or os.getenv("SECRET_KEY")=="DEV-ONLY-change-this-to-a-long-random-secret":
        raise RuntimeError("SECRET_KEY is required in production. Generate a unique random secret in Railway Variables.")
BASE=Path(__file__).resolve().parent
UPLOAD_DIR=BASE/"uploads"
UPLOAD_DIR.mkdir(exist_ok=True)
DATABASE_URL=os.getenv("DATABASE_URL","sqlite:///./contractorflow.db")
if DATABASE_URL.startswith("postgres://"): DATABASE_URL=DATABASE_URL.replace("postgres://","postgresql://",1)
if DATABASE_URL.startswith("postgresql://"): DATABASE_URL=DATABASE_URL.replace("postgresql://","postgresql+psycopg://",1)
engine=create_engine(DATABASE_URL,connect_args={"check_same_thread":False} if DATABASE_URL.startswith("sqlite") else {},pool_pre_ping=True)
SessionLocal=sessionmaker(bind=engine,autoflush=False,expire_on_commit=False)
ph=PasswordHash.recommended()
app=FastAPI(title=APP_NAME,version="1.1.0")
app.mount("/static", StaticFiles(directory=str(BASE/"static")), name="static")
app.add_middleware(SessionMiddleware,secret_key=os.getenv("SECRET_KEY","DEV-ONLY-change-this-to-a-long-random-secret"),https_only=os.getenv("APP_ENV")=="production",same_site="lax")
templates=Jinja2Templates(directory=str(BASE/"templates"))

ROLE_LABELS={
 "owner_admin":"Owner / Admin","operations_manager":"Operations Manager","project_manager":"Project Manager",
 "site_supervisor":"Site Supervisor","estimator":"Estimator","finance":"Finance"
}
ALL_ROLES=list(ROLE_LABELS)
MANAGERS={"owner_admin","operations_manager","project_manager"}
FIELD={"owner_admin","operations_manager","project_manager","site_supervisor"}
COST={"owner_admin","operations_manager","project_manager","estimator"}
FINANCE={"owner_admin","finance"}
APPROVERS={"owner_admin","operations_manager","project_manager"}
class Base(DeclarativeBase): pass
class Company(Base):
 __tablename__="companies"
 id:Mapped[int]=mapped_column(primary_key=True); name:Mapped[str]=mapped_column(String(180))
 country:Mapped[str]=mapped_column(String(80),default=""); currency:Mapped[str]=mapped_column(String(3),default="USD")
 created_at:Mapped[datetime]=mapped_column(DateTime,default=datetime.utcnow)
class User(Base):
 __tablename__="users"
 id:Mapped[int]=mapped_column(primary_key=True); company_id:Mapped[int]=mapped_column(ForeignKey("companies.id"),index=True)
 email:Mapped[str]=mapped_column(String(255),unique=True,index=True); password_hash:Mapped[str]=mapped_column(String(255))
 role:Mapped[str]=mapped_column(String(40)); verified:Mapped[bool]=mapped_column(Boolean,default=False)
 active:Mapped[bool]=mapped_column(Boolean,default=True); token:Mapped[Optional[str]]=mapped_column(String(128),nullable=True)
 expires:Mapped[Optional[datetime]]=mapped_column(DateTime,nullable=True); created_at:Mapped[datetime]=mapped_column(DateTime,default=datetime.utcnow)
class Customer(Base):
 __tablename__="customers"
 id:Mapped[int]=mapped_column(primary_key=True); company_id:Mapped[int]=mapped_column(ForeignKey("companies.id"),index=True)
 name:Mapped[str]=mapped_column(String(180)); email:Mapped[str]=mapped_column(String(255),default="")
 phone:Mapped[str]=mapped_column(String(60),default=""); address:Mapped[str]=mapped_column(Text,default="")
 terms:Mapped[str]=mapped_column(String(100),default="Net 30")
class Project(Base):
 __tablename__="projects"
 id:Mapped[int]=mapped_column(primary_key=True); company_id:Mapped[int]=mapped_column(ForeignKey("companies.id"),index=True)
 customer_id:Mapped[int]=mapped_column(ForeignKey("customers.id")); code:Mapped[str]=mapped_column(String(60))
 name:Mapped[str]=mapped_column(String(180)); location:Mapped[str]=mapped_column(Text,default="")
 trade:Mapped[str]=mapped_column(String(80),default=""); status:Mapped[str]=mapped_column(String(30),default="active")
 contract_value:Mapped[Decimal]=mapped_column(Numeric(14,2),default=0); currency:Mapped[str]=mapped_column(String(3),default="USD")
 manager_id:Mapped[Optional[int]]=mapped_column(ForeignKey("users.id"),nullable=True)
class WorkRecord(Base):
 __tablename__="work_records"
 id:Mapped[int]=mapped_column(primary_key=True); company_id:Mapped[int]=mapped_column(ForeignKey("companies.id"),index=True)
 project_id:Mapped[int]=mapped_column(ForeignKey("projects.id")); created_by:Mapped[int]=mapped_column(ForeignKey("users.id"))
 requester:Mapped[str]=mapped_column(String(180),default=""); work_date:Mapped[date]=mapped_column(Date,default=date.today)
 location:Mapped[str]=mapped_column(String(180),default=""); description:Mapped[str]=mapped_column(Text)
 status:Mapped[str]=mapped_column(String(30),default="draft"); created_at:Mapped[datetime]=mapped_column(DateTime,default=datetime.utcnow)
class Evidence(Base):
 __tablename__="evidence"
 id:Mapped[int]=mapped_column(primary_key=True); company_id:Mapped[int]=mapped_column(ForeignKey("companies.id"),index=True)
 work_id:Mapped[int]=mapped_column(ForeignKey("work_records.id")); uploader_id:Mapped[int]=mapped_column(ForeignKey("users.id"))
 filename:Mapped[str]=mapped_column(String(255)); storage_name:Mapped[str]=mapped_column(String(255),unique=True)
 sha256:Mapped[str]=mapped_column(String(64)); created_at:Mapped[datetime]=mapped_column(DateTime,default=datetime.utcnow)
class ChangeOrder(Base):
 __tablename__="change_orders"
 id:Mapped[int]=mapped_column(primary_key=True); company_id:Mapped[int]=mapped_column(ForeignKey("companies.id"),index=True)
 project_id:Mapped[int]=mapped_column(ForeignKey("projects.id")); number:Mapped[str]=mapped_column(String(60))
 version:Mapped[int]=mapped_column(Integer,default=1); description:Mapped[str]=mapped_column(Text)
 amount:Mapped[Decimal]=mapped_column(Numeric(14,2)); status:Mapped[str]=mapped_column(String(40),default="draft")
 created_by:Mapped[int]=mapped_column(ForeignKey("users.id")); approval_token:Mapped[Optional[str]]=mapped_column(String(128),nullable=True)
 submitted_at:Mapped[Optional[datetime]]=mapped_column(DateTime,nullable=True); decision_comment:Mapped[str]=mapped_column(Text,default="")
class COEvent(Base):
 __tablename__="co_events"
 id:Mapped[int]=mapped_column(primary_key=True); company_id:Mapped[int]=mapped_column(ForeignKey("companies.id"),index=True)
 co_id:Mapped[int]=mapped_column(ForeignKey("change_orders.id")); version:Mapped[int]=mapped_column(Integer)
 actor:Mapped[str]=mapped_column(String(255)); event:Mapped[str]=mapped_column(String(60)); comment:Mapped[str]=mapped_column(Text,default="")
 occurred_at:Mapped[datetime]=mapped_column(DateTime,default=datetime.utcnow)
class Invoice(Base):
 __tablename__="invoices"
 id:Mapped[int]=mapped_column(primary_key=True); company_id:Mapped[int]=mapped_column(ForeignKey("companies.id"),index=True)
 project_id:Mapped[int]=mapped_column(ForeignKey("projects.id")); co_id:Mapped[Optional[int]]=mapped_column(ForeignKey("change_orders.id"),nullable=True)
 number:Mapped[str]=mapped_column(String(60)); amount:Mapped[Decimal]=mapped_column(Numeric(14,2))
 due_date:Mapped[date]=mapped_column(Date); status:Mapped[str]=mapped_column(String(30),default="issued")
 created_at:Mapped[datetime]=mapped_column(DateTime,default=datetime.utcnow)
class Payment(Base):
 __tablename__="payments"
 id:Mapped[int]=mapped_column(primary_key=True); company_id:Mapped[int]=mapped_column(ForeignKey("companies.id"),index=True)
 invoice_id:Mapped[int]=mapped_column(ForeignKey("invoices.id")); amount:Mapped[Decimal]=mapped_column(Numeric(14,2))
 paid_at:Mapped[date]=mapped_column(Date,default=date.today); reference:Mapped[str]=mapped_column(String(180),default="")
class Audit(Base):
 __tablename__="audit_events"
 id:Mapped[int]=mapped_column(primary_key=True); company_id:Mapped[int]=mapped_column(ForeignKey("companies.id"),index=True)
 actor_id:Mapped[int]=mapped_column(ForeignKey("users.id")); action:Mapped[str]=mapped_column(String(100))
 entity_type:Mapped[str]=mapped_column(String(80)); entity_id:Mapped[int]=mapped_column(Integer); detail:Mapped[str]=mapped_column(Text,default="")
 created_at:Mapped[datetime]=mapped_column(DateTime,default=datetime.utcnow)

# Additional core business tables. They are created automatically on first startup.
class Vendor(Base):
 __tablename__="vendors"
 id:Mapped[int]=mapped_column(primary_key=True); company_id:Mapped[int]=mapped_column(ForeignKey("companies.id"),index=True)
 name:Mapped[str]=mapped_column(String(180)); email:Mapped[str]=mapped_column(String(255),default="")
 phone:Mapped[str]=mapped_column(String(60),default=""); trade:Mapped[str]=mapped_column(String(100),default="")
 address:Mapped[str]=mapped_column(Text,default=""); status:Mapped[str]=mapped_column(String(30),default="active")
 created_at:Mapped[datetime]=mapped_column(DateTime,default=datetime.utcnow)
class Contract(Base):
 __tablename__="contracts"
 id:Mapped[int]=mapped_column(primary_key=True); company_id:Mapped[int]=mapped_column(ForeignKey("companies.id"),index=True)
 project_id:Mapped[int]=mapped_column(ForeignKey("projects.id"),index=True); contract_number:Mapped[str]=mapped_column(String(80))
 currency:Mapped[str]=mapped_column(String(3),default="USD"); contract_value:Mapped[Decimal]=mapped_column(Numeric(14,2),default=0)
 start_date:Mapped[Optional[date]]=mapped_column(Date,nullable=True); end_date:Mapped[Optional[date]]=mapped_column(Date,nullable=True)
 terms:Mapped[str]=mapped_column(Text,default=""); created_at:Mapped[datetime]=mapped_column(DateTime,default=datetime.utcnow)
class CostLine(Base):
 __tablename__="cost_lines"
 id:Mapped[int]=mapped_column(primary_key=True); company_id:Mapped[int]=mapped_column(ForeignKey("companies.id"),index=True)
 co_id:Mapped[int]=mapped_column(ForeignKey("change_orders.id"),index=True); category:Mapped[str]=mapped_column(String(40))
 description:Mapped[str]=mapped_column(Text); quantity:Mapped[Decimal]=mapped_column(Numeric(14,3),default=1)
 unit:Mapped[str]=mapped_column(String(30),default="each"); unit_rate:Mapped[Decimal]=mapped_column(Numeric(14,2),default=0)
 markup_pct:Mapped[Decimal]=mapped_column(Numeric(7,3),default=0); line_total:Mapped[Decimal]=mapped_column(Numeric(14,2),default=0)
class InvoiceItem(Base):
 __tablename__="invoice_items"
 id:Mapped[int]=mapped_column(primary_key=True); company_id:Mapped[int]=mapped_column(ForeignKey("companies.id"),index=True)
 invoice_id:Mapped[int]=mapped_column(ForeignKey("invoices.id"),index=True); description:Mapped[str]=mapped_column(Text)
 quantity:Mapped[Decimal]=mapped_column(Numeric(14,3),default=1); unit_price:Mapped[Decimal]=mapped_column(Numeric(14,2),default=0)
 line_total:Mapped[Decimal]=mapped_column(Numeric(14,2),default=0)
class PaymentAllocation(Base):
 __tablename__="payment_allocations"
 id:Mapped[int]=mapped_column(primary_key=True); company_id:Mapped[int]=mapped_column(ForeignKey("companies.id"),index=True)
 payment_id:Mapped[int]=mapped_column(ForeignKey("payments.id"),index=True); invoice_id:Mapped[int]=mapped_column(ForeignKey("invoices.id"),index=True)
 amount:Mapped[Decimal]=mapped_column(Numeric(14,2)); created_at:Mapped[datetime]=mapped_column(DateTime,default=datetime.utcnow)
class Task(Base):
 __tablename__="tasks"
 id:Mapped[int]=mapped_column(primary_key=True); company_id:Mapped[int]=mapped_column(ForeignKey("companies.id"),index=True)
 project_id:Mapped[Optional[int]]=mapped_column(ForeignKey("projects.id"),nullable=True); assigned_to:Mapped[Optional[int]]=mapped_column(ForeignKey("users.id"),nullable=True)
 title:Mapped[str]=mapped_column(String(200)); description:Mapped[str]=mapped_column(Text,default=""); status:Mapped[str]=mapped_column(String(30),default="open")
 due_date:Mapped[Optional[date]]=mapped_column(Date,nullable=True); created_at:Mapped[datetime]=mapped_column(DateTime,default=datetime.utcnow)
class Dispute(Base):
 __tablename__="disputes"
 id:Mapped[int]=mapped_column(primary_key=True); company_id:Mapped[int]=mapped_column(ForeignKey("companies.id"),index=True)
 invoice_id:Mapped[Optional[int]]=mapped_column(ForeignKey("invoices.id"),nullable=True); co_id:Mapped[Optional[int]]=mapped_column(ForeignKey("change_orders.id"),nullable=True)
 title:Mapped[str]=mapped_column(String(200)); details:Mapped[str]=mapped_column(Text,default=""); status:Mapped[str]=mapped_column(String(30),default="open")
 created_at:Mapped[datetime]=mapped_column(DateTime,default=datetime.utcnow)
class Notification(Base):
 __tablename__="notifications"
 id:Mapped[int]=mapped_column(primary_key=True); company_id:Mapped[int]=mapped_column(ForeignKey("companies.id"),index=True)
 user_id:Mapped[Optional[int]]=mapped_column(ForeignKey("users.id"),nullable=True); title:Mapped[str]=mapped_column(String(200))
 body:Mapped[str]=mapped_column(Text,default=""); channel:Mapped[str]=mapped_column(String(30),default="in_app"); status:Mapped[str]=mapped_column(String(30),default="pending")
 created_at:Mapped[datetime]=mapped_column(DateTime,default=datetime.utcnow)
class Subscription(Base):
 __tablename__="subscriptions"
 id:Mapped[int]=mapped_column(primary_key=True); company_id:Mapped[int]=mapped_column(ForeignKey("companies.id"),unique=True,index=True)
 plan:Mapped[str]=mapped_column(String(40),default="starter"); status:Mapped[str]=mapped_column(String(30),default="trial")
 provider_customer_id:Mapped[str]=mapped_column(String(180),default=""); provider_subscription_id:Mapped[str]=mapped_column(String(180),default="")
 current_period_end:Mapped[Optional[datetime]]=mapped_column(DateTime,nullable=True); created_at:Mapped[datetime]=mapped_column(DateTime,default=datetime.utcnow)
class UsageRecord(Base):
 __tablename__="usage_records"
 id:Mapped[int]=mapped_column(primary_key=True); company_id:Mapped[int]=mapped_column(ForeignKey("companies.id"),index=True)
 metric:Mapped[str]=mapped_column(String(80)); quantity:Mapped[int]=mapped_column(Integer,default=1); period_start:Mapped[date]=mapped_column(Date)
 created_at:Mapped[datetime]=mapped_column(DateTime,default=datetime.utcnow)
class IntegrationEvent(Base):
 __tablename__="integration_events"
 id:Mapped[int]=mapped_column(primary_key=True); company_id:Mapped[int]=mapped_column(ForeignKey("companies.id"),index=True)
 provider:Mapped[str]=mapped_column(String(60)); event_type:Mapped[str]=mapped_column(String(100)); external_id:Mapped[str]=mapped_column(String(180),default="")
 status:Mapped[str]=mapped_column(String(30),default="received"); payload:Mapped[str]=mapped_column(Text,default=""); created_at:Mapped[datetime]=mapped_column(DateTime,default=datetime.utcnow)

def initialize_database():
    # Railway may start the app before PostgreSQL is accepting connections.
    import time
    attempts = int(os.getenv("DB_STARTUP_RETRIES", "12"))
    last_error = None
    for attempt in range(1, attempts + 1):
        try:
            with engine.begin() as conn:
                conn.exec_driver_sql("SELECT 1")
            Base.metadata.create_all(engine)
            print("DATABASE_READY: schema tables verified/created")
            return
        except Exception as exc:
            last_error = exc
            print(f"DATABASE_WAIT: attempt {attempt}/{attempts}: {type(exc).__name__}: {exc}")
            if attempt < attempts:
                time.sleep(min(2 * attempt, 10))
    raise RuntimeError(f"Database startup failed after {attempts} attempts: {last_error}")

initialize_database()

def db():
 s=SessionLocal()
 try: yield s
 finally: s.close()
def user_for(request,s):
 uid=request.session.get("uid")
 u=s.get(User,uid) if uid else None
 return u if u and u.active and u.verified else None
def need(request,s,roles=None):
 u=user_for(request,s)
 if not u: raise HTTPException(401,"Sign in with a verified account.")
 if roles and u.role not in roles: raise HTTPException(403,"Your role does not have permission for this action.")
 return u
def audit(s,u,action,typ,eid,detail=""):
 s.add(Audit(company_id=u.company_id,actor_id=u.id,action=action,entity_type=typ,entity_id=eid,detail=detail))
def money(v):
 try:
  x=Decimal(str(v))
  if not x.is_finite() or x<0: raise ValueError()
  return x.quantize(Decimal("0.01"))
 except Exception: raise HTTPException(400,"Enter a valid non-negative amount.")
def smtp_is_configured():
 return all(os.getenv(k) for k in ["SMTP_HOST","SMTP_USER","SMTP_PASSWORD","SMTP_FROM"])

def send_mail(to,subject,body):
 if not smtp_is_configured():
  raise RuntimeError("Email delivery is not configured. Add SMTP_HOST, SMTP_USER, SMTP_PASSWORD and SMTP_FROM in Railway Variables.")
 msg=EmailMessage(); msg["Subject"]=subject; msg["From"]=os.getenv("SMTP_FROM"); msg["To"]=to; msg.set_content(body)
 with smtplib.SMTP(os.getenv("SMTP_HOST"),int(os.getenv("SMTP_PORT","587")),timeout=25) as smtp:
  smtp.ehlo(); smtp.starttls(); smtp.ehlo(); smtp.login(os.getenv("SMTP_USER"),os.getenv("SMTP_PASSWORD")); smtp.send_message(msg)
 return True

def render(request,name,**ctx):
 return templates.TemplateResponse(name,{"request":request,"roles":ROLE_LABELS,**ctx})
def scoped(s,model,u,obj_id):
 obj=s.get(model,obj_id)
 if not obj or obj.company_id!=u.company_id: raise HTTPException(404,"Record not found.")
 return obj
@app.get("/health")
def health():
 try:
  with engine.connect() as conn: conn.exec_driver_sql("SELECT 1")
  return {"status":"ok","service":"contractorflow","database":"connected"}
 except Exception as exc:
  raise HTTPException(503, f"Database unavailable: {type(exc).__name__}")
@app.get("/",response_class=HTMLResponse)
def home(request:Request,s:Session=Depends(db)):
 u=user_for(request,s)
 return RedirectResponse("/dashboard",303) if u else render(request,"home.html")
@app.get("/register",response_class=HTMLResponse)
def regpage(request:Request): return render(request,"register.html",error="")
@app.post("/register")
def register(request:Request,company:str=Form(...),email:str=Form(...),password:str=Form(...),country:str=Form(""),currency:str=Form("USD"),s:Session=Depends(db)):
 email=email.strip().lower()
 if len(password)<12: return render(request,"register.html",error="Password must contain at least 12 characters.")
 if not smtp_is_configured():
  return render(request,"register.html",error="Email verification is not available yet. The administrator must configure SMTP email settings before registration.")
 if s.scalar(select(User).where(User.email==email)):
  return render(request,"register.html",error="This email is already registered. Please sign in instead, or use another email address.")
 if not company.strip() or not email or currency.upper() not in {"USD","CAD"}:
  return render(request,"register.html",error="Enter a company name, valid email and USD or CAD currency.")
 c=Company(name=company.strip(),country=country.strip(),currency=currency.upper()); s.add(c); s.flush()
 token=secrets.token_urlsafe(32); u=User(company_id=c.id,email=email,password_hash=ph.hash(password),role="owner_admin",token=token,expires=datetime.utcnow()+timedelta(hours=24))
 s.add(u); s.commit()
 url=str(request.base_url).rstrip("/")+"/verify/"+token
 try:
  send_mail(email,"Verify your ContractorFlow email",f"Verify your email within 24 hours by opening this link:\\n{url}")
 except Exception:
  s.delete(u); s.delete(c); s.commit()
  return render(request,"register.html",error="We could not send the verification email. Check the email service settings and try again.")
 return render(request,"message.html",title="Check your inbox",message="We sent a verification link to your email address. The link expires in 24 hours. Your account remains inactive until you verify it.",extra="")
@app.get("/verify/{token}",response_class=HTMLResponse)
def verify(token:str,request:Request,s:Session=Depends(db)):
 u=s.scalar(select(User).where(User.token==token))
 if not u or not u.expires or u.expires<datetime.utcnow(): return render(request,"message.html",title="Invalid link",message="This link is invalid or expired.",extra="")
 u.verified=True;u.token=None;u.expires=None;s.commit()
 return render(request,"message.html",title="Email verified",message="Your account is active. Sign in.",extra="")
@app.get("/login",response_class=HTMLResponse)
def loginpage(request:Request): return render(request,"login.html",error="")
@app.post("/login")
def login(request:Request,email:str=Form(...),password:str=Form(...),s:Session=Depends(db)):
 u=s.scalar(select(User).where(User.email==email.strip().lower()))
 if not u or not ph.verify(password,u.password_hash): return render(request,"login.html",error="Incorrect email or password.")
 if not u.active or not u.verified: return render(request,"login.html",error="Account disabled or email not verified.")
 request.session.clear();request.session["uid"]=u.id
 return RedirectResponse("/dashboard",303)
@app.post("/logout")
def logout(request:Request): request.session.clear();return RedirectResponse("/",303)
@app.get("/dashboard",response_class=HTMLResponse)
def dashboard(request:Request,s:Session=Depends(db)):
 u=need(request,s)
 customers=list(s.scalars(select(Customer).where(Customer.company_id==u.company_id)))
 projects=list(s.scalars(select(Project).where(Project.company_id==u.company_id)))
 work=list(s.scalars(select(WorkRecord).where(WorkRecord.company_id==u.company_id).order_by(WorkRecord.id.desc()).limit(12)))
 cos=list(s.scalars(select(ChangeOrder).where(ChangeOrder.company_id==u.company_id).order_by(ChangeOrder.id.desc()).limit(12)))
 invoices=list(s.scalars(select(Invoice).where(Invoice.company_id==u.company_id).order_by(Invoice.id.desc()).limit(12)))
 users=list(s.scalars(select(User).where(User.company_id==u.company_id,User.active==True)))
 total_ar=Decimal("0")
 for inv in invoices:
  paid=s.scalar(select(func.coalesce(func.sum(Payment.amount),0)).where(Payment.invoice_id==inv.id,Payment.company_id==u.company_id)) or 0
  total_ar+=max(Decimal(inv.amount)-Decimal(paid),Decimal("0"))
 return render(request,"dashboard.html",u=u,customers=customers,projects=projects,work=work,cos=cos,invoices=invoices,users=users,total_ar=total_ar)
@app.get("/customers",response_class=HTMLResponse)
def customers_page(request:Request,s:Session=Depends(db)):
 u=need(request,s); rows=list(s.scalars(select(Customer).where(Customer.company_id==u.company_id)))
 return render(request,"customers.html",u=u,rows=rows)
@app.post("/customers")
def customer_create(request:Request,name:str=Form(...),email:str=Form(""),phone:str=Form(""),address:str=Form(""),terms:str=Form("Net 30"),s:Session=Depends(db)):
 u=need(request,s,MANAGERS); c=Customer(company_id=u.company_id,name=name.strip(),email=email.strip(),phone=phone.strip(),address=address.strip(),terms=terms)
 s.add(c);s.flush();audit(s,u,"create","customer",c.id);s.commit();return RedirectResponse("/customers",303)
@app.get("/projects",response_class=HTMLResponse)
def projects_page(request:Request,s:Session=Depends(db)):
 u=need(request,s); rows=list(s.scalars(select(Project).where(Project.company_id==u.company_id)))
 customers=list(s.scalars(select(Customer).where(Customer.company_id==u.company_id)))
 users=list(s.scalars(select(User).where(User.company_id==u.company_id,User.active==True)))
 return render(request,"projects.html",u=u,rows=rows,customers=customers,users=users)
@app.post("/projects")
def project_create(request:Request,customer_id:int=Form(...),code:str=Form(...),name:str=Form(...),location:str=Form(""),trade:str=Form(""),contract_value:str=Form("0"),currency:str=Form("USD"),manager_id:str=Form(""),s:Session=Depends(db)):
 u=need(request,s,MANAGERS);scoped(s,Customer,u,customer_id)
 mid=int(manager_id) if manager_id else None
 if mid: scoped(s,User,u,mid)
 p=Project(company_id=u.company_id,customer_id=customer_id,code=code.strip(),name=name.strip(),location=location,trade=trade,contract_value=money(contract_value),currency=currency.upper(),manager_id=mid)
 s.add(p);s.flush();audit(s,u,"create","project",p.id);s.commit();return RedirectResponse("/projects",303)
@app.get("/work",response_class=HTMLResponse)
def work_page(request:Request,s:Session=Depends(db)):
 u=need(request,s); rows=list(s.scalars(select(WorkRecord).where(WorkRecord.company_id==u.company_id).order_by(WorkRecord.id.desc())))
 projects=list(s.scalars(select(Project).where(Project.company_id==u.company_id)))
 return render(request,"work.html",u=u,rows=rows,projects=projects)
@app.post("/work")
def work_create(request:Request,project_id:int=Form(...),requester:str=Form(""),work_date:str=Form(...),location:str=Form(""),description:str=Form(...),s:Session=Depends(db)):
 u=need(request,s,FIELD);scoped(s,Project,u,project_id)
 try: d=date.fromisoformat(work_date)
 except: raise HTTPException(400,"Invalid work date.")
 w=WorkRecord(company_id=u.company_id,project_id=project_id,created_by=u.id,requester=requester,work_date=d,location=location,description=description,status="submitted")
 s.add(w);s.flush();audit(s,u,"create","work_record",w.id);s.commit();return RedirectResponse("/work",303)
@app.post("/work/{wid}/evidence")
async def evidence_upload(wid:int,request:Request,file:UploadFile=File(...),s:Session=Depends(db)):
 u=need(request,s,FIELD);w=scoped(s,WorkRecord,u,wid)
 if not file.filename or Path(file.filename).suffix.lower() not in {".pdf",".png",".jpg",".jpeg",".webp",".txt",".docx",".xlsx"}: raise HTTPException(400,"File type not allowed.")
 if file.content_type and not (file.content_type.startswith("image/") or file.content_type in ["application/pdf","text/plain","application/vnd.openxmlformats-officedocument.wordprocessingml.document","application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"]): raise HTTPException(400,"Unsupported content type.")
 data=await file.read(15*1024*1024+1)
 if len(data)>15*1024*1024: raise HTTPException(400,"Maximum upload size is 15 MB.")
 key=secrets.token_hex(20)+Path(file.filename).suffix.lower();dest=UPLOAD_DIR/key;dest.write_bytes(data)
 e=Evidence(company_id=u.company_id,work_id=w.id,uploader_id=u.id,filename=Path(file.filename).name,storage_name=key,sha256=hashlib.sha256(data).hexdigest())
 s.add(e);s.flush();audit(s,u,"upload","evidence",e.id);s.commit();return RedirectResponse("/work",303)
@app.get("/evidence/{eid}")
def evidence_download(eid:int,request:Request,s:Session=Depends(db)):
 u=need(request,s);e=scoped(s,Evidence,u,eid);path=UPLOAD_DIR/e.storage_name
 if not path.exists(): raise HTTPException(404,"File unavailable.")
 return FileResponse(path,filename=e.filename)
@app.get("/change-orders",response_class=HTMLResponse)
def co_page(request:Request,s:Session=Depends(db)):
 u=need(request,s);rows=list(s.scalars(select(ChangeOrder).where(ChangeOrder.company_id==u.company_id).order_by(ChangeOrder.id.desc())))
 projects=list(s.scalars(select(Project).where(Project.company_id==u.company_id)))
 events=list(s.scalars(select(COEvent).where(COEvent.company_id==u.company_id).order_by(COEvent.id.desc()).limit(30)))
 return render(request,"cos.html",u=u,rows=rows,projects=projects,events=events)
@app.post("/change-orders")
def co_create(request:Request,project_id:int=Form(...),number:str=Form(...),description:str=Form(...),amount:str=Form(...),s:Session=Depends(db)):
 u=need(request,s,COST);scoped(s,Project,u,project_id)
 co=ChangeOrder(company_id=u.company_id,project_id=project_id,number=number.strip(),description=description.strip(),amount=money(amount),created_by=u.id)
 s.add(co);s.flush();s.add(COEvent(company_id=u.company_id,co_id=co.id,version=1,actor=u.email,event="draft_created"));audit(s,u,"create","change_order",co.id);s.commit();return RedirectResponse("/change-orders",303)
@app.post("/change-orders/{cid}/submit")
def co_submit(cid:int,request:Request,s:Session=Depends(db)):
 u=need(request,s,APPROVERS);co=scoped(s,ChangeOrder,u,cid)
 if co.status not in ["draft","revision_requested","rejected"]: raise HTTPException(400,"Only draft/revised/rejected COs can be submitted.")
 if co.status!="draft": co.version+=1
 co.status="submitted";co.submitted_at=datetime.utcnow();co.approval_token=secrets.token_urlsafe(32)
 s.add(COEvent(company_id=u.company_id,co_id=co.id,version=co.version,actor=u.email,event="submitted"))
 audit(s,u,"submit","change_order",co.id,f"version={co.version}");s.commit()
 link=str(request.base_url).rstrip("/")+"/customer-decision/"+co.approval_token
 return render(request,"message.html",title="Change order submitted",message="CO submitted. Share the secure customer link below with the authorised customer approver.",extra=link)
@app.get("/customer-decision/{token}",response_class=HTMLResponse)
def customer_portal(token:str,request:Request,s:Session=Depends(db)):
 co=s.scalar(select(ChangeOrder).where(ChangeOrder.approval_token==token))
 if not co or co.status!="submitted": return render(request,"message.html",title="Link unavailable",message="This approval link is invalid or no longer active.",extra="")
 return render(request,"customer_decision.html",co=co)
@app.post("/customer-decision/{token}")
def customer_decide(token:str,request:Request,decision:str=Form(...),comment:str=Form(""),approver_email:str=Form(...),s:Session=Depends(db)):
 co=s.scalar(select(ChangeOrder).where(ChangeOrder.approval_token==token))
 if not co or co.status!="submitted": raise HTTPException(404,"Approval link unavailable.")
 if decision not in ["approved","rejected","revision_requested"]: raise HTTPException(400,"Invalid decision.")
 co.status=decision;co.decision_comment=comment;co.approval_token=None
 s.add(COEvent(company_id=co.company_id,co_id=co.id,version=co.version,actor=approver_email.strip(),event=decision,comment=comment))
 s.commit();return render(request,"message.html",title="Decision recorded",message="Your decision has been recorded against the submitted change-order version.",extra="")
@app.get("/invoices",response_class=HTMLResponse)
def invoices_page(request:Request,s:Session=Depends(db)):
 u=need(request,s);rows=list(s.scalars(select(Invoice).where(Invoice.company_id==u.company_id).order_by(Invoice.id.desc())))
 projects=list(s.scalars(select(Project).where(Project.company_id==u.company_id)))
 cos=list(s.scalars(select(ChangeOrder).where(ChangeOrder.company_id==u.company_id,ChangeOrder.status=="approved")))
 pays=list(s.scalars(select(Payment).where(Payment.company_id==u.company_id)))
 return render(request,"invoices.html",u=u,rows=rows,projects=projects,cos=cos,pays=pays,s=s)
@app.post("/invoices")
def invoice_create(request:Request,project_id:int=Form(...),co_id:str=Form(""),number:str=Form(...),amount:str=Form(...),due_date:str=Form(...),s:Session=Depends(db)):
 u=need(request,s,FINANCE);scoped(s,Project,u,project_id);coid=int(co_id) if co_id else None
 if coid:
  co=scoped(s,ChangeOrder,u,coid)
  if co.project_id!=project_id or co.status!="approved": raise HTTPException(400,"Invoice can only link to an approved CO in this project.")
 try: due=date.fromisoformat(due_date)
 except: raise HTTPException(400,"Invalid due date.")
 inv=Invoice(company_id=u.company_id,project_id=project_id,co_id=coid,number=number.strip(),amount=money(amount),due_date=due)
 s.add(inv);s.flush();audit(s,u,"create","invoice",inv.id);s.commit();return RedirectResponse("/invoices",303)
@app.post("/invoices/{iid}/payments")
def payment_create(iid:int,request:Request,amount:str=Form(...),paid_at:str=Form(...),reference:str=Form(""),s:Session=Depends(db)):
 u=need(request,s,FINANCE);inv=scoped(s,Invoice,u,iid)
 try: d=date.fromisoformat(paid_at)
 except: raise HTTPException(400,"Invalid payment date.")
 paid=money(amount)
 already=s.scalar(select(func.coalesce(func.sum(Payment.amount),0)).where(Payment.invoice_id==iid,Payment.company_id==u.company_id)) or 0
 if paid+Decimal(already)>Decimal(inv.amount): raise HTTPException(400,"Payment exceeds invoice outstanding balance.")
 s.add(Payment(company_id=u.company_id,invoice_id=iid,amount=paid,paid_at=d,reference=reference))
 s.flush();audit(s,u,"record_payment","invoice",iid,str(paid));s.commit();return RedirectResponse("/invoices",303)
@app.get("/reports",response_class=HTMLResponse)
def reports(request:Request,s:Session=Depends(db)):
 u=need(request,s,MANAGERS)
 projects=list(s.scalars(select(Project).where(Project.company_id==u.company_id)))
 cos=list(s.scalars(select(ChangeOrder).where(ChangeOrder.company_id==u.company_id)))
 invoices=list(s.scalars(select(Invoice).where(Invoice.company_id==u.company_id)))
 payments=list(s.scalars(select(Payment).where(Payment.company_id==u.company_id)))
 approved=sum((Decimal(c.amount) for c in cos if c.status=="approved"),Decimal("0"))
 pending=sum((Decimal(c.amount) for c in cos if c.status=="submitted"),Decimal("0"))
 billed=sum((Decimal(i.amount) for i in invoices),Decimal("0"))
 paid=sum((Decimal(p.amount) for p in payments),Decimal("0"))
 return render(request,"reports.html",u=u,projects=projects,cos=cos,invoices=invoices,approved=approved,pending=pending,billed=billed,paid=paid,ar=max(billed-paid,Decimal("0")))
@app.get("/team",response_class=HTMLResponse)
def team_page(request:Request,s:Session=Depends(db)):
 u=need(request,s,{"owner_admin"});users=list(s.scalars(select(User).where(User.company_id==u.company_id)))
 return render(request,"team.html",u=u,users=users)
@app.post("/team/invite")
def invite(request:Request,email:str=Form(...),role:str=Form(...),s:Session=Depends(db)):
 u=need(request,s,{"owner_admin"});email=email.strip().lower()
 if role not in ALL_ROLES or role=="owner_admin": raise HTTPException(400,"Invalid role.")
 if s.scalar(select(User).where(User.email==email)): raise HTTPException(400,"Email already exists.")
 if not smtp_is_configured(): raise HTTPException(503,"Email delivery is not configured. Configure SMTP before inviting team members.")
 token=secrets.token_urlsafe(32);v=User(company_id=u.company_id,email=email,password_hash=ph.hash(secrets.token_urlsafe(32)),role=role,token=token,expires=datetime.utcnow()+timedelta(hours=24))
 s.add(v);s.commit();url=str(request.base_url).rstrip("/")+"/accept/"+token
 try:
  send_mail(email,"ContractorFlow team invitation",f"You have been invited as {ROLE_LABELS[role]}. Set your password within 24 hours:\\n{url}")
 except Exception:
  s.delete(v);s.commit()
  raise HTTPException(503,"Invitation email could not be delivered. Check SMTP settings and try again.")
 return render(request,"message.html",title="Invitation sent",message="The invitation link has been emailed. The employee must set a password before signing in.",extra="")
@app.get("/accept/{token}",response_class=HTMLResponse)
def accept_page(token:str,request:Request,s:Session=Depends(db)):
 u=s.scalar(select(User).where(User.token==token))
 if not u or not u.expires or u.expires<datetime.utcnow(): return render(request,"message.html",title="Expired",message="Ask your admin for a new invitation.",extra="")
 return render(request,"accept.html",email=u.email,token=token,error="")
@app.post("/accept/{token}")
def accept(token:str,request:Request,password:str=Form(...),s:Session=Depends(db)):
 u=s.scalar(select(User).where(User.token==token))
 if not u or not u.expires or u.expires<datetime.utcnow(): raise HTTPException(400,"Invitation expired.")
 if len(password)<12: return render(request,"accept.html",email=u.email,token=token,error="Use at least 12 characters.")
 u.password_hash=ph.hash(password);u.verified=True;u.token=None;u.expires=None;s.commit()
 return RedirectResponse("/login",303)
