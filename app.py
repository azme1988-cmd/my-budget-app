import datetime
import os
import sqlite3
import pandas as pd
import streamlit as st

st.set_page_config(
    page_title="برنامج الالتزامات واليومية", layout="wide", page_icon="🔒"
)

# تنسيق الواجهة لدعم اللغة العربية (من اليمين لليسار)
st.markdown(
    """
<style>
    .main, .stSidebar { direction: rtl; text-align: right; }
    div[data-testid="stMetric"] {
        background-color: #f0f2f6;
        padding: 15px;
        border-radius: 10px;
        border-right: 5px solid #1f77b4;
    }
</style>
""",
    unsafe_allow_html=True,
)

# ==========================================
# 🔒 إعداد كلمة المرور (غيّر الرقم السري هنا)
# ==========================================
APP_PASSWORD = (
    "9881019348"  # <-- استبدل 1234 بكلمة المرور الخاصة بك بين علامتي التنصيص
)

if "authenticated" not in st.session_state:
  st.session_state.authenticated = False

if not st.session_state.authenticated:
  st.title("🔒 تسجيل الدخول للبرنامج")
  st.write("يرجى إدخال كلمة المرور للوصول إلى بيانات الالتزامات واليومية.")
  pwd_input = st.text_input("كلمة المرور:", type="password")
  if st.button("دخول"):
    if pwd_input == APP_PASSWORD:
      st.session_state.authenticated = True
      st.rerun()
    else:
      st.error("❌ كلمة المرور غير صحيحة، حاول مرة أخرى.")
  st.stop()

# ==========================================
# القائمة الجانبية: تسجيل الخروج والنسخ الاحتياطي
# ==========================================
with st.sidebar:
  st.header("⚙️ إدارة الحساب والبيانات")
  if st.button("🚪 قفل البرنامج (تسجيل الخروج)"):
    st.session_state.authenticated = False
    st.rerun()

  st.divider()
  st.subheader("💾 النسخ الاحتياطي")
  st.caption(
      "احفظ نسخة من بياناتك على هاتفك دورياً لضمان عدم ضياعها عند تحديث السيرفر."
  )

  # زر تحميل قاعدة البيانات
  if os.path.exists("budget_data.db"):
    with open("budget_data.db", "rb") as f:
      st.download_button(
          label="⬇️ تحميل نسخة احتياطية",
          data=f,
          file_name=f"budget_backup_{datetime.date.today()}.db",
          mime="application/octet-stream",
      )

  # زر استعادة قاعدة البيانات
  uploaded_db = st.file_uploader(
      "⬆️ استعادة نسخة سابقة (.db)", type=["db"]
  )
  if uploaded_db is not None:
    if st.button("تأكيد الاستعادة"):
      with open("budget_data.db", "wb") as f:
        f.write(uploaded_db.getbuffer())
      st.success("تمت استعادة البيانات بنجاح!")
      st.rerun()

# ==========================================
# 1. إعداد قاعدة البيانات (SQLite)
# ==========================================
conn = sqlite3.connect("budget_data.db", check_same_thread=False)
c = conn.cursor()

c.execute("""CREATE TABLE IF NOT EXISTS commitments (
    id INTEGER PRIMARY KEY,
    name TEXT,
    due_date TEXT,
    monthly_value REAL,
    paid_actual REAL,
    actual_pay_date TEXT
)""")

c.execute("""CREATE TABLE IF NOT EXISTS daily_log (
    id INTEGER PRIMARY KEY,
    log_date TEXT,
    day_name TEXT,
    work_status TEXT,
    daily_wage REAL
)""")
conn.commit()

c.execute("SELECT COUNT(*) FROM commitments")
if c.fetchone()[0] == 0:
  initial_commitments = [
      (1, "فاتورة التلفون", "كل 16 الشهر", 13.00, 16.00, "2026-12-21"),
      (2, "مصروف العائلة (4x20)", "كل خميس", 80.00, 20.00, "2026-12-21"),
      (3, "فاتورة كهرباء", "كل 27 الشهر", 40.00, 0.00, ""),
      (4, "فاتورة مياه", "كل 27 الشهر", 144.00, 0.00, ""),
      (5, "قسط مدرسة", "كل 1 الشهر", 100.00, 0.00, ""),
      (6, "قسط دين عروي التجار", "كل 10 الشهر", 10.00, 0.00, ""),
      (7, "فاتورة الماء", "كل 15 الشهر", 62.00, 0.00, ""),
      (8, "الضمان الاجتماعي", "كل 15 الشهر", 10.00, 0.00, ""),
  ]
  c.executemany(
      "INSERT INTO commitments VALUES (?, ?, ?, ?, ?, ?)", initial_commitments
  )
  conn.commit()

c.execute("SELECT COUNT(*) FROM daily_log")
if c.fetchone()[0] == 0:
  days_ar = {
      "Monday": "الاثنين",
      "Tuesday": "الثلاثاء",
      "Wednesday": "الأربعاء",
      "Thursday": "الخميس",
      "Friday": "الجمعة",
      "Saturday": "السبت",
      "Sunday": "الأحد",
  }
  start_date = datetime.date(2026, 12, 16)
  initial_logs = []
  for i in range(30):
    curr_d = start_date + datetime.timedelta(days=i)
    d_name = days_ar[curr_d.strftime("%A")]
    status = "تم العمل" if i < 5 else "لم أعمل"
    wage = 16.00 if i < 5 else 0.00
    initial_logs.append((i + 1, str(curr_d), d_name, status, wage))
  c.executemany("INSERT INTO daily_log VALUES (?, ?, ?, ?, ?)", initial_logs)
  conn.commit()

