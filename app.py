import streamlit as st
import pandas as pd
import os
import re
from datetime import datetime

# ─────────────────────────────────────────────
#  PAGE CONFIG
# ─────────────────────────────────────────────
st.set_page_config(
    page_title="AI Medical Receptionist",
    page_icon="🏥",
    layout="centered",
    initial_sidebar_state="collapsed",
)

DATA_DIR = os.path.join(os.path.dirname(__file__), "data")
TODAY = datetime.now().strftime("%A")
DATE  = datetime.now().strftime("%d %B %Y")
NOW   = datetime.now().strftime("%I:%M %p")

# ─────────────────────────────────────────────
#  LOAD DATA  (small tables fully, big tables kept lazy/indexed)
# ─────────────────────────────────────────────
@st.cache_data
def load_csv(name, dtype=None):
    path = os.path.join(DATA_DIR, name)
    if os.path.exists(path):
        try:
            return pd.read_csv(path, dtype=dtype, low_memory=False)
        except Exception:
            return pd.DataFrame()
    return pd.DataFrame()

# Small reference tables — load fully, cheap
department_df   = load_csv("department.csv")
ward_df         = load_csv("ward.csv")
disease_df      = load_csv("disease.csv")
diagnostic_df   = load_csv("diagnostic_test.csv")
insurance_df    = load_csv("insurance_provider.csv")
drug_manuf_df   = load_csv("drug_manufacturer.csv")
employee_df     = load_csv("employee.csv")
doctor_df       = load_csv("doctor.csv")
drug_df         = load_csv("drug.csv")
drug_inv_df     = load_csv("drug_inventory.csv")
bed_df          = load_csv("bed.csv")

# Big tables — loaded but only narrow columns used, indexed for fast lookup
patient_df          = load_csv("patient.csv")
admission_df         = load_csv("admission.csv")
billing_df           = load_csv("billing.csv")
billing_detail_df    = load_csv("billing_detail.csv")
patient_diagnostic_df= load_csv("patient_diagnostic.csv")
patient_insurance_df = load_csv("patient_insurance.csv")

# Pre-index big tables by ID for O(1) style lookups
@st.cache_resource
def build_indexes():
    idx = {}
    if not patient_df.empty:
        idx['patient'] = patient_df.set_index('patient_id', drop=False)
    if not admission_df.empty:
        idx['admission_by_patient'] = admission_df.groupby('patient_id')
    return idx

INDEXES = build_indexes()

# Merge doctor + employee once (small tables) for name lookups
DOCTOR_FULL = pd.DataFrame()
if not doctor_df.empty and not employee_df.empty:
    DOCTOR_FULL = doctor_df.merge(employee_df, on="employee_id", how="left")
    if not department_df.empty:
        DOCTOR_FULL = DOCTOR_FULL.merge(department_df, on="department_id", how="left")

WARD_FULL = pd.DataFrame()
if not ward_df.empty and not department_df.empty:
    WARD_FULL = ward_df.merge(department_df, on="department_id", how="left", suffixes=("_ward","_dept"))

# ─────────────────────────────────────────────
#  CSS — pure chat focus, full screen, 3D glass
# ─────────────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Orbitron:wght@400;700;900&family=Inter:wght@300;400;500;600&display=swap');

:root{
  --acc:#00d4ff; --acc2:#7b2fff; --acc3:#ff6b35;
  --green:#00ff88; --red:#ff4757; --yellow:#ffd32a;
  --txt:#e8f4fd; --muted:#8ab4c9;
  --border:rgba(0,212,255,0.22);
  --glow:0 0 22px rgba(0,212,255,0.35);
}

