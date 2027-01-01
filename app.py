import os, uuid, secrets, hashlib, hmac, json
from pathlib import Path
from datetime import datetime, date, timedelta
import requests
import pandas as pd
import streamlit as st
import plotly.express as px
from sqlalchemy import create_engine, text

ROOT=Path(__file__).parent
UPLOADS=ROOT/"uploads"; UPLOADS.mkdir(exist_ok=True)
def dburl():
    u=os.getenv("DATABASE_URL","").strip()
    if u.startswith("postgres://"): u=u.replace("postgres://","postgresql+psycopg://",1)
    elif u.startswith("postgresql://") and "+psycopg" not in u: u=u.replace("postgresql://","postgresql+psycopg://",1)
    return u or "sqlite:///contractorflow_local.db"
engine=create_engine(dburl(),pool_pre_ping=True,future=True)
DDL=[
"CREATE TABLE IF NOT EXISTS companies(id TEXT PRIMARY KEY,name TEXT NOT NULL,country TEXT,created_at TEXT DEFAULT CURRENT_TIMESTAMP)",
"CREATE TABLE IF NOT EXISTS users(id TEXT PRIMARY KEY,company_id TEXT,email TEXT UNIQUE NOT NULL,full_name TEXT,password_hash TEXT,role TEXT DEFAULT 'owner',verified INTEGER DEFAULT 0,otp_hash TEXT,otp_expires TEXT,otp_sent TEXT,otp_attempts INTEGER DEFAULT 0)",
"CREATE TABLE IF NOT EXISTS projects(id TEXT PRIMARY KEY,company_id TEXT,name TEXT NOT NULL,customer TEXT NOT NULL,country TEXT,region TEXT,city TEXT,address TEXT,currency TEXT,contract_value REAL DEFAULT 0,project_type TEXT,start_date TEXT,due_date TEXT,status TEXT DEFAULT 'Active')",
"CREATE TABLE IF NOT EXISTS vendors(id TEXT PRIMARY KEY,project_id TEXT,name TEXT,service TEXT,contact TEXT,email TEXT,contract_amount REAL DEFAULT 0,currency TEXT,payment_terms TEXT,start_date TEXT,due_date TEXT,status TEXT,notes TEXT)",
"CREATE TABLE IF NOT EXISTS tasks(id TEXT PRIMARY KEY,project_id TEXT,name TEXT,trade TEXT,vendor_id TEXT,responsible TEXT,planned_start TEXT,planned_finish TEXT,actual_finish TEXT,budget REAL DEFAULT 0,progress REAL DEFAULT 0,status TEXT DEFAULT 'Not started',notes TEXT)",
"CREATE TABLE IF NOT EXISTS materials(id TEXT PRIMARY KEY,project_id TEXT,item TEXT,category TEXT,supplier_id TEXT,quantity REAL,unit TEXT,unit_cost REAL,ordered_date TEXT,expected_date TEXT,received_qty REAL DEFAULT 0,received_date TEXT,status TEXT,notes TEXT)",
"CREATE TABLE IF NOT EXISTS bills(id TEXT PRIMARY KEY,project_id TEXT,vendor_id TEXT,task_id TEXT,category TEXT,description TEXT,amount REAL,currency TEXT,invoice_no TEXT,invoice_date TEXT,status TEXT,file_path TEXT)",
"CREATE TABLE IF NOT EXISTS customer_invoices(id TEXT PRIMARY KEY,project_id TEXT,party TEXT,invoice_no TEXT,invoice_type TEXT,amount REAL,currency TEXT,issue_date TEXT,due_date TEXT,paid_amount REAL DEFAULT 0,status TEXT,file_path TEXT)",
"CREATE TABLE IF NOT EXISTS evidence(id TEXT PRIMARY KEY,project_id TEXT,task_id TEXT,captured_by TEXT,captured_at TEXT,description TEXT,file_path TEXT,review_status TEXT DEFAULT 'Pending',reviewer TEXT,review_notes TEXT,claimed_progress REAL DEFAULT 0)",
"CREATE TABLE IF NOT EXISTS progress_updates(id TEXT PRIMARY KEY,project_id TEXT,task_id TEXT,update_date TEXT,description TEXT,percent_complete REAL,author TEXT)",
"CREATE TABLE IF NOT EXISTS approvals(id TEXT PRIMARY KEY,project_id TEXT,task_id TEXT,kind TEXT,reference TEXT,status TEXT,requested_by TEXT,decision_by TEXT,request_date TEXT,decision_date TEXT,notes TEXT)",
"CREATE TABLE IF NOT EXISTS audit_log(id TEXT PRIMARY KEY,company_id TEXT,actor TEXT,action TEXT,entity TEXT,entity_id TEXT,created_at TEXT DEFAULT CURRENT_TIMESTAMP)",
"CREATE TABLE IF NOT EXISTS change_orders(id TEXT PRIMARY KEY,company_id TEXT,project_id TEXT NOT NULL,title TEXT NOT NULL,description TEXT,reason TEXT,requested_by TEXT,status TEXT DEFAULT 'Draft',pricing_type TEXT DEFAULT 'Lump sum',amount NUMERIC(14,2) DEFAULT 0,currency TEXT,submitted_at TEXT,decision_at TEXT,decision_notes TEXT,created_at TEXT DEFAULT CURRENT_TIMESTAMP)",
"CREATE TABLE IF NOT EXISTS payments(id TEXT PRIMARY KEY,company_id TEXT,project_id TEXT NOT NULL,invoice_id TEXT,party TEXT,amount NUMERIC(14,2) NOT NULL,currency TEXT,paid_date TEXT,method TEXT,reference TEXT,status TEXT DEFAULT 'Recorded',notes TEXT)",
"CREATE TABLE IF NOT EXISTS project_documents(id TEXT PRIMARY KEY,company_id TEXT,project_id TEXT NOT NULL,document_type TEXT,title TEXT,file_path TEXT,uploaded_by TEXT,created_at TEXT DEFAULT CURRENT_TIMESTAMP)",
"CREATE TABLE IF NOT EXISTS ai_activity(id TEXT PRIMARY KEY,company_id TEXT,project_id TEXT,user_id TEXT,module TEXT,prompt TEXT,result TEXT,model TEXT,created_at TEXT DEFAULT CURRENT_TIMESTAMP)"
]
with engine.begin() as c:
    for ddl in DDL: c.execute(text(ddl))
def read(sql,p=None):
    with engine.connect() as c:return pd.read_sql(text(sql),c,params=p or {})
def write(sql,p=None):
    with engine.begin() as c:c.execute(text(sql),p or {})
def savefile(f,tag):
    if not f:return None
    n=f"{tag}_{uuid.uuid4().hex[:10]}_{Path(f.name).name.replace(' ','_')}"
    (UPLOADS/n).write_bytes(f.getbuffer());return "uploads/"+n
