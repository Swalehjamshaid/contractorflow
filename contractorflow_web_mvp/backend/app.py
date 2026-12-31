import os, secrets, smtplib
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from typing import Optional
from urllib.parse import quote

from fastapi import FastAPI, Request, Form, Depends, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware
from sqlalchemy import create_engine, String, Integer, DateTime, ForeignKey, Boolean, Text, select
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker, Session
from pwdlib import PasswordHash

APP_NAME = "ContractorFlow"
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./contractorflow.db")
if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql://", 1)
if DATABASE_URL.startswith("postgresql://"):
    DATABASE_URL = DATABASE_URL.replace("postgresql://", "postgresql+psycopg://", 1)
engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
password_hash = PasswordHash.recommended()
app = FastAPI(title=APP_NAME)
app.add_middleware(SessionMiddleware, secret_key=os.getenv("SECRET_KEY", "CHANGE-ME-use-a-long-random-secret"), https_only=os.getenv("APP_ENV") == "production", same_site="lax")
templates = Jinja2Templates(directory="templates")

ROLES = ["owner_admin", "operations_manager", "project_manager", "site_supervisor", "estimator", "finance"]
ROLE_LABELS = {"owner_admin":"Owner / Admin","operations_manager":"Operations Manager","project_manager":"Project Manager","site_supervisor":"Site Supervisor","estimator":"Estimator","finance":"Finance"}

class Base(DeclarativeBase): pass
class Company(Base):
    __tablename__="companies"
    id: Mapped[int]=mapped_column(primary_key=True)
    name: Mapped[str]=mapped_column(String(180))
    created_at: Mapped[datetime]=mapped_column(DateTime, default=datetime.utcnow)
class User(Base):
    __tablename__="users"
    id: Mapped[int]=mapped_column(primary_key=True)
    company_id: Mapped[int]=mapped_column(ForeignKey("companies.id"), index=True)
    email: Mapped[str]=mapped_column(String(255), unique=True, index=True)
    password_hash: Mapped[str]=mapped_column(String(255))
    role: Mapped[str]=mapped_column(String(40), default="site_supervisor")
    verified: Mapped[bool]=mapped_column(Boolean, default=False)
    active: Mapped[bool]=mapped_column(Boolean, default=True)
    verify_token: Mapped[Optional[str]]=mapped_column(String(128), nullable=True)
    verify_expires: Mapped[Optional[datetime]]=mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime]=mapped_column(DateTime, default=datetime.utcnow)
class Task(Base):
    __tablename__="tasks"
    id: Mapped[int]=mapped_column(primary_key=True)
    company_id: Mapped[int]=mapped_column(ForeignKey("companies.id"), index=True)
    created_by: Mapped[int]=mapped_column(ForeignKey("users.id"))
    assigned_to: Mapped[Optional[int]]=mapped_column(ForeignKey("users.id"), nullable=True)
    title: Mapped[str]=mapped_column(String(200))
    description: Mapped[str]=mapped_column(Text, default="")
    status: Mapped[str]=mapped_column(String(30), default="open")
    created_at: Mapped[datetime]=mapped_column(DateTime, default=datetime.utcnow)

Base.metadata.create_all(engine)

def db():
    s=SessionLocal()
    try: yield s
    finally: s.close()

def current_user(request: Request, s: Session):
    uid=request.session.get("uid")
    if not uid: return None
    user=s.get(User, uid)
    if not user or not user.active or not user.verified: return None
    return user

def require_user(request: Request, s: Session):
    user=current_user(request,s)
    if not user: raise HTTPException(401, "Please sign in with a verified account.")
    return user

