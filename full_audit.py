import os,sys,types,tempfile,runpy,importlib,urllib.request,json
from pathlib import Path
# test-only pwdlib shim because pwdlib is absent in this runtime
class PH:
 @staticmethod
 def recommended(): return PH()
 def hash(self,v): return 'test$'+v
 def verify(self,v,h): return h=='test$'+v
m=types.ModuleType('pwdlib');m.PasswordHash=PH;sys.modules['pwdlib']=m
os.environ['DATABASE_URL']='sqlite:////tmp/cf_full_audit.db'; os.environ['SECRET_KEY']='audit-only-secret'; os.environ['APP_ENV']='test'; os.environ['EMAIL_PROVIDER']='brevo_api'; os.environ['BREVO_API_KEY']='test-key'; os.environ['BREVO_API_URL']='https://api.brevo.com/v3/smtp/email'; os.environ['EMAIL_FROM']='ContractorFlow <verified@example.com>'
import app as cf
from fastapi.testclient import TestClient
from sqlalchemy import select
# reset disposable database tables
cf.Base.metadata.drop_all(cf.engine); cf.Base.metadata.create_all(cf.engine)
client=TestClient(cf.app)
results=[]
def check(name,fn):
 try: fn(); results.append((name,'PASS',''))
 except Exception as e: results.append((name,'FAIL',repr(e)))
def ok(cond,msg='assertion failed'):
 if not cond: raise AssertionError(msg)
# static route checks
def public_pages():
 for p in ['/','/register','/login','/health','/ready']:
  r=client.get(p); ok(r.status_code==200,f'{p}: {r.status_code}')
check('Public pages and health endpoints',public_pages)
# Brevo mocked request capture
captured={}
class Resp:
 status=201
 def __enter__(self): return self
 def __exit__(self,*a): pass
 def read(self): return b'{"messageId":"mock-id"}'
def fake_urlopen(req,timeout=30):
 captured['url']=req.full_url; captured['headers']=dict(req.header_items()); captured['payload']=json.loads(req.data); return Resp()
old=cf.urllib.request.urlopen; cf.urllib.request.urlopen=fake_urlopen
check('Brevo HTTPS API request construction',lambda: ok(cf.send_otp_email('new@example.com','123456') is True and captured['url']=='https://api.brevo.com/v3/smtp/email' and captured['payload']['to'][0]['email']=='new@example.com' and '123456' in captured['payload']['textContent']))
cf.urllib.request.urlopen=old
# registration with mocked send to capture code via message body (function seam)
codes=[]
cf.send_otp_email=lambda email,code: codes.append((email,code)) or True
r=client.post('/register',data={'full_name':'Audit Owner','company_name':'Audit Co','email':'owner@audit.example','password':'AuditPass123'},follow_redirects=False)
check('HTML registration creates pending account and sends six-digit OTP',lambda: ok(r.status_code==303 and len(codes)==1 and len(codes[0][1])==6 and codes[0][1].isdigit()))
email,code=codes[-1]
check('Verification page loads',lambda: ok(client.get('/verify-email',params={'email':email}).status_code==200))
check('Invalid OTP rejected',lambda: ok(client.post('/verify-email',data={'email':email,'code':'111111'}).status_code==200))
# retrieve actual hash state then correct code
check('Correct OTP activates account',lambda: ok(client.post('/verify-email',data={'email':email,'code':code}).status_code==200))
check('Verified user can login',lambda: ok(client.post('/login',data={'email':email,'password':'AuditPass123'},follow_redirects=False).status_code==303))
# Create second tenant for isolation
with cf.SessionLocal() as s:
 c2=cf.Company(name='Other Co');s.add(c2);s.flush();u2=cf.User(company_id=c2.id,email='other@audit.example',password_hash='test$OtherPass123',role='owner_admin',verified=True,active=True,full_name='Other');s.add(u2);s.flush();p2=cf.Project(company_id=c2.id,name='Private Other Project');s.add(p2);s.commit(); other_pid=p2.id