def money(v,cur):return f"{cur} {float(v or 0):,.2f}"
def send_otp(email,code):
    provider=os.getenv("EMAIL_PROVIDER","brevo_api")
    if provider=="brevo_api":
        key=os.getenv("BREVO_API_KEY",""); url=os.getenv("BREVO_API_URL","https://api.brevo.com/v3/smtp/email")
        sender=os.getenv("EMAIL_FROM","ContractorFlow <noreply@example.com>")
        if not key:return False,"BREVO_API_KEY is not configured in Railway."
        try:
            name,addr=(sender.split("<",1)[0].strip(),sender.split("<",1)[1].strip("> ")) if "<" in sender else ("ContractorFlow",sender)
            r=requests.post(url,headers={"api-key":key,"accept":"application/json","content-type":"application/json"},
             json={"sender":{"name":name or "ContractorFlow","email":addr},"to":[{"email":email}],"subject":"Your ContractorFlow verification code",
             "htmlContent":f"<p>Your verification code is <b>{code}</b>.</p><p>It expires in {os.getenv('OTP_EXPIRE_MINUTES','10')} minutes.</p>"},timeout=20)
            return r.ok, (r.text[:400] if not r.ok else "Email accepted by Brevo.")
        except Exception as e:return False,str(e)
    return False,"Unsupported EMAIL_PROVIDER. Configure brevo_api."
def groq_generate(module, prompt, context=None):
    """Call Groq. AI output is advisory only and never writes operational records."""
    key=os.getenv("GROQ_API_KEY", "").strip()
    if not key: raise RuntimeError("GROQ_API_KEY is not configured in Railway Variables.")
    model=os.getenv("GROQ_MODEL", "openai/gpt-oss-120b").strip()
    system=("You are ContractorFlow Copilot for US and Canadian construction contractors, especially specialty trades. "
            "Be practical, concise, structured and transparent about assumptions. Help with estimating workflows, "
            "scope gaps, scheduling, procurement, daily reports, field evidence, change orders, billing, cash flow, "
            "closeout and operational reporting. Never invent project facts, prices, quantities, hours, approvals, "
            "payments, permits, code requirements or legal conclusions. Do not provide definitive legal, tax, safety "
            "or engineering advice. Identify jurisdiction-specific items for qualified local review. Never claim to "
            "have saved or changed a record. Return draft recommendations for human review.")
    payload={"model":model,"messages":[{"role":"system","content":system},{"role":"user","content":f"Module: {module}\nProject context (source data only):\n{context or 'No project selected.'}\n\nRequest:\n{prompt}"}],"temperature":0.2,"max_tokens":1800}
    response=requests.post("https://api.groq.com/openai/v1/chat/completions",headers={"Authorization":f"Bearer {key}","Content-Type":"application/json"},json=payload,timeout=60)
    if not response.ok: raise RuntimeError(f"Groq API error {response.status_code}: {response.text[:500]}")
    data=response.json(); return data["choices"][0]["message"]["content"], model

st.set_page_config(page_title="ContractorFlow",page_icon="🏗️",layout="wide")
st.markdown("""<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700;800&family=Manrope:wght@600;700;800&display=swap');
:root{--ink:#14263d;--muted:#66768b;--line:#e4eaf1;--teal:#0f9d8a;--blue:#2764e7}
html,body,[class*="css"]{font-family:'DM Sans',sans-serif;color:var(--ink)}
.block-container{max-width:1580px;padding:1.15rem 2.2rem 3rem}
[data-testid="stAppViewContainer"]{background:#f6f8fb}
[data-testid="stHeader"]{background:rgba(246,248,251,.86)}
section[data-testid="stSidebar"]{background:#10243a;border-right:1px solid #203b57}
section[data-testid="stSidebar"] *{color:#eaf2fb!important}
section[data-testid="stSidebar"] [data-testid="stRadio"] label{padding:7px 10px;border-radius:9px}
section[data-testid="stSidebar"] [aria-checked="true"]{background:#1c3a56;border-radius:9px}
.hero{padding:27px 30px;border-radius:22px;background:radial-gradient(circle at 85% 10%,rgba(50,211,181,.30),transparent 30%),linear-gradient(115deg,#10243a 0%,#173d59 58%,#087e79 100%);color:white;margin:0 0 20px;box-shadow:0 14px 35px rgba(20,38,61,.12);position:relative;overflow:hidden}
.hero h1{font-family:Manrope,sans-serif;font-size:31px;font-weight:800;margin:0;letter-spacing:-.8px}.hero p{margin:7px 0 0;color:#d6e8ef;font-size:14px}.hero .eyebrow{font-size:10px;letter-spacing:2px;font-weight:800;color:#8de6d6;margin-bottom:8px}
.hero .hero-tag{display:inline-block;margin-top:16px;padding:7px 12px;border:1px solid rgba(255,255,255,.2);border-radius:30px;background:rgba(255,255,255,.08);font-size:11px;color:#e8fffa}
h1,h2,h3{font-family:Manrope,sans-serif;letter-spacing:-.35px;color:#14263d}
h2{font-size:25px!important;font-weight:800!important}h3{font-size:17px!important;font-weight:750!important}
[data-testid="stMetric"]{background:white;border:1px solid #e4eaf1;padding:16px 17px;border-radius:16px;box-shadow:0 4px 16px rgba(20,38,61,.035)}
[data-testid="stMetricLabel"]{font-size:12px!important;color:#718096!important;font-weight:650}
[data-testid="stMetricValue"]{font-size:25px!important;font-weight:800;color:#172b45}
[data-testid="stMetricDelta"]{font-size:11px}
.stButton>button{border-radius:10px;font-weight:700;border:1px solid #d9e2ec;padding:.55rem 1rem}
.stButton>button[kind="primary"]{background:linear-gradient(100deg,#176c79,#0f9d8a);border:0;color:white;box-shadow:0 6px 14px rgba(15,157,138,.16)}
[data-testid="stForm"]{background:white;border:1px solid #e4eaf1;padding:18px;border-radius:16px}
[data-testid="stDataFrame"]{border:1px solid #e4eaf1;border-radius:12px;overflow:hidden}
[data-testid="stTabs"] button{font-weight:700}
.cf-section{display:flex;align-items:center;justify-content:space-between;margin:16px 0 10px}.cf-section small{color:#7b8999;font-weight:600}
.cf-process{display:grid;grid-template-columns:repeat(6,1fr);gap:8px;margin:10px 0 18px}
.cf-step{background:white;border:1px solid #e4eaf1;border-radius:13px;padding:12px 10px;text-align:center;color:#40546c;font-size:11px;font-weight:700}
.cf-step b{display:block;font-size:18px;margin-bottom:4px;color:#0e8f83}
.cf-card{background:white;border:1px solid #e4eaf1;border-radius:16px;padding:16px 18px;min-height:94px}
.cf-card .k{font-size:11px;color:#718096;font-weight:700;text-transform:uppercase;letter-spacing:.7px}.cf-card .v{font-size:23px;color:#172b45;font-weight:800;margin-top:5px}.cf-card .s{font-size:11px;color:#8290a0;margin-top:3px}
@media(max-width:800px){.block-container{padding:1rem}.cf-process{grid-template-columns:repeat(3,1fr)}.hero{padding:22px}}
</style>""",unsafe_allow_html=True)

