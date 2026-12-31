import os, secrets, smtplib
from datetime import datetime, timedelta
from email.message import EmailMessage
from typing import Optional
from pathlib import Path
from fastapi import FastAPI, Request, Form, Depends, HTTPException, UploadFile, File
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware
from sqlalchemy import create_engine, String, Integer, DateTime, ForeignKey, Boolean, Text, Float, select, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker, Session
from pwdlib import PasswordHash

APP_NAME='ContractorFlow'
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
 __tablename__='users'; id:Mapped[int]=mapped_column(primary_key=True); company_id:Mapped[int]=mapped_column(ForeignKey('companies.id'),index=True); email:Mapped[str]=mapped_column(String(255),unique=True,index=True); password_hash:Mapped[str]=mapped_column(String(255)); role:Mapped[str]=mapped_column(String(40),default='site_supervisor'); verified:Mapped[bool]=mapped_column(Boolean,default=False); active:Mapped[bool]=mapped_column(Boolean,default=True); verify_token:Mapped[Optional[str]]=mapped_column(String(128),nullable=True); verify_expires:Mapped[Optional[datetime]]=mapped_column(DateTime,nullable=True); created_at:Mapped[datetime]=mapped_column(DateTime,default=datetime.utcnow)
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
def send_email(to_email,subject,body):
 host=os.getenv('SMTP_HOST'); user=os.getenv('SMTP_USER'); pw=os.getenv('SMTP_PASSWORD'); sender=os.getenv('SMTP_FROM')
 if not all([host,user,pw,sender]): return False
 msg=EmailMessage(); msg['Subject']=subject; msg['From']=sender; msg['To']=to_email; msg.set_content(body)
 with smtplib.SMTP(host,int(os.getenv('SMTP_PORT','587')),timeout=20) as smtp:
  smtp.starttls(); smtp.login(user,pw); smtp.send_message(msg)
 return True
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
@app.get('/',response_class=HTMLResponse)
def home(request:Request,s:Session=Depends(db)):
 if current_user(request,s): return RedirectResponse('/dashboard',303)
 return page(request,'home.html')
@app.get('/register',response_class=HTMLResponse)
def register_page(request:Request): return page(request,'register.html',error=None)
@app.post('/register')
def register(request:Request,company_name:str=Form(...),email:str=Form(...),password:str=Form(...),s:Session=Depends(db)):
 email=email.strip().lower()
 if len(password)<10:return page(request,'register.html',error='Use a password with at least 10 characters.')
 if s.scalar(select(User).where(User.email==email)):return page(request,'register.html',error='This email is already registered.')
 c=Company(name=company_name.strip());s.add(c);s.flush();token=secrets.token_urlsafe(32)
 u=User(company_id=c.id,email=email,password_hash=password_hash.hash(password),role='owner_admin',verified=False,verify_token=token,verify_expires=datetime.utcnow()+timedelta(hours=24));s.add(u);s.commit()
 url=str(request.base_url).rstrip('/')+'/verify/'+token
 sent=send_email(email,'Verify your ContractorFlow account',f'Welcome to ContractorFlow. Verify your email within 24 hours: {url}')
 if not sent and os.getenv('APP_ENV')=='production': return page(request,'message.html',title='Email setup required',message='Your account was created but email delivery is unavailable. Ask the administrator to configure SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASSWORD and SMTP_FROM, then request a new verification email.',extra='')
 return page(request,'message.html',title='Check your email',message='A verification link has been sent.' if sent else 'SMTP is not configured. Development verification link:',extra='' if sent else url)
@app.get('/verify/{token}',response_class=HTMLResponse)
def verify(token:str,request:Request,s:Session=Depends(db)):
 u=s.scalar(select(User).where(User.verify_token==token))
 if not u or not u.verify_expires or u.verify_expires<datetime.utcnow():return page(request,'message.html',title='Link expired',message='This verification link is invalid or expired.',extra='')
 u.verified=True;u.verify_token=None;u.verify_expires=None;s.commit();return page(request,'message.html',title='Email verified',message='Your email is verified. You can now sign in.',extra='')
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