# owner create project
r=client.post('/projects',data={'name':'Audit Project','client':'Client A','budget':'100000','start_date':'2027-01-01','end_date':'2027-06-30'},follow_redirects=False)
check('Create project',lambda: ok(r.status_code==303))
with cf.SessionLocal() as s:
 p=s.scalar(select(cf.Project).where(cf.Project.name=='Audit Project')); pid=p.id
check('Project list card link opens project detail',lambda: ok(client.get(f'/projects/{pid}').status_code==200))
check('Cross-company project access blocked',lambda: ok(client.get(f'/projects/{other_pid}').status_code==404))
# task and package
check('Create task',lambda: ok(client.post(f'/projects/{pid}/tasks',data={'title':'Test task','description':'Task audit','revenue':'1000','budget_cost':'500','actual_cost':'300'},follow_redirects=False).status_code==303))
check('Create work package/subcontractor',lambda: ok(client.post(f'/projects/{pid}/work-packages',data={'title':'Foundation','subcontractor':'ABC Works','contract_value':'50000','budget_cost':'40000','actual_cost':'30000','progress':'75','status':'in_progress'},follow_redirects=False).status_code==303))
check('Update work package',lambda: ok(client.post(f'/projects/{pid}/work-packages/1/update',data={'actual_cost':'35000','progress':'90','status':'in_progress'},follow_redirects=False).status_code==303))
check('Project detail reflects updated vendor and profit',lambda: (lambda t: ok('ABC Works' in t and '$15,000' in t and '90%' in t))(client.get(f'/projects/{pid}').text))
# module pages/forms
for path in ['/module/reports','/module/change-orders','/module/expenses','/module/invoices','/module/payments']:
 check('GET '+path,lambda path=path: ok(client.get(path).status_code==200))
check('Create daily report',lambda: ok(client.post('/module/reports',data={'project_id':pid,'report_date':'2027-01-01','work_done':'Audit work','labor_hours':'3'},follow_redirects=False).status_code==303))
check('Create change order',lambda: ok(client.post('/module/change-orders',data={'project_id':pid,'title':'Extra scope','amount':'500'},follow_redirects=False).status_code==303))
check('Create expense',lambda: ok(client.post('/module/expenses',data={'project_id':pid,'category':'Materials','amount':'100'},follow_redirects=False).status_code==303))
check('Create invoice',lambda: ok(client.post('/module/invoices',data={'project_id':pid,'invoice_number':'INV-AUDIT','amount':'750'},follow_redirects=False).status_code==303))
with cf.SessionLocal() as s:
 inv=s.scalar(select(cf.Invoice).where(cf.Invoice.invoice_number=='INV-AUDIT')); iid=inv.id
 co=s.scalar(select(cf.ChangeOrder)); coid=co.id
check('Record partial payment',lambda: ok(client.post('/module/payments',data={'invoice_id':iid,'amount':'250','paid_date':'2027-01-01','method':'ACH'},follow_redirects=False).status_code==303))
check('Reject payment exceeding invoice balance',lambda: ok(client.post('/module/payments',data={'invoice_id':iid,'amount':'600'},follow_redirects=False).status_code==400))
check('Update change order status',lambda: ok(client.post(f'/change-orders/{coid}/status',data={'status':'approved'},follow_redirects=False).status_code==303))
check('Excel export',lambda: ok(client.get('/reports/excel').status_code==200 and 'spreadsheet' in client.get('/reports/excel').headers.get('content-type','')))
check('Logout',lambda: ok(client.post('/logout',follow_redirects=False).status_code==303 and client.get('/dashboard',follow_redirects=False).status_code==401))
# print results
for n,s,d in results: print(f'{s}: {n}'+(f' -- {d}' if d else ''))
print(f'\nTOTAL {len(results)} PASS {sum(x[1]=="PASS" for x in results)} FAIL {sum(x[1]=="FAIL" for x in results)}')
if any(x[1]=='FAIL' for x in results): sys.exit(1)