# Account onboarding: polished split-screen experience with verified email flow.
if "user" not in st.session_state:
    st.session_state.user = None

if not st.session_state.user:
    st.markdown("""
    <style>
      .auth-wrap{display:grid;grid-template-columns:1.08fr .92fr;gap:24px;align-items:stretch;margin:10px 0 24px}
      .auth-story{background:linear-gradient(145deg,#10243a 0%,#17435b 58%,#087e79 100%);border-radius:22px;padding:34px;color:#fff;min-height:470px;display:flex;flex-direction:column;justify-content:space-between;box-shadow:0 18px 45px rgba(16,36,58,.13)}
      .auth-story .eyebrow{font-size:10px;letter-spacing:2px;font-weight:800;color:#8de6d6}
      .auth-story h2{color:white!important;font-size:34px!important;line-height:1.12;margin:20px 0 12px}
      .auth-story p{color:#d9e9f0;font-size:14px;line-height:1.65}
      .auth-pills{display:flex;flex-wrap:wrap;gap:8px;margin-top:22px}
      .auth-pill{border:1px solid rgba(255,255,255,.2);background:rgba(255,255,255,.08);padding:8px 11px;border-radius:30px;font-size:11px;color:#effffc}
      .auth-proof{display:grid;grid-template-columns:repeat(3,1fr);gap:10px;margin-top:28px}
      .auth-proof div{background:rgba(255,255,255,.08);border:1px solid rgba(255,255,255,.13);border-radius:12px;padding:12px}
      .auth-proof b{display:block;color:white;font-size:16px}.auth-proof span{font-size:10px;color:#c6dce5}
      .auth-panel{background:white;border:1px solid #e4eaf1;border-radius:22px;padding:24px 25px;box-shadow:0 12px 35px rgba(20,38,61,.06)}
      .auth-panel h3{margin-top:2px}.auth-note{color:#718096;font-size:12px;line-height:1.5}
      @media(max-width:850px){.auth-wrap{grid-template-columns:1fr}.auth-story{min-height:330px}.auth-proof{grid-template-columns:repeat(3,1fr)}}
    </style>
    <div class="auth-wrap">
      <section class="auth-story">
        <div>
          <div class="eyebrow">THE CONSTRUCTION OPERATING SYSTEM</div>
          <h2>Run every project.<br>From one place.</h2>
          <p>Connect the office and the jobsite. Keep scope, schedules, subcontractors, field evidence, change orders and cash flow moving together.</p>
          <div class="auth-pills"><span class="auth-pill">Project command centre</span><span class="auth-pill">Field evidence</span><span class="auth-pill">Change orders</span><span class="auth-pill">AI Copilot</span></div>
        </div>
        <div class="auth-proof">
          <div><b>Plan</b><span>Scope & schedule</span></div>
          <div><b>Control</b><span>Field & cost</span></div>
          <div><b>Collect</b><span>Invoice & payment</span></div>
        </div>
      </section>
      <section class="auth-panel">
        <div class="eyebrow" style="color:#0f9d8a;font-size:10px;letter-spacing:1.7px;font-weight:800">YOUR WORKSPACE STARTS HERE</div>
        <h3>Welcome to ContractorFlow</h3>
        <p class="auth-note">Create your company workspace or sign in to continue managing your construction operations.</p>
      </section>
    </div>
    """, unsafe_allow_html=True)
    left, right = st.columns([1.08, .92], gap="large")
    with left:
        st.subheader("Create your workspace")
        st.caption("Start with your company details. We will verify your work email before activation.")
        with st.form("register", clear_on_submit=False):
            nm=st.text_input("Full name", placeholder="Your name")
            co=st.text_input("Company name", placeholder="Your construction company")
            em=st.text_input("Work email", placeholder="you@company.com")
            pw=st.text_input("Password",type="password",help="Use at least 8 characters.")
            country=st.selectbox("Country",["United States","Canada"])
            go=st.form_submit_button("Create account and send verification code",type="primary",use_container_width=True)
        if go:
            em=em.strip().lower()
            if not all([nm.strip(),co.strip(),em,pw]) or len(pw)<8:
                st.error("Complete all fields. Password must contain at least 8 characters.")
            elif "@" not in em or "." not in em.rsplit("@",1)[-1]:
                st.error("Enter a valid email address.")
            elif read("SELECT id FROM users WHERE lower(email)=lower(:e)",{"e":em}).shape[0]:
                st.error("An account with this email already exists. Use the sign-in panel or contact support.")
            else:
                cid=str(uuid.uuid4()); uid=str(uuid.uuid4())
                digits=max(4,min(8,int(os.getenv("OTP_LENGTH","6"))))
                code=f"{secrets.randbelow(10**digits):0{digits}d}"
                salt=secrets.token_hex(16)
                ph=salt+":"+hashlib.pbkdf2_hmac("sha256",pw.encode(),salt.encode(),180000).hex()
                ok,msg=send_otp(em,code)
                if not ok:
                    st.error("Verification email could not be sent. Your account was not created. Check Brevo settings in Railway. Details: "+msg)
                else:
                    write("INSERT INTO companies(id,name,country) VALUES(:i,:n,:c)",{"i":cid,"n":co.strip(),"c":country})
                    write("INSERT INTO users(id,company_id,email,full_name,password_hash,otp_hash,otp_expires,otp_sent) VALUES(:i,:c,:e,:n,:p,:h,:x,:s)",
                      {"i":uid,"c":cid,"e":em,"n":nm.strip(),"p":ph,"h":hashlib.sha256(code.encode()).hexdigest(),"x":(datetime.utcnow()+timedelta(minutes=int(os.getenv("OTP_EXPIRE_MINUTES","10")))).isoformat(),"s":datetime.utcnow().isoformat()})
                    st.session_state.pending_email=em
                    st.success("Verification code sent. Enter it in the panel on the right.")
    with right:
        st.subheader("Access your workspace")
        st.caption("Verify your email, sign in, or request a fresh verification code.")
        tab_verify, tab_login = st.tabs(["Verify email", "Sign in"])
        with tab_verify:
            em=st.text_input("Email address",value=st.session_state.get("pending_email",""),key="verify_email_input")
            code=st.text_input("Verification code",max_chars=8,key="verify_code_input",placeholder="6-digit code")
            if st.button("Verify email",type="primary",use_container_width=True):
                u=read("SELECT * FROM users WHERE lower(email)=lower(:e)",{"e":em.strip()})
                if len(u)==0: st.error("Account not found. Create an account first.")
                else:
                    r=u.iloc[0]
                    expiry=r["otp_expires"]
                    if not expiry or datetime.utcnow()>datetime.fromisoformat(str(expiry)):
                        st.error("Verification code expired. Request a new code below.")
                    elif int(r.get("otp_attempts") or 0)>=int(os.getenv("OTP_MAX_ATTEMPTS","5")):
                        st.error("Too many incorrect attempts. Request a new code.")
                    elif not code.strip().isdigit() or not hmac.compare_digest(hashlib.sha256(code.strip().encode()).hexdigest(),str(r["otp_hash"] or "")):
                        write("UPDATE users SET otp_attempts=COALESCE(otp_attempts,0)+1 WHERE id=:i",{"i":r["id"]})
                        st.error("Invalid verification code.")
                    else:
                        write("UPDATE users SET verified=1,otp_hash=NULL,otp_expires=NULL,otp_attempts=0 WHERE id=:i",{"i":r["id"]})
                        st.success("Email verified. You can now sign in.")
            st.markdown("**Didn't receive the code?**")
            if st.button("Resend verification code",use_container_width=True):
                em=em.strip().lower()
                u=read("SELECT * FROM users WHERE lower(email)=lower(:e)",{"e":em})
                if len(u)==0: st.error("Account not found.")
                elif int(u.iloc[0]["verified"] or 0): st.info("This email is already verified. Please sign in.")
                else:
                    sent=u.iloc[0]["otp_sent"]
                    cooldown=int(os.getenv("OTP_RESEND_COOLDOWN_SECONDS","60"))
                    if sent and (datetime.utcnow()-datetime.fromisoformat(str(sent))).total_seconds()<cooldown:
                        st.warning(f"Please wait {cooldown} seconds between code requests.")
                    else:
                        digits=max(4,min(8,int(os.getenv("OTP_LENGTH","6"))))
                        new_code=f"{secrets.randbelow(10**digits):0{digits}d}"
                        ok,msg=send_otp(em,new_code)
                        if ok:
                            write("UPDATE users SET otp_hash=:h,otp_expires=:x,otp_sent=:s,otp_attempts=0 WHERE id=:i",{"h":hashlib.sha256(new_code.encode()).hexdigest(),"x":(datetime.utcnow()+timedelta(minutes=int(os.getenv("OTP_EXPIRE_MINUTES","10")))).isoformat(),"s":datetime.utcnow().isoformat(),"i":u.iloc[0]["id"]})
                            st.success("A new verification code has been sent.")
                        else: st.error("Email delivery failed: "+msg)
        with tab_login:
            em=st.text_input("Work email",key="login_email",placeholder="you@company.com")
            pw=st.text_input("Password",type="password",key="login_pw")
            if st.button("Sign in to ContractorFlow",type="primary",use_container_width=True):
                u=read("SELECT * FROM users WHERE lower(email)=lower(:e)",{"e":em.strip()})
                if len(u)==0: st.error("Account not found.")
                else:
                    r=u.iloc[0]
                    try:
                        salt,stored=(r["password_hash"] or ":").split(":",1)
                        candidate=hashlib.pbkdf2_hmac("sha256",pw.encode(),salt.encode(),180000).hex()
                    except Exception:
                        candidate=""
                        stored="!"
                    if not int(r["verified"] or 0): st.error("Please verify your email before signing in.")
                    elif not hmac.compare_digest(candidate,stored): st.error("Incorrect email or password.")
                    else:
                        st.session_state.user={"id":r["id"],"company_id":r["company_id"],"name":r["full_name"],"email":r["email"]}
                        st.rerun()
    st.stop()