.stApp{
  background:radial-gradient(ellipse at 20% 10%,#06103a 0%,#030d1f 55%,#050810 100%);
  color:var(--txt); font-family:'Inter',sans-serif;
}
.block-container{padding-top:1rem !important; max-width:880px;}
#MainMenu,footer,.stDeployButton,header{display:none!important;}

::-webkit-scrollbar{width:5px;}
::-webkit-scrollbar-track{background:#03071e;}
::-webkit-scrollbar-thumb{background:var(--acc);border-radius:4px;}

/* HERO */
.hero{
  background:linear-gradient(135deg,rgba(0,60,120,.85),rgba(30,0,80,.85));
  border:1px solid var(--border); border-radius:20px; padding:1.4rem 1.8rem;
  text-align:center; position:relative; overflow:hidden;
  box-shadow:0 8px 40px rgba(0,212,255,.18), inset 0 1px 0 rgba(255,255,255,.06);
  margin-bottom:1rem; transform:perspective(900px) rotateX(1deg);
}
.hero::before{
  content:''; position:absolute; top:-60%; left:-30%; width:160%; height:220%;
  background:conic-gradient(from 180deg at 50% 50%, transparent 60%, rgba(0,212,255,.06) 70%, transparent 80%);
  animation:rotateBg 18s linear infinite;
}
@keyframes rotateBg{to{transform:rotate(360deg);}}
.hero-title{
  font-family:'Orbitron',monospace; font-size:1.7rem; font-weight:900;
  background:linear-gradient(90deg,#00d4ff,#7b2fff,#00ff88);
  -webkit-background-clip:text; -webkit-text-fill-color:transparent;
  letter-spacing:2px; position:relative; z-index:1;
}
.hero-sub{color:var(--muted); font-size:.85rem; margin-top:.25rem; position:relative; z-index:1;}
.hero-badge{
  display:inline-block; background:rgba(0,212,255,.1); border:1px solid rgba(0,212,255,.4);
  border-radius:50px; padding:.18rem .85rem; font-size:.68rem; color:var(--acc);
  font-family:'Orbitron',monospace; letter-spacing:1px; margin-top:.4rem; position:relative; z-index:1;
}
.pulse{display:inline-block;width:7px;height:7px;background:var(--green);border-radius:50%;
  box-shadow:0 0 0 0 rgba(0,255,136,.6); animation:pulse 1.5s infinite; margin-right:5px; vertical-align:middle;}
@keyframes pulse{0%{box-shadow:0 0 0 0 rgba(0,255,136,.6)}70%{box-shadow:0 0 0 8px rgba(0,255,136,0)}100%{box-shadow:0 0 0 0 rgba(0,255,136,0)}}

/* CHAT CONTAINER */
.chat-shell{
  background:rgba(6,28,61,0.55); border:1px solid var(--border); border-radius:20px;
  padding:1.2rem; backdrop-filter:blur(14px); box-shadow:0 4px 40px rgba(0,212,255,.08), inset 0 1px 0 rgba(255,255,255,.04);
  min-height:480px;
}
.chat-wrap{max-height:60vh; overflow-y:auto; display:flex; flex-direction:column; gap:.7rem; padding:.3rem .2rem;}

.bubble-user{
  align-self:flex-end; background:linear-gradient(135deg,#1a3a6e,#0d2b58);
  border:1px solid rgba(0,212,255,.3); border-radius:18px 18px 4px 18px;
  padding:.7rem 1rem; max-width:80%; font-size:.89rem; color:#e0f2fe;
  box-shadow:0 4px 18px rgba(0,212,255,.1); animation:sR .3s ease;
}
@keyframes sR{from{opacity:0;transform:translateX(20px)}to{opacity:1;transform:translateX(0)}}
.bubble-bot{
  align-self:flex-start;
  background:linear-gradient(135deg,rgba(123,47,255,.14),rgba(0,212,255,.09));
  border:1px solid rgba(123,47,255,.28); border-radius:18px 18px 18px 4px;
  padding:.85rem 1.1rem; max-width:88%; font-size:.89rem; color:var(--txt);
  box-shadow:0 4px 18px rgba(123,47,255,.09); line-height:1.65; animation:sL .3s ease;
}
@keyframes sL{from{opacity:0;transform:translateX(-20px)}to{opacity:1;transform:translateX(0)}}

/* TABLE inside bot bubble */
.mini-tbl{width:100%; border-collapse:collapse; font-size:.78rem; margin-top:.4rem;}
.mini-tbl th{background:rgba(0,212,255,.12); color:var(--acc); font-family:'Orbitron',monospace;
  font-size:.62rem; letter-spacing:.5px; padding:.35rem .5rem; text-align:left; border-bottom:1px solid var(--border);}
.mini-tbl td{padding:.32rem .5rem; border-bottom:1px solid rgba(255,255,255,.05); color:var(--txt);}

.badge{display:inline-block;border-radius:50px;padding:.1rem .5rem;font-size:.65rem;font-weight:600;}
.b-done{background:rgba(0,255,136,.13);color:var(--green);border:1px solid rgba(0,255,136,.28);}
.b-paid{background:rgba(0,255,136,.13);color:var(--green);border:1px solid rgba(0,255,136,.28);}
.b-pending{background:rgba(255,211,42,.13);color:var(--yellow);border:1px solid rgba(255,211,42,.28);}
.b-occupied{background:rgba(255,71,87,.13);color:var(--red);border:1px solid rgba(255,71,87,.28);}
.b-available{background:rgba(0,255,136,.13);color:var(--green);border:1px solid rgba(0,255,136,.28);}
.b-active{background:rgba(0,212,255,.1);color:var(--acc);border:1px solid rgba(0,212,255,.22);}
.b-discharged{background:rgba(150,150,150,.13);color:#aaa;border:1px solid rgba(150,150,150,.28);}

/* INPUT */
.stTextInput>div>div>input{
  background:rgba(6,28,61,.9)!important; border:1px solid var(--border)!important;
  border-radius:14px!important; color:var(--txt)!important; font-family:'Inter',sans-serif!important;
  padding:.65rem 1rem!important;
}
.stTextInput>div>div>input:focus{border-color:var(--acc)!important; box-shadow:0 0 0 2px rgba(0,212,255,.2)!important;}

.stButton>button{
  background:linear-gradient(135deg,#003c78,#1a0050)!important; color:var(--acc)!important;
  border:1px solid var(--border)!important; border-radius:12px!important;
  font-family:'Orbitron',monospace!important; font-size:.7rem!important;
  letter-spacing:1px!important; transition:.2s!important; width:100%;
}
.stButton>button:hover{background:linear-gradient(135deg,#0050aa,#320080)!important; box-shadow:var(--glow)!important; transform:translateY(-2px)!important;}

/* PILLS */
.pill-row{display:flex; flex-wrap:wrap; gap:.4rem; margin-top:.7rem;}
.pill-label{font-size:.72rem; color:var(--muted); margin-bottom:.3rem;}

.footer-note{text-align:center; padding:1rem 0 .3rem; color:#4a6080; font-size:.7rem;}
</style>
""", unsafe_allow_html=True)

# ─────────────────────────────────────────────
#  HELPERS
# ─────────────────────────────────────────────
def bold(text):
    return re.sub(r'\*\*(.*?)\*\*', r'<b>\1</b>', text)

def df_to_html_table(df, cols=None, limit=10):
    if df.empty:
        return ""
    if cols:
        df = df[[c for c in cols if c in df.columns]]
    df = df.head(limit)
    html = "<table class='mini-tbl'><tr>"
    for c in df.columns:
        html += f"<th>{c.replace('_',' ').title()}</th>"
    html += "</tr>"
    for _, row in df.iterrows():
        html += "<tr>"
        for v in row:
            html += f"<td>{v}</td>"
        html += "</tr>"
    html += "</table>"
    return html

def find_patient_by_id(pid):
    pid = pid.upper().strip()
    if patient_df.empty:
        return None
    match = patient_df[patient_df['patient_id'].astype(str) == pid.replace("P","").lstrip("0") or patient_df['patient_id'].astype(str)==pid]
    return match

def extract_id(text, prefix_pattern):
    m = re.search(prefix_pattern, text.upper())
    return m.group(0) if m else None

# ─────────────────────────────────────────────
#  AI BRAIN — rule based NLU over relational CSVs
# ─────────────────────────────────────────────
def get_response(q: str) -> str:
    ql = q.lower().strip()
    qn = re.sub(r'[^\w\s]', ' ', ql)

    # ── Greeting ──
    if any(w in ql for w in ["hello","hi ","hey","namaste","hii","good morning","good evening","good afternoon","helo"]) or ql in ["hi","hey"]:
        n_pat = len(patient_df)
        n_doc = len(doctor_df)
        n_adm = len(admission_df)
        n_bed = len(bed_df)
        return (f"🙏 **Namaste! Welcome to CityMed Hospital.**\n\n"
                f"I'm your **AI Medical Receptionist** — 24×7 available.\n\n"
                f"📅 {DATE} | 🕐 {NOW}\n\n"
                f"📊 Database: **{n_pat:,}** patients · **{n_doc}** doctors · **{n_adm:,}** admissions · **{n_bed}** beds\n\n"
                "**Ask me things like:**\n"
                "• `Patient 1023 details`\n"
                "• `Admission 45 status`\n"
                "• `Bed availability`\n"
                "• `Orthopedics doctors`\n"
                "• `Department list`\n"
                "• `Drug stock for Earum`\n"
                "• `Bill for admission 10`\n"
                "• `Insurance providers`\n\n"
                "Type your question below! 😊")

    # ── Specific Patient by ID ──
    m = re.search(r'\bpatient\s*(?:id)?\s*[:#]?\s*(\d+)\b', ql) or re.search(r'\bp\s*[-]?(\d{1,6})\b', ql)
    if m and ("patient" in ql or re.match(r'^p\d', ql.replace(" ",""))):
        pid = int(m.group(1))
        if not patient_df.empty:
            row = patient_df[patient_df['patient_id'].astype(int) == pid]
            if not row.empty:
                r = row.iloc[0]
                age = datetime.now().year - int(str(r['date_of_birth'])[:4])
                resp = (f"🧑‍⚕️ **Patient #{pid}**\n\n"
                        f"  ⚧️ Gender: {r['gender']}\n"
                        f"  🎂 DOB: {r['date_of_birth']} (Age ~{age})\n"
                        f"  🩸 Blood Group: {r['blood_group']}\n"
                        f"  🏙️ City: {r['city']}\n"
                        f"  📞 Contact: {r['contact_number']}\n")
                # admissions for this patient
                if not admission_df.empty:
                    adms = admission_df[admission_df['patient_id'] == pid]
                    if not adms.empty:
                        resp += f"\n📋 **Admissions ({len(adms)}):**"
                        resp += df_to_html_table(adms, ['admission_id','admission_date','discharge_date','admission_type','admission_status'], limit=5)
                return resp
            else:
                return f"❌ No patient found with ID **{pid}**. Total patients in system: {len(patient_df):,} (IDs range 1 to {patient_df['patient_id'].max()})."

    # ── Admission lookup ──
    m = re.search(r'\badmission\s*(?:id)?\s*[:#]?\s*(\d+)\b', ql)
    if m:
        aid = int(m.group(1))
        if not admission_df.empty:
            row = admission_df[admission_df['admission_id'] == aid]
            if not row.empty:
                r = row.iloc[0]
                dept_name = ""
                ward_name = ""
                disease_name = ""
                if not department_df.empty:
                    d = department_df[department_df['department_id']==r['department_id']]
                    if not d.empty: dept_name = d.iloc[0]['department_name']
                if not ward_df.empty:
                    w = ward_df[ward_df['ward_id']==r['ward_id']]
                    if not w.empty: ward_name = w.iloc[0]['ward_name']
                if not disease_df.empty:
                    dis = disease_df[disease_df['disease_id']==r['disease_id']]
                    if not dis.empty: disease_name = dis.iloc[0]['disease_name']
                resp = (f"📋 **Admission #{aid}**\n\n"
                        f"  🧑‍⚕️ Patient ID: {r['patient_id']}\n"
                        f"  📅 Admitted: {r['admission_date']}\n"
                        f"  🚪 Discharged: {r['discharge_date']}\n"
                        f"  🏷️ Type: {r['admission_type']}\n"
                        f"  ✅ Status: {r['admission_status']}\n"
                        f"  🏢 Department: {dept_name}\n"
                        f"  🛏️ Ward: {ward_name}\n"
                        f"  🩺 Diagnosis: {disease_name}\n")
                # billing for this admission
                if not billing_df.empty:
                    b = billing_df[billing_df['admission_id']==aid]
                    if not b.empty:
                        br = b.iloc[0]
                        resp += (f"\n💰 **Bill:** ₹{br['total_amount']:,.0f} total | "
                                 f"Insurance covered: ₹{br['insurance_covered_amount']:,.0f} | "
                                 f"Patient pays: ₹{br['patient_payable_amount']:,.0f} | "
                                 f"Status: **{br['payment_status']}**")
                return resp
            else:
                return f"❌ No admission found with ID **{aid}**. Valid range: 1 to {admission_df['admission_id'].max():,}."

    # ── Billing for admission ──
    if "bill" in ql and re.search(r'\d+', ql):
        m2 = re.search(r'(\d+)', ql)
        aid = int(m2.group(1))
        if not billing_df.empty:
            b = billing_df[billing_df['admission_id']==aid]
            if not b.empty:
                br = b.iloc[0]
                resp = (f"💰 **Bill for Admission #{aid}**\n\n"
                        f"  🆔 Bill ID: {br['bill_id']}\n"
                        f"  📅 Bill Date: {br['bill_date']}\n"
                        f"  💵 Total Amount: ₹{br['total_amount']:,.0f}\n"
                        f"  🏥 Insurance Covered: ₹{br['insurance_covered_amount']:,.0f}\n"
                        f"  🧾 Patient Payable: ₹{br['patient_payable_amount']:,.0f}\n"
                        f"  ✅ Status: {br['payment_status']}\n"
                        f"  💳 Mode: {br['payment_mode']}\n")
                if not billing_detail_df.empty:
                    details = billing_detail_df[billing_detail_df['bill_id']==br['bill_id']]
                    if not details.empty:
                        resp += "\n**Charge Breakdown:**"
                        resp += df_to_html_table(details, ['charge_type','amount'], limit=10)
                return resp
            else:
                return f"❌ No bill found for admission **{aid}**."

    # ── Bed availability ──
    if any(w in ql for w in ["bed avail","available bed","free bed","empty bed","vacant bed","bed status","how many bed"]):
        if not bed_df.empty:
            status_counts = bed_df['bed_status'].value_counts()
            total = len(bed_df)
            resp = f"🛏️ **Bed Availability**\n\nTotal Beds: **{total}**\n\n"
            for status, count in status_counts.items():
                icon = "🟢" if status.lower()=="available" else ("🔴" if status.lower()=="occupied" else "🟡")
                resp += f"{icon} **{status}:** {count} ({round(count/total*100,1)}%)\n"
            # ward-wise availability
            if not WARD_FULL.empty:
                merged = bed_df.merge(ward_df, on='ward_id', how='left')
                avail = merged[merged['bed_status'].str.lower()=='available']
                if not avail.empty:
                    ward_avail = avail.groupby('ward_name').size().reset_index(name='available_beds')
                    resp += "\n**Available Beds by Ward (top 10):**"
                    resp += df_to_html_table(ward_avail.sort_values('available_beds', ascending=False), limit=10)
            return resp

    # ── Bed by ward type (ICU etc) ──
    if "icu" in ql:
        icu_wards = ward_df[ward_df['ward_type'].str.lower()=='icu'] if not ward_df.empty else pd.DataFrame()
        resp = "🏥 **ICU Information**\n\n"
        if not icu_wards.empty:
            total_icu_beds = icu_wards['total_beds'].sum()
            resp += f"🛏️ Total ICU Beds: **{total_icu_beds}** across {len(icu_wards)} wards\n\n"
            resp += df_to_html_table(icu_wards, ['ward_name','total_beds'], limit=10)
            if not bed_df.empty:
                icu_ward_ids = icu_wards['ward_id'].tolist()
                icu_beds = bed_df[bed_df['ward_id'].isin(icu_ward_ids)]
                avail = len(icu_beds[icu_beds['bed_status'].str.lower()=='available'])
                resp += f"\n\n🟢 Currently Available: **{avail}** ICU beds"
        resp += "\n\n⚠️ *Visitor access to ICU is restricted. Visitor pass required.*"
        return resp

    # ── Department list ──
    if any(w in ql for w in ["department","dept "]) and "doctor" not in ql:
        if not department_df.empty:
            resp = f"🏢 **Hospital Departments ({len(department_df)})**\n"
            resp += df_to_html_table(department_df, ['department_name','department_type','floor_number','status'], limit=20)
            return resp

    # ── Ward list / types ──
    if any(w in ql for w in ["ward","ward type","ward list"]):
        if not ward_df.empty:
            resp = f"🛏️ **Wards ({len(ward_df)} total)**\n"
            resp += df_to_html_table(ward_df, ['ward_name','ward_type','total_beds'], limit=28)
            return resp

    # ── Doctor by specialization ──
    specs = doctor_df['specialization'].dropna().unique().tolist() if not doctor_df.empty else []
    matched_spec = None
    for sp in specs:
        if sp.lower() in ql:
            matched_spec = sp
            break
    if matched_spec:
        docs = DOCTOR_FULL[DOCTOR_FULL['specialization']==matched_spec] if not DOCTOR_FULL.empty else doctor_df[doctor_df['specialization']==matched_spec]
        resp = f"👨‍⚕️ **{matched_spec} Doctors ({len(docs)})**\n"
        cols = ['employee_name','specialization','qualification','experience_years'] if 'employee_name' in docs.columns else ['doctor_id','specialization','qualification','experience_years']
        resp += df_to_html_table(docs, cols, limit=15)
        return resp

    # ── All doctors / doctor count ──
    if any(w in ql for w in ["doctor","physician","specialist"]):
        if not doctor_df.empty:
            total = len(doctor_df)
            if any(w in ql for w in ["how many","count","total"]):
                spec_counts = doctor_df['specialization'].value_counts()
                resp = f"👨‍⚕️ **Total Doctors: {total}**\n\nBy Specialization:\n"
                for sp, c in spec_counts.items():
                    resp += f"  • {sp}: {c}\n"
                return resp
            resp = f"👨‍⚕️ **Medical Staff ({total} Doctors)**\n"
            cols = ['employee_name','specialization','qualification','experience_years'] if not DOCTOR_FULL.empty and 'employee_name' in DOCTOR_FULL.columns else ['doctor_id','specialization','qualification','experience_years']
            show_df = DOCTOR_FULL if not DOCTOR_FULL.empty else doctor_df
            resp += df_to_html_table(show_df, cols, limit=15)
            resp += f"\n\n_Showing 15 of {total}. Ask 'Cardiology doctors' to filter by specialization._"
            return resp

    # ── Diagnostic tests ──
    if any(w in ql for w in ["diagnostic","test ","x-ray","ct scan","mri","ultrasound","lab test"]):
        if not diagnostic_df.empty:
            resp = f"🩻 **Diagnostic Tests Available ({len(diagnostic_df)})**\n"
            resp += df_to_html_table(diagnostic_df, ['test_name','test_category','standard_cost'], limit=15)
            return resp

    # ── Disease list ──
    if any(w in ql for w in ["disease","diagnosis list","condition list"]):
        if not disease_df.empty:
            resp = f"🩺 **Diseases on Record ({len(disease_df)})**\n"
            resp += df_to_html_table(disease_df, ['disease_name','disease_category'], limit=21)
            return resp

    # ── Drug / Pharmacy stock ──
    if any(w in ql for w in ["drug","medicine","pharmacy","stock","inventory"]):
        # specific drug name search
        if not drug_df.empty:
            for _, d in drug_df.iterrows():
                if str(d['drug_name']).lower() in ql:
                    inv = drug_inv_df[drug_inv_df['drug_id']==d['drug_id']] if not drug_inv_df.empty else pd.DataFrame()
                    resp = (f"💊 **{d['drug_name']}** ({d['brand_name']})\n\n"
                            f"  🏷️ Category: {d['drug_category']}\n"
                            f"  💵 Unit Cost: ₹{d['unit_cost']}\n")
                    if not inv.empty:
                        ir = inv.iloc[0]
                        resp += (f"  📦 Current Stock: {ir['current_stock']}\n"
                                 f"  ⚠️ Reorder Level: {ir['reorder_level']}\n"
                                 f"  ✅ Status: {ir['inventory_status']}\n")
                    return resp
            # low stock query
            if any(w in ql for w in ["low stock","reorder","shortage"]):
                if not drug_inv_df.empty:
                    low = drug_inv_df[drug_inv_df['current_stock'] <= drug_inv_df['reorder_level']]
                    merged = low.merge(drug_df, on='drug_id', how='left') if not drug_df.empty else low
                    resp = f"⚠️ **Low Stock Drugs ({len(merged)})**\n"
                    cols = ['drug_name','current_stock','reorder_level'] if 'drug_name' in merged.columns else ['inventory_id','current_stock','reorder_level']
                    resp += df_to_html_table(merged, cols, limit=15)
                    return resp
            resp = f"💊 **Pharmacy Stock ({len(drug_df)} drugs)**\n"
            resp += df_to_html_table(drug_df, ['drug_name','brand_name','drug_category','unit_cost'], limit=15)
            resp += "\n\n_Ask for a specific drug name, or 'low stock drugs' for reorder alerts._"
            return resp

    # ── Insurance providers ──
    if any(w in ql for w in ["insurance","cashless","claim","policy"]):
        if not insurance_df.empty:
            resp = f"💳 **Insurance Providers ({len(insurance_df)})**\n"
            resp += df_to_html_table(insurance_df, ['provider_name','provider_type','coverage_limit'], limit=15)
            return resp

    # ── Employee / staff ──
    if any(w in ql for w in ["employee","staff","nurse","receptionist","admin staff","who works"]):
        if not employee_df.empty:
            role_filter = None
            for role in employee_df['role'].dropna().unique():
                if role.lower() in ql:
                    role_filter = role
                    break
            if role_filter:
                staff = employee_df[employee_df['role']==role_filter]
                resp = f"👥 **{role_filter} Staff ({len(staff)})**\n"
                resp += df_to_html_table(staff, ['employee_name','gender','employment_type','date_of_joining'], limit=15)
                return resp
            resp = f"👥 **Total Hospital Staff: {len(employee_df)}**\n\nBy Role:\n"
            for role, c in employee_df['role'].value_counts().items():
                resp += f"  • {role}: {c}\n"
            resp += "\n_Ask e.g. 'Nurse staff' or 'Admin staff' to filter._"
            return resp

    # ── Admission stats ──
    if any(w in ql for w in ["how many admission","admission count","total admission","admission stat"]):
        if not admission_df.empty:
            total = len(admission_df)
            status_counts = admission_df['admission_status'].value_counts()
            type_counts = admission_df['admission_type'].value_counts()
            resp = f"📊 **Admission Statistics**\n\nTotal Admissions: **{total:,}**\n\n**By Status:**\n"
            for s, c in status_counts.items():
                resp += f"  • {s}: {c:,}\n"
            resp += "\n**By Type:**\n"
            for t, c in type_counts.items():
                resp += f"  • {t}: {c:,}\n"
            return resp

    # ── Billing stats ──
    if any(w in ql for w in ["revenue","total billing","billing stat","payment stat"]):
        if not billing_df.empty:
            total_rev = billing_df['total_amount'].sum()
            paid = billing_df[billing_df['payment_status'].str.lower()=='paid']['total_amount'].sum()
            pending_count = len(billing_df[billing_df['payment_status'].str.lower()!='paid'])
            resp = (f"💰 **Billing Overview**\n\n"
                    f"  💵 Total Billed: ₹{total_rev:,.0f}\n"
                    f"  ✅ Total Paid: ₹{paid:,.0f}\n"
                    f"  ⏳ Pending Bills: {pending_count:,}\n")
            return resp

    # ── Hospital rules (static, common request) ──
    if any(w in ql for w in ["rule","rules","regulation","policy","niyam","guideline"]):
        rules = [
            "No Smoking & No Tobacco anywhere on premises.",
            "Mobile phones on silent inside wards and ICU.",
            "Visitors must carry a valid Visitor Pass from Reception.",
            "Outside food is not allowed in patient wards.",
            "Children below 12 not allowed inside ICU.",
            "Carry valid Government ID at the time of admission.",
            "All bills must be cleared before discharge.",
            "Emergency cases are admitted directly without appointment.",
        ]
        resp = "📜 **Hospital Rules**\n\n"
        for i, r in enumerate(rules, 1):
            resp += f"{i}. {r}\n"
        return resp

    # ── Visiting hours (static) ──
    if any(w in ql for w in ["visiting","visitor hour","visit time","milne"]):
        return ("🕐 **Visiting Hours**\n\n"
                "🏥 **General Ward:** 8–10 AM & 5–7 PM (Max 2 visitors)\n"
                "🏥 **ICU/CCU:** 10–11 AM & 5–6 PM (1 visitor, family only)\n"
                "🏥 **Private Rooms:** 7 AM – 9 PM\n"
                "🏥 **Pediatrics:** 9–11 AM & 4–6 PM (Parents only)\n")

    # ── Contact ──
    if any(w in ql for w in ["contact","phone number","helpline","emergency number","ambulance"]):
        return ("📞 **Hospital Contact**\n\n"
                "🏥 CityMed Super Speciality Hospital\n"
                "📞 Main: 0562-2850000\n"
                "🚨 Emergency: 108\n"
                "📧 info@citymedagra.in")

    # ── Thanks ──
    if any(w in ql for w in ["thank","thanks","shukriya","dhanyawad"]):
        return "😊 **You're welcome!** Let me know if you need anything else. 🙏"

    # ── Fallback ──
    return ("🤔 **I couldn't find an exact match.** Try asking:\n\n"
            "• `Patient 105 details`\n"
            "• `Admission 250 status`\n"
            "• `Bill for admission 10`\n"
            "• `Bed availability`\n"
            "• `ICU info`\n"
            "• `Cardiology doctors`\n"
            "• `Department list`\n"
            "• `Diagnostic tests`\n"
            "• `Drug stock`\n"
            "• `Insurance providers`\n"
            "• `Nurse staff`\n"
            "• `Admission statistics`\n"
            "• `Visiting hours` / `Hospital rules`")

# ─────────────────────────────────────────────
#  UI — HERO
# ─────────────────────────────────────────────
st.markdown(f"""
<div class='hero'>
  <div class='hero-title'>🏥 AI MEDICAL RECEPTIONIST</div>
  <div class='hero-sub'>CityMed Super Speciality Hospital</div>
  <div class='hero-badge'><span class='pulse'></span>LIVE &nbsp;|&nbsp; {len(patient_df):,} Patients in DB &nbsp;|&nbsp; {TODAY.upper()}</div>
</div>
""", unsafe_allow_html=True)

# ─────────────────────────────────────────────
#  CHAT
# ─────────────────────────────────────────────
if "chat" not in st.session_state:
    st.session_state.chat = [("", get_response("hello"))]

st.markdown("<div class='chat-shell'>", unsafe_allow_html=True)

html = "<div class='chat-wrap'>"
for u, b in st.session_state.chat:
    if u:
        html += f"<div class='bubble-user'>{u}</div>"
    bh = bold(b).replace("\n", "<br>")
    html += f"<div class='bubble-bot'>{bh}</div>"
html += "</div>"
st.markdown(html, unsafe_allow_html=True)

st.markdown("</div>", unsafe_allow_html=True)

st.markdown("<br>", unsafe_allow_html=True)

with st.form("chat_form", clear_on_submit=True):
    c1, c2 = st.columns([5,1])
    with c1:
        user_inp = st.text_input("", placeholder="Ask me anything... e.g. 'Patient 105 details' or 'Bed availability'", label_visibility="collapsed")
    with c2:
        send = st.form_submit_button("🚀 Send")

if send and user_inp.strip():
    st.session_state.chat.append((user_inp, get_response(user_inp)))
    st.rerun()

# Quick pills
st.markdown("<div class='pill-label'>💡 Try asking:</div>", unsafe_allow_html=True)
quick = ["Bed availability","ICU info","Cardiology doctors","Department list",
         "Drug stock","Insurance providers","Admission statistics","Hospital rules"]
rows = [quick[i:i+4] for i in range(0,len(quick),4)]
for row in rows:
    cols = st.columns(len(row))
    for col, qq in zip(cols, row):
        with col:
            if st.button(qq, key=f"qq_{qq}"):
                st.session_state.chat.append((qq, get_response(qq)))
                st.rerun()

if st.button("🗑️ Clear Chat", key="clear_chat"):
    st.session_state.chat = [("", get_response("hello"))]
    st.rerun()

st.markdown(f"""
<div class='footer-note'>
  🏥 CityMed Super Speciality Hospital • AI Receptionist v3.0 • Live Relational Database
</div>
""", unsafe_allow_html=True)