# ==========================================
# 2. جلب البيانات وحساب المعادلات تلقائياً
# ==========================================
df_comm = pd.read_sql_query("SELECT * FROM commitments", conn)
df_daily = pd.read_sql_query("SELECT * FROM daily_log", conn)

df_comm["الحصة اليومية"] = (df_comm["monthly_value"] / 30).round(2)
df_comm["حالة الدفع"] = df_comm.apply(
    lambda row: (
        "مدفوع ع" if row["paid_actual"] >= row["monthly_value"] else "غير مدفوع ع"
    ),
    axis=1,
)

total_monthly = df_comm["monthly_value"].sum()
total_daily_share = df_comm["الحصة اليومية"].sum()
total_paid = df_comm["paid_actual"].sum()
remaining_to_pay = max(0.0, total_monthly - total_paid)
paid_count = len(df_comm[df_comm["حالة الدفع"] == "مدفوع ع"])

work_days_count = len(df_daily[df_daily["daily_wage"] > 0])
df_daily["حصة الالتزامات"] = df_daily["daily_wage"].apply(
    lambda w: round(total_daily_share, 2) if w > 0 else 0.00
)
df_daily["المتبقي لك اليوم"] = (
    df_daily["daily_wage"] - df_daily["حصة الالتزامات"]
).round(2)

# ==========================================
# 3. عرض الواجهة ولوحة المؤشرات
# ==========================================
st.title("📊 برنامج الالتزامات واليومية المحاسبي")

col1, col2, col3, col4 = st.columns(4)
col1.metric("أيام العمل", f"{work_days_count} / 30")
col2.metric("المتبقي سداده", f"{remaining_to_pay:.2f}")
col3.metric("إجمالي الالتزامات", f"{total_monthly:.2f}")
col4.metric("الالتزامات المدفوعة", f"{paid_count} من {len(df_comm)}")

st.divider()

# ==========================================
# 4. جدول الالتزامات التفاعلي
# ==========================================
st.subheader("1. الالتزامات الشهرية (عدّل المبلغ المدفوع فعلياً فقط)")
df_comm_display = df_comm[[
    "id",
    "name",
    "due_date",
    "monthly_value",
    "الحصة اليومية",
    "paid_actual",
    "حالة الدفع",
    "actual_pay_date",
]].copy()
df_comm_display.columns = [
    "ID",
    "البند / الالتزام",
    "موعد الدفع",
    "القيمة الشهرية",
    "الحصة اليومية",
    "اكتب المبلغ ع فعلياً",
    "حالة الدفع",
    "تاريخ السداد الفعلي",
]

edited_comm = st.data_editor(
    df_comm_display,
    disabled=[
        "ID",
        "البند / الالتزام",
        "موعد الدفع",
        "القيمة الشهرية",
        "الحصة اليومية",
        "حالة الدفع",
        "تاريخ السداد الفعلي",
    ],
    hide_index=True,
    use_container_width=True,
    key="comm_editor",
)

if not edited_comm.equals(df_comm_display):
  for index, row in edited_comm.iterrows():
    old_val = df_comm_display.loc[index, "اكتب المبلغ ع فعلياً"]
    new_val = row["اكتب المبلغ ع فعلياً"]
    if old_val != new_val:
      pay_date = str(datetime.date.today()) if new_val > 0 else ""
      c.execute(
          "UPDATE commitments SET paid_actual = ?, actual_pay_date = ? WHERE"
          " id = ?",
          (new_val, pay_date, row["ID"]),
      )
  conn.commit()
  st.rerun()

st.divider()

# ==========================================
# 5. جدول اليوميات التفاعلي
# ==========================================
st.subheader("2. سجل العمل اليومي (اكتب اليومية 16 في خانة اليومية)")
df_daily_display = df_daily[[
    "id",
    "day_name",
    "log_date",
    "work_status",
    "daily_wage",
    "حصة الالتزامات",
    "المتبقي لك اليوم",
]].copy()
df_daily_display.columns = [
    "ID",
    "اليوم",
    "التاريخ",
    "حالة العمل",
    "اكتب اليومية 16",
    "حصة الالتزامات",
    "المتبقي لك اليوم",
]

edited_daily = st.data_editor(
    df_daily_display,
    disabled=[
        "ID",
        "اليوم",
        "التاريخ",
        "حالة العمل",
        "حصة الالتزامات",
        "المتبقي لك اليوم",
    ],
    hide_index=True,
    use_container_width=True,
    key="daily_editor",
)

if not edited_daily.equals(df_daily_display):
  for index, row in edited_daily.iterrows():
    old_wage = df_daily_display.loc[index, "اكتب اليومية 16"]
    new_wage = row["اكتب اليومية 16"]
    if old_wage != new_wage:
      new_status = "تم العمل" if new_wage > 0 else "لم أعمل"
      c.execute(
          "UPDATE daily_log SET daily_wage = ?, work_status = ? WHERE id = ?",
          (new_wage, new_status, row["ID"]),
      )
  conn.commit()
  st.rerun()