user=st.session_state.user; company_id=user["company_id"]
st.markdown('<div class="hero"><div class="eyebrow">THE CONSTRUCTION OPERATING SYSTEM</div><h1>ContractorFlow</h1><p>From estimate to field evidence, approved change orders, invoices and cash collection — all in one workspace.</p><span class="hero-tag">✦ AI-assisted · Field-first · Built for US & Canadian contractors</span></div>',unsafe_allow_html=True)
st.sidebar.markdown(f"**{user['name']}**  \n{user['email']}")
if st.sidebar.button("Sign out"):st.session_state.user=None;st.rerun()
projects=read("SELECT * FROM projects WHERE company_id=:c ORDER BY name",{"c":company_id})
pages=["Project overview","AI Construction Copilot","Projects & contracts","Vendors & subcontractors","Task allocation","Materials & deliveries","Site snapshots & evidence","Change orders","Bills, invoices & payments","Inspections & approvals","Reports & export"]
page=st.sidebar.radio("WORKSPACE",pages)
if len(projects):
    pidx={f"{r['name']} · {r['customer']}":r for _,r in projects.iterrows()}
    label=st.sidebar.selectbox("Current project",list(pidx)); p=pidx[label]; pid=p["id"]; cur=p["currency"]
else:p=None;pid=None;cur="USD"
st.sidebar.caption("Project data stays linked by project ID.")
if page == "Project overview":
    st.markdown('<div class="cf-process"><div class="cf-step"><b>01</b>Plan & estimate</div><div class="cf-step"><b>02</b>Assign the work</div><div class="cf-step"><b>03</b>Capture the field</div><div class="cf-step"><b>04</b>Approve changes</div><div class="cf-step"><b>05</b>Invoice & collect</div><div class="cf-step"><b>06</b>Close & hand over</div></div>',unsafe_allow_html=True)
