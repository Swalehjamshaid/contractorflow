"""Disposable SQLite route smoke tests. No production credentials or database used."""
import os, sys, types, tempfile
class PH:
    @staticmethod
    def recommended(): return PH()
    def hash(self, value): return 'test$'+value
    def verify(self, value, hashed): return hashed == 'test$'+value
m=types.ModuleType('pwdlib'); m.PasswordHash=PH; sys.modules['pwdlib']=m
os.environ['DATABASE_URL']='sqlite:////tmp/cf_all_links_test.db'; os.environ['SECRET_KEY']='local-test-secret'; os.environ['APP_ENV']='test'
import app as cf
from fastapi.testclient import TestClient
from sqlalchemy import select
with cf.SessionLocal() as s:
    s.query(cf.Payment).delete(); s.query(cf.Invoice).delete(); s.query(cf.Expense).delete(); s.query(cf.ChangeOrder).delete(); s.query(cf.DailyReport).delete(); s.query(cf.Project).delete(); s.query(cf.User).delete(); s.query(cf.Company).delete(); s.commit()
    c=cf.Company(name='Test Co'); s.add(c); s.flush(); u=cf.User(company_id=c.id,email='owner@test.example',password_hash='test$Pass12345',role='owner_admin',verified=True,active=True,full_name='Owner'); s.add(u); s.flush(); p=cf.Project(company_id=c.id,name='Test Project',budget=10000); s.add(p); s.commit(); pid=p.id
client=TestClient(cf.app)
r=client.post('/login',data={'email':'owner@test.example','password':'Pass12345'},follow_redirects=False); assert r.status_code==303, r.text
for path in ['/dashboard','/module/reports','/module/change-orders','/module/expenses','/module/invoices','/module/payments',f'/projects/{pid}']:
    r=client.get(path); assert r.status_code==200,(path,r.status_code,r.text[:300])
checks=[]
for path,data in [('/module/reports',{'project_id':pid,'report_date':'2027-01-01','work_done':'Test work','labor_hours':'2'}),('/module/change-orders',{'project_id':pid,'title':'Extra work','amount':'500'}),('/module/expenses',{'project_id':pid,'category':'Materials','amount':'100'}),('/module/invoices',{'project_id':pid,'invoice_number':'INV-001','amount':'750'})]:
    r=client.post(path,data=data,follow_redirects=False); assert r.status_code==303,(path,r.status_code,r.text); checks.append(path)
with cf.SessionLocal() as s: inv=s.scalar(select(cf.Invoice).where(cf.Invoice.invoice_number=='INV-001')); iid=inv.id
r=client.post('/module/payments',data={'invoice_id':iid,'amount':'250','paid_date':'2027-01-01','method':'ACH'},follow_redirects=False); assert r.status_code==303,r.text
with cf.SessionLocal() as s: co=s.scalar(select(cf.ChangeOrder)); cid=co.id
r=client.post(f'/change-orders/{cid}/status',data={'status':'approved'},follow_redirects=False); assert r.status_code==303,r.text
# invitation is tested with mocked sender; real Brevo is intentionally not contacted.
cf.send_email=lambda *args: True
r=client.post('/admin/users',data={'email':'newuser@test.example','role':'project_manager'},follow_redirects=False); assert r.status_code==303,r.text
print('PASS: all module GET pages, create forms, payment posting, CO status and invitation route')