def send_email(to_email: str, subject: str, body: str):
    host=os.getenv("SMTP_HOST"); user=os.getenv("SMTP_USER"); pw=os.getenv("SMTP_PASSWORD")
    if not all([host,user,pw,os.getenv("SMTP_FROM")]):
        print(f"[EMAIL NOT SENT: configure SMTP] To={to_email} Subject={subject}\n{body}")
        return False
    msg=EmailMessage(); msg["Subject"]=subject; msg["From"]=os.getenv("SMTP_FROM"); msg["To"]=to_email; msg.set_content(body)
    with smtplib.SMTP(host, int(os.getenv("SMTP_PORT","587")), timeout=20) as smtp:
        smtp.starttls(); smtp.login(user,pw); smtp.send_message(msg)
    return True

def page(request, name, **ctx):
    return templates.TemplateResponse(name, {"request":request, "app_name":APP_NAME, "role_labels":ROLE_LABELS, **ctx})

@app.get("/health")
def health(): return {"status":"ok","service":"contractorflow"}

@app.get("/", response_class=HTMLResponse)
def home(request: Request, s: Session=Depends(db)):
    user=current_user(request,s)
    if user: return RedirectResponse("/dashboard",303)
    return page(request,"home.html")

@app.get("/register", response_class=HTMLResponse)
def register_page(request: Request): return page(request,"register.html", error=None)

@app.post("/register")
def register(request: Request, company_name: str=Form(...), email: str=Form(...), password: str=Form(...), s: Session=Depends(db)):
    email=email.strip().lower()
    if len(password)<10: return page(request,"register.html",error="Use a password with at least 10 characters.")
    if s.scalar(select(User).where(User.email==email)): return page(request,"register.html",error="This email is already registered.")
    company=Company(name=company_name.strip()); s.add(company); s.flush()
    token=secrets.token_urlsafe(32)
    u=User(company_id=company.id,email=email,password_hash=password_hash.hash(password),role="owner_admin",verified=False,verify_token=token,verify_expires=datetime.utcnow()+timedelta(hours=24))
    s.add(u); s.commit()
    url=str(request.base_url).rstrip("/")+"/verify/"+token
    sent=send_email(email,"Verify your ContractorFlow account",f"Welcome to ContractorFlow.\n\nVerify your email within 24 hours:\n{url}\n")
    return page(request,"message.html",title="Check your email",message=("A verification link has been sent. " if sent else "Email delivery is not configured yet. Configure SMTP in Railway, then register again. For this development run, the verification URL is printed in the backend logs. "),extra=("Verification URL: "+url if not sent else ""))

@app.get("/verify/{token}", response_class=HTMLResponse)
def verify(token: str, request: Request, s: Session=Depends(db)):
    u=s.scalar(select(User).where(User.verify_token==token))
    if not u or not u.verify_expires or u.verify_expires < datetime.utcnow():
        return page(request,"message.html",title="Link expired",message="This verification link is invalid or expired. Ask your administrator to resend an invitation.")
    u.verified=True; u.verify_token=None; u.verify_expires=None; s.commit()
    return page(request,"message.html",title="Email verified",message="Your email is verified. You can now sign in.")

@app.get("/login", response_class=HTMLResponse)
def login_page(request: Request): return page(request,"login.html",error=None)
@app.post("/login")
def login(request: Request, email: str=Form(...), password: str=Form(...), s: Session=Depends(db)):
    u=s.scalar(select(User).where(User.email==email.strip().lower()))
    if not u or not password_hash.verify(password,u.password_hash):
        return page(request,"login.html",error="Incorrect email or password.")
    if not u.active: return page(request,"login.html",error="Your account is disabled. Contact your administrator.")
    if not u.verified: return page(request,"login.html",error="Please verify your email before signing in.")
    request.session.clear(); request.session["uid"]=u.id
    return RedirectResponse("/dashboard",303)
@app.post("/logout")
def logout(request: Request):
    request.session.clear(); return RedirectResponse("/",303)

@app.get("/dashboard", response_class=HTMLResponse)
def dashboard(request: Request, s: Session=Depends(db)):
    u=require_user(request,s)
    tasks=list(s.scalars(select(Task).where(Task.company_id==u.company_id).order_by(Task.id.desc())))
    users=list(s.scalars(select(User).where(User.company_id==u.company_id,User.active==True)))
    return page(request,"dashboard.html",user=u,tasks=tasks,users=users,roles=ROLES)