if page=="AI Construction Copilot":
    st.header("AI Construction Copilot")
    st.caption("Your project-aware AI workspace. Ask for estimates, scope reviews, schedule recovery, field reports, change-order narratives, procurement checks and cash-flow insights.")
    st.info("AI drafts are advisory. ContractorFlow never lets AI approve a change order, issue an invoice, certify work or record a payment without an authorised human action.")
    if not pid:
        st.info("Create or select a project to give the Copilot relevant project context.")
    else:
        tasks=read("SELECT name,trade,responsible,planned_start,planned_finish,budget,progress,status FROM tasks WHERE project_id=:p",{"p":pid})
        vendors=read("SELECT name,service,contract_amount,payment_terms,status FROM vendors WHERE project_id=:p",{"p":pid})
        materials=read("SELECT item,category,quantity,unit,unit_cost,received_qty,expected_date,status FROM materials WHERE project_id=:p",{"p":pid})
        bills=read("SELECT category,description,amount,currency,status FROM bills WHERE project_id=:p",{"p":pid})
        invoices=read("SELECT invoice_no,amount,currency,paid_amount,status,due_date FROM customer_invoices WHERE project_id=:p",{"p":pid})
        context={"project":{"name":p['name'],"customer":p['customer'],"country":p['country'],"state_province":p['region'],"city":p['city'],"type":p['project_type'],"currency":cur,"contract_value":str(p['contract_value']),"start":p['start_date'],"due":p['due_date']},"tasks":tasks.to_dict(orient="records"),"vendors":vendors.to_dict(orient="records"),"materials":materials.to_dict(orient="records"),"vendor_bills":bills.to_dict(orient="records"),"customer_invoices":invoices.to_dict(orient="records")}
        module=st.selectbox("What do you want help with?",["Project health and risk review","Estimate and scope gap review","Schedule and delay recovery plan","Change order draft","Daily site report draft","Materials and procurement review","Invoice and cash-flow review","Safety meeting / toolbox talk draft","Project closeout checklist","Ask about this project"])
        prompt=st.text_area("Describe what you need",height=120,placeholder="Example: Review the project and identify the five highest-priority risks for the next two weeks.")
        if st.button("Generate AI recommendation",type="primary",disabled=not prompt.strip()):
            with st.spinner("Groq is analysing the selected project..."):
                try:
                    answer,model=groq_generate(module,prompt,json.dumps(context,default=str,ensure_ascii=False))
                    write("INSERT INTO ai_activity(id,company_id,project_id,user_id,module,prompt,result,model) VALUES(:i,:c,:p,:u,:m,:q,:r,:model)",{"i":str(uuid.uuid4()),"c":company_id,"p":pid,"u":user['id'],"m":module,"q":prompt,"r":answer,"model":model})
                    st.session_state['last_cf_ai']={"module":module,"answer":answer,"model":model}
                except Exception as e: st.error(str(e))
        if st.session_state.get('last_cf_ai'):
            st.subheader("AI draft — review before use")
            st.caption(f"{st.session_state['last_cf_ai']['module']} · {st.session_state['last_cf_ai']['model']}")
            st.markdown(st.session_state['last_cf_ai']['answer'])
            st.warning("Verify all quantities, costs, dates, contract language, permits and safety instructions with responsible professionals. Nothing above has been applied to your records.")
        history=read("SELECT created_at,module,prompt,result FROM ai_activity WHERE company_id=:c AND project_id=:p ORDER BY created_at DESC LIMIT 10",{"c":company_id,"p":pid})
        if len(history):
            with st.expander("Recent AI activity"):
                st.dataframe(history[['created_at','module','prompt']],use_container_width=True,hide_index=True)
elif page=="Change orders":
    st.header("Change order register")
    if not pid: st.info("Create or select a project first.")
    else:
        with st.form("co_form"):
            title=st.text_input("Change order title *");desc=st.text_area("Scope change / description");reason=st.text_area("Reason and supporting instruction")
            a,b,c=st.columns(3);pricing=a.selectbox("Pricing method",["Lump sum","Time & materials"]);amount=b.number_input("Proposed amount",min_value=0.0);status=c.selectbox("Status",["Draft","Internal review","Submitted","Under review","Revision requested","Approved","Partially approved","Rejected","Disputed","Invoiced","Closed"])
            requester=st.text_input("Requested by")
            if st.form_submit_button("Save change order",type="primary"):
                if not title.strip(): st.error("A title is required.")
                else:
                    write("INSERT INTO change_orders(id,company_id,project_id,title,description,reason,requested_by,status,pricing_type,amount,currency) VALUES(:i,:c,:p,:t,:d,:r,:w,:s,:pt,:a,:cur)",{"i":str(uuid.uuid4()),"c":company_id,"p":pid,"t":title,"d":desc,"r":reason,"w":requester,"s":status,"pt":pricing,"a":amount,"cur":cur});st.success("Change order saved. Customer approval is still required before billing or work proceeds.")
        cos=read("SELECT title,description,reason,requested_by,status,pricing_type,amount,currency,created_at FROM change_orders WHERE company_id=:c AND project_id=:p ORDER BY created_at DESC",{"c":company_id,"p":pid})
        st.dataframe(cos,use_container_width=True,hide_index=True)
elif page=="Projects & contracts":
    st.header("Create a project")
    with st.form("project"):
        a,b=st.columns(2);name=a.text_input("Project name *");customer=b.text_input("Customer / project owner *")
        c,d,e=st.columns(3);country=c.selectbox("Country",["United States","Canada"]);region=d.text_input("State / Province");city=e.text_input("City")
        address=st.text_input("Site address");f,g,h=st.columns(3);currency=f.selectbox("Currency",["USD","CAD"]);value=g.number_input("Contract value",min_value=0.0);kind=h.selectbox("Project type",["Residential","Commercial","Industrial","Roads & highways","Civil works","Renovation","Utilities","Energy","Government / public works","Other"])
        i,j=st.columns(2);start=i.date_input("Planned start",date.today());due=j.date_input("Target completion",date.today())
        if st.form_submit_button("Create project",type="primary"):
            if not name or not customer:st.error("Project name and customer are required.")
            else:
                write("INSERT INTO projects(id,company_id,name,customer,country,region,city,address,currency,contract_value,project_type,start_date,due_date) VALUES(:i,:co,:n,:cu,:c,:r,:ci,:a,:cur,:v,:k,:s,:d)",
                {"i":str(uuid.uuid4()),"co":company_id,"n":name,"cu":customer,"c":country,"r":region,"ci":city,"a":address,"cur":currency,"v":value,"k":kind,"s":str(start),"d":str(due)})
                st.success("Project created. Select it in the sidebar.")
    st.dataframe(projects,use_container_width=True,hide_index=True)
elif page=="Project overview":
    st.header("Project command centre")
    if not p:st.info("Start by creating a project.")
    else:
        st.caption(f"{p['customer']} · {p['city'] or ''}, {p['region'] or ''}, {p['country']} · {p['project_type']}")
        tasks=read("SELECT * FROM tasks WHERE project_id=:p",{"p":pid}); bills=read("SELECT * FROM bills WHERE project_id=:p AND status!='Void'",{"p":pid})
        invoices=read("SELECT * FROM customer_invoices WHERE project_id=:p AND status!='Void'",{"p":pid})
        mats=read("SELECT * FROM materials WHERE project_id=:p",{"p":pid}); ev=read("SELECT * FROM evidence WHERE project_id=:p",{"p":pid})
        done=int((tasks.status=="Completed").sum()) if len(tasks) else 0
        avg=float(tasks.progress.mean()) if len(tasks) else 0
        cost=float(bills.amount.sum()) if len(bills) else 0; invoiced=float(invoices.amount.sum()) if len(invoices) else 0; collected=float(invoices.paid_amount.sum()) if len(invoices) else 0
        a,b,c,d,e=st.columns(5);a.metric("Overall task progress",f"{avg:.0f}%");b.metric("Tasks completed",f"{done}/{len(tasks)}");c.metric("Recorded costs",money(cost,cur));d.metric("Customer invoiced",money(invoiced,cur));e.metric("Cash collected",money(collected,cur))
        st.progress(int(avg))
        left,right=st.columns([1.25,1])
        with left:
            st.subheader("Construction progress")
            if len(tasks):
                fig=px.bar(tasks.sort_values("progress"),x="progress",y="name",orientation="h",color="status",range_x=[0,100],labels={"progress":"Complete (%)","name":"Work package"})
                st.plotly_chart(fig,use_container_width=True)
            else:st.info("Add work packages in Task allocation.")
        with right:
            st.subheader("Project cost picture")
            chart=pd.DataFrame({"Category":["Vendor bills","Customer invoices","Cash collected"],"Amount":[cost,invoiced,collected]})
            st.plotly_chart(px.bar(chart,x="Category",y="Amount"),use_container_width=True)
        # Operational intelligence: work mix, procurement and receivables at a glance.
        st.markdown('<div class="cf-section"><h3>Operational pulse</h3><small>Live from this project register</small></div>',unsafe_allow_html=True)
        pulse_a,pulse_b,pulse_c=st.columns(3)
        with pulse_a:
            st.caption("WORK PACKAGE STATUS")
            if len(tasks):
                status_counts=tasks.groupby("status").size().reset_index(name="count")
                st.plotly_chart(px.pie(status_counts,names="status",values="count",hole=.68),use_container_width=True, config={"displayModeBar":False})
            else: st.info("No tasks recorded yet.")
        with pulse_b:
            st.caption("MATERIAL RECEIPT")
            if len(mats):
                ordered=float((mats.quantity.fillna(0)).sum());received=float((mats.received_qty.fillna(0)).sum())
                remaining=max(ordered-received,0)
                st.plotly_chart(px.pie(pd.DataFrame({"Status":["Received","Outstanding"],"Quantity":[min(received,ordered),remaining]}),names="Status",values="Quantity",hole=.68),use_container_width=True,config={"displayModeBar":False})
                st.caption(f"{received:,.1f} received of {ordered:,.1f} ordered")
            else: st.info("No material orders recorded yet.")
        with pulse_c:
            st.caption("CUSTOMER RECEIVABLES")
            outstanding=max(invoiced-collected,0)
            st.plotly_chart(px.bar(pd.DataFrame({"Position":["Collected","Outstanding"],"Amount":[collected,outstanding]}),x="Position",y="Amount"),use_container_width=True,config={"displayModeBar":False})
            st.caption(f"Outstanding balance: {money(outstanding,cur)}")
        st.subheader("Latest site snapshots")
        if len(ev):
            latest=ev.tail(4)
            cols=st.columns(4)
            for col,(_,r) in zip(cols,latest.iterrows()):
                fp=ROOT/str(r["file_path"])
                with col:
                    if fp.exists() and fp.suffix.lower() in [".jpg",".jpeg",".png",".webp"]:st.image(str(fp),use_container_width=True)
                    st.caption(f"{r['captured_at'][:10]} · {r['review_status']}")
                    st.write(r["description"] or "Site update")
        else:st.info("No site snapshots uploaded yet.")
        st.subheader("Project task register")
        if len(tasks):st.dataframe(tasks[["name","trade","responsible","planned_start","planned_finish","progress","status","budget"]],use_container_width=True,hide_index=True)
elif page=="Vendors & subcontractors":
    st.header("Subcontractors and suppliers")
    if not pid:st.info("Create a project first.")
    else:
        with st.form("vendor"):
            a,b=st.columns(2);name=a.text_input("Vendor / subcontractor name *");service=b.text_input("Trade / service")
            c,d=st.columns(2);contact=c.text_input("Phone");email=d.text_input("Email")
            e,f,g=st.columns(3);amount=e.number_input("Agreed amount",min_value=0.0);terms=f.selectbox("Payment terms",["Net 15","Net 30","On delivery","After completion","50% advance / 50% completion","Progress payments","Custom"]);status=g.selectbox("Status",["Active","Invited","On hold","Complete"])
            h,i=st.columns(2);sd=h.date_input("Start",date.today());fd=i.date_input("Target finish",date.today());notes=st.text_area("Scope / notes")
            if st.form_submit_button("Add vendor",type="primary"):
                if name:write("INSERT INTO vendors(id,project_id,name,service,contact,email,contract_amount,currency,payment_terms,start_date,due_date,status,notes) VALUES(:i,:p,:n,:s,:c,:e,:a,:cur,:t,:sd,:fd,:st,:no)",
                {"i":str(uuid.uuid4()),"p":pid,"n":name,"s":service,"c":contact,"e":email,"a":amount,"cur":cur,"t":terms,"sd":str(sd),"fd":str(fd),"st":status,"no":notes});st.success("Vendor saved.")
        st.dataframe(read("SELECT name,service,contact,email,contract_amount,currency,payment_terms,start_date,due_date,status FROM vendors WHERE project_id=:p",{"p":pid}),use_container_width=True,hide_index=True)