@app.post("/tasks")
def create_task(request: Request, title: str=Form(...), description: str=Form(""), assigned_to: str=Form(""), s: Session=Depends(db)):
    u=require_user(request,s)
    if u.role not in ["owner_admin","operations_manager","project_manager"]:
        raise HTTPException(403,"Your role cannot assign tasks.")
    assignee=int(assigned_to) if assigned_to else None
    if assignee:
        target=s.get(User,assignee)
        if not target or target.company_id!=u.company_id: raise HTTPException(400,"Invalid assignee.")
    s.add(Task(company_id=u.company_id,created_by=u.id,assigned_to=assignee,title=title.strip(),description=description.strip()))
    s.commit(); return RedirectResponse("/dashboard",303)

@app.post("/tasks/{task_id}/status")
def update_task(task_id: int, request: Request, status: str=Form(...), s: Session=Depends(db)):
    u=require_user(request,s)
    if status not in ["open","in_progress","done"]: raise HTTPException(400,"Invalid status.")
    t=s.get(Task,task_id)
    if not t or t.company_id!=u.company_id: raise HTTPException(404,"Task not found.")
    if u.role not in ["owner_admin","operations_manager","project_manager"] and t.assigned_to!=u.id:
        raise HTTPException(403,"You can only update tasks assigned to you.")
    t.status=status; s.commit(); return RedirectResponse("/dashboard",303)

@app.post("/admin/users")
def invite_user(request: Request, email: str=Form(...), role: str=Form(...), s: Session=Depends(db)):
    u=require_user(request,s)
    if u.role!="owner_admin": raise HTTPException(403,"Only an owner/admin can invite users.")
    email=email.strip().lower()
    if role not in ROLES or role=="owner_admin": raise HTTPException(400,"Invalid role.")
    existing=s.scalar(select(User).where(User.email==email))
    if existing: raise HTTPException(400,"Email already exists.")
    # Invitee sets their own password through the secure one-time invitation link.
    token=secrets.token_urlsafe(32)
    temp_hash=password_hash.hash(secrets.token_urlsafe(32))
    invite=User(company_id=u.company_id,email=email,password_hash=temp_hash,role=role,verified=False,verify_token=token,verify_expires=datetime.utcnow()+timedelta(hours=24))
    s.add(invite); s.commit()
    url=str(request.base_url).rstrip("/")+"/accept-invite/"+token
    sent=send_email(email,"You are invited to ContractorFlow",f"You have been invited as {ROLE_LABELS[role]}.\nSet your password and activate your account within 24 hours:\n{url}\n")
    return RedirectResponse("/dashboard?invite="+("sent" if sent else "smtp-needed"),303)

@app.get("/accept-invite/{token}", response_class=HTMLResponse)
def accept_page(token: str, request: Request, s: Session=Depends(db)):
    u=s.scalar(select(User).where(User.verify_token==token))
    if not u or not u.verify_expires or u.verify_expires<datetime.utcnow(): return page(request,"message.html",title="Invite expired",message="Ask your company admin to send a new invitation.")
    return page(request,"accept_invite.html",token=token,error=None,email=u.email)
@app.post("/accept-invite/{token}")
def accept_invite(token: str, request: Request, password: str=Form(...), s: Session=Depends(db)):
    u=s.scalar(select(User).where(User.verify_token==token))
    if not u or not u.verify_expires or u.verify_expires<datetime.utcnow(): return page(request,"message.html",title="Invite expired",message="Ask your company admin to send a new invitation.")
    if len(password)<10: return page(request,"accept_invite.html",token=token,error="Use at least 10 characters.",email=u.email)
    u.password_hash=password_hash.hash(password); u.verified=True; u.verify_token=None; u.verify_expires=None; s.commit()
    return RedirectResponse("/login",303)