elif page=="Task allocation":
    st.header("Work breakdown and responsibility")
    if not pid:st.info("Create a project first.")
    else:
        vs=read("SELECT id,name,service FROM vendors WHERE project_id=:p",{"p":pid});opts={"Unassigned":None}
        for _,v in vs.iterrows():opts[f"{v['name']} · {v['service'] or 'Vendor'}"]=v["id"]
        with st.form("task"):
            name=st.text_input("Task / work package *");a,b=st.columns(2);trade=a.text_input("Trade / phase");vendor=b.selectbox("Assigned subcontractor",list(opts))
            c,d=st.columns(2);responsible=c.text_input("Responsible person");budget=d.number_input("Task budget",min_value=0.0)
            e,f=st.columns(2);start=e.date_input("Planned start",date.today(),key="taskstart");finish=f.date_input("Planned finish",date.today(),key="taskfinish")
            status=st.selectbox("Status",["Not started","In progress","Blocked","Awaiting inspection","Completed"]);progress=st.slider("Progress",0,100,0);notes=st.text_area("Scope / acceptance criteria")
            if st.form_submit_button("Allocate work package",type="primary"):
                if name:write("INSERT INTO tasks(id,project_id,name,trade,vendor_id,responsible,planned_start,planned_finish,budget,progress,status,notes) VALUES(:i,:p,:n,:t,:v,:r,:s,:f,:b,:pr,:st,:no)",
                {"i":str(uuid.uuid4()),"p":pid,"n":name,"t":trade,"v":opts[vendor],"r":responsible,"s":str(start),"f":str(finish),"b":budget,"pr":progress,"st":status,"no":notes});st.success("Task allocated.")
        tasks=read("SELECT t.*,v.name vendor FROM tasks t LEFT JOIN vendors v ON v.id=t.vendor_id WHERE t.project_id=:p",{"p":pid})
        if len(tasks):
            st.subheader("Update status and progress")
            mp={f"{r['name']} · {r['status']}":r["id"] for _,r in tasks.iterrows()};choice=st.selectbox("Select work package",list(mp));tid=mp[choice]
            with st.form("update_task"):
                a,b=st.columns(2);pr=a.slider("New completion %",0,100,int(tasks[tasks.id==tid].iloc[0]["progress"]));state=b.selectbox("New status",["Not started","In progress","Blocked","Awaiting inspection","Completed"])
                who=st.text_input("Updated by");note=st.text_area("Update note")
                if st.form_submit_button("Save progress"):
                    write("UPDATE tasks SET progress=:pr,status=:s,actual_finish=CASE WHEN :s='Completed' THEN :d ELSE actual_finish END WHERE id=:i",{"pr":pr,"s":state,"d":str(date.today()),"i":tid})
                    write("INSERT INTO progress_updates(id,project_id,task_id,update_date,description,percent_complete,author) VALUES(:i,:p,:t,:d,:n,:pr,:a)",{"i":str(uuid.uuid4()),"p":pid,"t":tid,"d":str(date.today()),"n":note,"pr":pr,"a":who});st.success("Progress saved.")
            st.dataframe(tasks[["name","trade","vendor","responsible","planned_start","planned_finish","budget","progress","status"]],use_container_width=True,hide_index=True)
elif page=="Materials & deliveries":
    st.header("Procurement and site deliveries")
    if not pid:st.info("Create a project first.")
    else:
        vs=read("SELECT id,name FROM vendors WHERE project_id=:p",{"p":pid});opts={"No supplier":None}
        for _,v in vs.iterrows():opts[v["name"]]=v["id"]
        with st.form("material"):
            item=st.text_input("Material / equipment *");cat=st.text_input("Category");a,b,c=st.columns(3);supplier=a.selectbox("Supplier",list(opts));qty=b.number_input("Ordered quantity",min_value=0.0);unit=c.text_input("Unit (ea, ft, yd³, ton)")
            d,e,f=st.columns(3);uc=d.number_input("Unit cost",min_value=0.0);od=e.date_input("Order date",date.today());ed=f.date_input("Expected delivery",date.today())
            if st.form_submit_button("Create purchase / delivery record",type="primary"):
                if item:write("INSERT INTO materials(id,project_id,item,category,supplier_id,quantity,unit,unit_cost,ordered_date,expected_date,status) VALUES(:i,:p,:it,:c,:s,:q,:u,:uc,:od,:ed,'Ordered')",{"i":str(uuid.uuid4()),"p":pid,"it":item,"c":cat,"s":opts[supplier],"q":qty,"u":unit,"uc":uc,"od":str(od),"ed":str(ed)});st.success("Material record created.")
        mats=read("SELECT * FROM materials WHERE project_id=:p",{"p":pid})
        if len(mats):
            mp={f"{r['item']} · {r['received_qty']}/{r['quantity']} {r['unit'] or ''}":r["id"] for _,r in mats.iterrows()};choice=st.selectbox("Record received delivery",list(mp))
            with st.form("receive"):
                received=st.number_input("Quantity received now",min_value=0.0);dd=st.date_input("Delivery date",date.today());state=st.selectbox("Delivery condition",["Accepted","Partial","Damaged / rejected","Short delivery"]);note=st.text_area("Packing slip / delivery note")
                if st.form_submit_button("Save delivery"):
                    r=mats[mats.id==mp[choice]].iloc[0];total=float(r["received_qty"])+received;stat="Received" if total>=float(r["quantity"]) else "Partially received"
                    if state!="Accepted":stat=state
                    write("UPDATE materials SET received_qty=:q,received_date=:d,status=:s,notes=:n WHERE id=:i",{"q":total,"d":str(dd),"s":stat,"n":note,"i":mp[choice]});st.success("Delivery updated.")
        st.dataframe(read("SELECT m.item,m.category,v.name supplier,m.quantity,m.unit,m.unit_cost,m.received_qty,m.expected_date,m.received_date,m.status FROM materials m LEFT JOIN vendors v ON v.id=m.supplier_id WHERE m.project_id=:p",{"p":pid}),use_container_width=True,hide_index=True)
elif page=="Site snapshots & evidence":
    st.header("Daily site snapshots")
    if not pid:st.info("Create a project first.")
    else:
        tasks=read("SELECT id,name FROM tasks WHERE project_id=:p",{"p":pid});opts={"General site update":None}
        for _,r in tasks.iterrows():opts[r["name"]]=r["id"]
        with st.form("snapshot"):
            task=st.selectbox("Related task",list(opts));author=st.text_input("Captured by");desc=st.text_area("Describe what changed on site");claimed=st.slider("Reported task completion %",0,100,0)
            files=st.file_uploader("Add photos or short videos",type=["jpg","jpeg","png","webp","mp4","mov"],accept_multiple_files=True)
            if st.form_submit_button("Upload site snapshot",type="primary"):
                if not files:st.error("Add at least one image or video.")
                else:
                    for f in files:write("INSERT INTO evidence(id,project_id,task_id,captured_by,captured_at,description,file_path,claimed_progress) VALUES(:i,:p,:t,:a,:d,:de,:fp,:pr)",{"i":str(uuid.uuid4()),"p":pid,"t":opts[task],"a":author,"d":datetime.utcnow().isoformat(),"de":desc,"fp":savefile(f,"site"),"pr":claimed})
                    st.success("Snapshot saved for supervisor review.")
        ev=read("SELECT * FROM evidence WHERE project_id=:p ORDER BY captured_at DESC",{"p":pid})
        for _,r in ev.iterrows():
            with st.expander(f"{r['captured_at'][:16]} · {r['review_status']} · {r['description'] or 'Site photo'}"):
                fp=ROOT/str(r["file_path"])
                if fp.exists() and fp.suffix.lower() in [".jpg",".jpeg",".png",".webp"]:st.image(str(fp),use_container_width=True)
                else:st.caption(f"Attachment: {fp.name}")
                a,b=st.columns(2);reviewer=a.text_input("Reviewed by",key="rv"+r["id"]);decision=b.selectbox("Review",["Pending","Accepted","Needs rework","Rejected"],key="dc"+r["id"]);note=st.text_area("Review comment",r["review_notes"] or "",key="rn"+r["id"])
                if st.button("Save evidence review",key="sv"+r["id"]):
                    write("UPDATE evidence SET reviewer=:r,review_status=:s,review_notes=:n WHERE id=:i",{"r":reviewer,"s":decision,"n":note,"i":r["id"]});st.success("Review saved.")
elif page=="Bills, invoices & payments":
    st.header("Invoices, bills and cash tracking")
    if not pid:st.info("Create a project first.")
    else:
        vs=read("SELECT id,name FROM vendors WHERE project_id=:p",{"p":pid});opts={"Other / direct cost":None}
        for _,r in vs.iterrows():opts[r["name"]]=r["id"]
        t1,t2=st.tabs(["Vendor bill / project expense","Customer invoice / collection"])
        with t1:
            with st.form("bill"):
                a,b=st.columns(2);vendor=a.selectbox("Vendor",list(opts));category=b.selectbox("Cost type",["Materials","Labor","Subcontractor","Equipment","Transport","Permits & fees","Other"])
                desc=st.text_input("Description");c,d,e=st.columns(3);amount=c.number_input("Bill amount",min_value=0.0);no=d.text_input("Invoice number");dt=e.date_input("Invoice date",date.today())
                file=st.file_uploader("Attach original invoice (PDF, photo, spreadsheet)",type=["pdf","png","jpg","jpeg","xlsx","xls","csv"])
                state=st.selectbox("Payment status",["Unpaid","Part-paid","Paid","Disputed","Void"])
                if st.form_submit_button("Save vendor bill",type="primary"):
                    write("INSERT INTO bills(id,project_id,vendor_id,category,description,amount,currency,invoice_no,invoice_date,status,file_path) VALUES(:i,:p,:v,:c,:d,:a,:cur,:n,:dt,:s,:f)",{"i":str(uuid.uuid4()),"p":pid,"v":opts[vendor],"c":category,"d":desc,"a":amount,"cur":cur,"n":no,"dt":str(dt),"s":state,"f":savefile(file,"bill")});st.success("Bill saved. Human approval/payment review is still required.")
        with t2:
            with st.form("custinv"):
                party=st.text_input("Customer");no=st.text_input("Invoice number");kind=st.selectbox("Invoice type",["Progress billing","Milestone","Final","Other"]);a,b,c=st.columns(3);amount=a.number_input("Invoice amount",min_value=0.0);paid=b.number_input("Amount received",min_value=0.0);state=c.selectbox("Status",["Draft","Issued","Submitted","Accepted","Disputed","Part-paid","Paid","Void"])
                d,e=st.columns(2);issue=d.date_input("Issue date",date.today());due=e.date_input("Due date",date.today());file=st.file_uploader("Attach invoice / receipt",type=["pdf","png","jpg","jpeg"],key="customerfile")
                if st.form_submit_button("Save customer invoice"):
                    write("INSERT INTO customer_invoices(id,project_id,party,invoice_no,invoice_type,amount,currency,issue_date,due_date,paid_amount,status,file_path) VALUES(:i,:p,:pa,:n,:k,:a,:cur,:is,:du,:pd,:s,:f)",{"i":str(uuid.uuid4()),"p":pid,"pa":party,"n":no,"k":kind,"a":amount,"cur":cur,"is":str(issue),"du":str(due),"pd":paid,"s":state,"f":savefile(file,"customer")});st.success("Invoice saved.")
        bills=read("SELECT category,description,amount,currency,invoice_no,invoice_date,status FROM bills WHERE project_id=:p",{"p":pid});invs=read("SELECT party,invoice_no,invoice_type,amount,currency,issue_date,due_date,paid_amount,status FROM customer_invoices WHERE project_id=:p",{"p":pid})
        a,b,c=st.columns(3);a.metric("Vendor bills",money(bills.amount.sum() if len(bills) else 0,cur));b.metric("Customer invoiced",money(invs.amount.sum() if len(invs) else 0,cur));c.metric("Cash collected",money(invs.paid_amount.sum() if len(invs) else 0,cur))
        st.subheader("Vendor bills");st.dataframe(bills,use_container_width=True,hide_index=True);st.subheader("Customer invoices");st.dataframe(invs,use_container_width=True,hide_index=True)
elif page=="Inspections & approvals":
    st.header("Permits, inspections and approvals")
    if not pid:st.info("Create a project first.")
    else:
        tasks=read("SELECT id,name FROM tasks WHERE project_id=:p",{"p":pid});opts={"Project-wide":None}
        for _,r in tasks.iterrows():opts[r["name"]]=r["id"]
        with st.form("approval"):
            kind=st.selectbox("Record type",["Building permit","Rough-in inspection","Foundation inspection","Framing inspection","Electrical inspection","Plumbing inspection","Mechanical / HVAC inspection","Final inspection","Customer approval","Change order","Other"]);ref=st.text_input("Permit / inspection / approval reference");task=st.selectbox("Related task",list(opts));status=st.selectbox("Status",["Pending","Scheduled","Passed","Failed","Approved","Rejected","Reinspection required"]);who=st.text_input("Requested / recorded by");decision=st.text_input("Inspector / decision maker");notes=st.text_area("Notes / conditions")
            if st.form_submit_button("Save record"):
                write("INSERT INTO approvals(id,project_id,task_id,kind,reference,status,requested_by,decision_by,request_date,notes) VALUES(:i,:p,:t,:k,:r,:s,:w,:d,:dt,:n)",{"i":str(uuid.uuid4()),"p":pid,"t":opts[task],"k":kind,"r":ref,"s":status,"w":who,"d":decision,"dt":str(date.today()),"n":notes});st.success("Record saved.")
        st.dataframe(read("SELECT kind,reference,status,requested_by,decision_by,request_date,notes FROM approvals WHERE project_id=:p",{"p":pid}),use_container_width=True,hide_index=True)
elif page=="Reports & export":
    st.header("Project reporting")
    if not pid:st.info("Create a project first.")
    else:
        for table in ["tasks","vendors","materials","bills","customer_invoices","evidence","approvals","progress_updates"]:
            df=read(f"SELECT * FROM {table} WHERE project_id=:p",{"p":pid})
            st.subheader(table.replace("_"," ").title())
            if len(df):
                st.dataframe(df,use_container_width=True,hide_index=True)
                st.download_button(f"Download {table}.csv",df.to_csv(index=False).encode(),f"{table}_{pid[:8]}.csv","text/csv")
            else:st.caption("No records.")
st.sidebar.divider()
st.sidebar.caption("ContractorFlow • US & Canada-ready foundations. Configure local tax, lien, permit and safety rules before commercial use.")
