import streamlit as st
import pandas as pd
import sqlite3
import time as tm
import io
import os
from datetime import datetime, time

# --- 1. إعدادات الصفحة ---
st.set_page_config(
    page_title="حجز القاعات - مكتب وزارة الصحة بالقنفذة", 
    page_icon="📅", 
    layout="wide", 
    initial_sidebar_state="expanded" 
)

# --- تنسيق الصفحة (CSS) ---
st.markdown("""
    <style>
    /* 🌟 الضربة القاضية لإخفاء جميع أدوات Streamlit والأسهم 🌟 */
    
    /* 1. إخفاء زر Deploy */
    .stDeployButton {display: none !important;}
    
    /* 2. إخفاء النقاط الثلاث (القائمة العلوية) */
    #MainMenu {display: none !important;}
    [data-testid="stHeaderActionElements"] {display: none !important;}
    
    /* 3. إخفاء الشريط العلوي بالكامل لضمان نظافة الصفحة */
    header {display: none !important; visibility: hidden !important;}
    
    /* 4. إخفاء سهم الإغلاق (<<) الموجود داخل القائمة الجانبية نهائياً */
    [data-testid="stSidebarCollapseButton"] {display: none !important;}
    
    /* 5. تحويل زر الفتح (عند تصغير الشاشة) إلى "نقطة" مخفية بدلاً من السهم */
    [data-testid="collapsedControl"] svg {display: none !important;}
    [data-testid="collapsedControl"]::after {
        content: "." !important;
        font-size: 35px !important;
        color: #34495E !important;
        position: relative;
        top: -15px;
        right: 10px;
        cursor: pointer;
    }

    /* ------------------------------------------------ */

    /* تحويل اتجاه الصفحة بالكامل لليمين */
    .stApp {
        direction: rtl;
        text-align: right;
    }

    /* نقل القائمة الجانبية لليمين بشكل آمن */
    [data-testid="stSidebar"] {
        left: auto !important;
        right: 0 !important;
    }

    /* ضبط محاذاة كل النصوص والجداول والخانات */
    h1, h2, h3, h4, h5, h6, p, div, span, label { text-align: right !important; }
    th, td { text-align: right !important; direction: rtl !important; }
    input { text-align: right !important; direction: rtl; }
    .stSelectbox > div > div > div { direction: rtl; text-align: right; }
    .stButton > button { width: 100%; }
    
    /* الإصلاح السحري لمشكلة التقويم */
    div[data-testid="stDateInput"] { direction: ltr !important; }
    div[data-testid="stDateInput"] input { direction: rtl !important; text-align: right !important; }
    div[data-testid="stDateInput"] label { direction: rtl !important; text-align: right !important; width: 100%; }
    div[data-baseweb="popover"] { direction: ltr !important; margin-left: -40px !important; }
    div[data-baseweb="popover"]:has(div[data-baseweb="calendar"]) { margin-left: -80px !important; }
    div[data-baseweb="calendar"] { direction: ltr !important; width: max-content !important; }
    
    </style>
    """, unsafe_allow_html=True)

# --- 2. إعداد قاعدة البيانات ---
conn = sqlite3.connect('moh_booking.db', check_same_thread=False)
c = conn.cursor()

c.execute('''CREATE TABLE IF NOT EXISTS bookings 
             (id INTEGER PRIMARY KEY AUTOINCREMENT, department TEXT, name TEXT, email TEXT, phone TEXT, date TEXT, start_t TEXT, end_t TEXT)''')
c.execute('''CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT)''')

try:
    c.execute("ALTER TABLE bookings ADD COLUMN department TEXT")
    conn.commit()
except sqlite3.OperationalError:
    pass 

c.execute("SELECT value FROM settings WHERE key='admin_password'")
if not c.fetchone():
    c.execute("INSERT INTO settings (key, value) VALUES ('admin_password', 'MOH2026')")
    conn.commit()

# --- دوال مساعدة ---
def get_admin_password():
    c.execute("SELECT value FROM settings WHERE key='admin_password'")
    result = c.fetchone()
    return result[0] if result else "MOH2026"

def update_admin_password(new_pass):
    c.execute("UPDATE settings SET value = ? WHERE key='admin_password'", (new_pass,))
    conn.commit()

# --- 3. القائمة الجانبية ---
st.sidebar.markdown('<div class="sidebar-title" style="font-size: 22px; font-weight: bold; text-align: center !important; margin-bottom: 10px;">🛠️ العمليات</div>', unsafe_allow_html=True)
action = st.sidebar.radio("اختر الإجراء:", ["حجز جديد", "إلغاء حجز سابق"])

if action == "حجز جديد":
    st.sidebar.markdown('<div class="sidebar-title" style="font-size: 18px; text-align: center !important; margin-bottom: 10px;">📝 بيانات الحجز</div>', unsafe_allow_html=True)
    
    u_dept = st.sidebar.text_input("الإدارة / القسم")
    u_name = st.sidebar.text_input("الاسم الثلاثي")
    u_email = st.sidebar.text_input("البريد الإلكتروني الوزاري")
    u_phone = st.sidebar.text_input("رقم الجوال")
    u_date = st.sidebar.date_input("تاريخ الحجز")
    u_start = st.sidebar.time_input("وقت البدء", value=time(7, 30))
    u_end = st.sidebar.time_input("وقت الانتهاء", value=time(8, 30))

    if st.sidebar.button("تأكيد الحجز", use_container_width=True):
        final_email = u_email.lower().strip()
        final_phone = u_phone.strip()
        
        d_str, s_str, e_str = str(u_date), str(u_start), str(u_end)
        
        c.execute("SELECT * FROM bookings WHERE date = ? AND ((start_t < ? AND end_t > ?) OR (start_t < ? AND end_t > ?) OR (start_t >= ? AND end_t <= ?))", 
                  (d_str, e_str, s_str, e_str, s_str, s_str, e_str))
        conflict = c.fetchall()

        if not u_dept or not u_name or not u_email or not u_phone:
            st.sidebar.error("⚠️ جميع الخانات مطلوبة، يرجى تعبئة كافة البيانات.")
        elif len(final_phone) != 10 or not final_phone.isdigit():
            st.sidebar.error("⚠️ رقم الجوال يجب أن يتكون من 10 أرقام صحيحة.")
        elif not final_email.endswith("@moh.gov.sa"):
            st.sidebar.error("⚠️ يجب استخدام البريد الوزاري الرسمي (@moh.gov.sa).")
        elif conflict:
            st.sidebar.error("⚠️ عذراً، القاعة محجوزة في هذا التوقيت.")
        elif u_date.weekday() in [4, 5]: 
            st.sidebar.error("⚠️ الحجز متاح فقط في أيام العمل (الأحد - الخميس).")
        elif u_start < time(7, 30) or u_end > time(14,30):
            st.sidebar.error("⚠️ أوقات الحجز المتاحة: 7:30 ص إلى 2:30 م.")
        elif u_start >= u_end:
            st.sidebar.error("⚠️ وقت البدء يجب أن يكون قبل وقت الانتهاء.")
        else:
            start_dt = datetime.combine(u_date, u_start)
            end_dt = datetime.combine(u_date, u_end)
            duration = (end_dt - start_dt).total_seconds() / 3600
            
            if not (0.1 <= duration <= 2):
                st.sidebar.error("⚠️ مدة الحجز القصوى هي ساعتين.")
            else:
                c.execute("INSERT INTO bookings (department, name, email, phone, date, start_t, end_t) VALUES (?, ?, ?, ?, ?, ?, ?)", 
                          (u_dept, u_name, final_email, final_phone, d_str, s_str, e_str))
                conn.commit()
                st.sidebar.success("✅ تم الحجز بنجاح.")
                tm.sleep(1.5)
                st.rerun()

elif action == "إلغاء حجز سابق":
    st.sidebar.markdown('<div class="sidebar-title" style="font-size: 18px; text-align: center !important; margin-bottom: 10px;">❌ إلغاء موعد</div>', unsafe_allow_html=True)
    del_email_input = st.sidebar.text_input("أدخل بريدك الوزاري")
    
    if st.sidebar.button("حذف الحجز", use_container_width=True):
        del_email_clean = del_email_input.lower().strip()
        
        c.execute("SELECT * FROM bookings WHERE email = ?", (del_email_clean,))
        if c.fetchall():
            c.execute("DELETE FROM bookings WHERE email = ?", (del_email_clean,))
            conn.commit()
            st.sidebar.warning("🗑️ تم حذف جميع الحجوزات المرتبطة بهذا البريد.")
            tm.sleep(1.5)
            st.rerun()
        else:
            st.sidebar.error("⚠️ لا توجد حجوزات مرتبطة بهذا البريد.")

# --- 4. الصفحة الرئيسية ---

# --- الترويسة باستخدام الأعمدة (مع التوسيط الإجباري) ---
col1, col2, col3 = st.columns([1, 2, 1])

with col2: # العمود الأوسط 
    st.markdown("""
        <div style="display: flex; flex-direction: column; align-items: center; justify-content: center; width: 100%;">
            <h3 style="margin: 0; padding-bottom: 5px; color: #2C3E50; text-align: center !important;">مكتب وزارة الصحة بمحافظة القنفذة</h3>
            <h4 style="margin: 0; padding-bottom: 5px; color: #34495E; text-align: center !important;">قسم التدريب والتطوير</h4>
            <h5 style="margin: 0; color: #7F8C8D; text-align: center !important;">نموذج حجز قاعة الاجتماعات</h5>
        </div>
    """, unsafe_allow_html=True)

with col3: # العمود الأيسر للشعار
    if os.path.exists("logo.png"):
        st.image("logo.png", width=130)
    elif os.path.exists("logo.jpg"):
        st.image("logo.jpg", width=130)
    elif os.path.exists("logo.jpeg"):
        st.image("logo.jpeg", width=130)

st.markdown('<br><h1 style="text-align: center !important; width: 100%; margin-bottom: 20px;">🗓️ جدول حجوزات غرفة الاجتماعات</h1>', unsafe_allow_html=True)

st.markdown("##### 🔍 استعلام عن حجوزاتي")
search_input = st.text_input("أدخل بريدك الإلكتروني لعرض حجوزاتك:", placeholder="مثال: name@moh.gov.sa")

if search_input:
    search_clean = search_input.lower().strip()
    df_private = pd.read_sql_query("SELECT date as 'التاريخ', start_t as 'من', end_t as 'إلى', department as 'القسم' FROM bookings WHERE email = ? ORDER BY date", conn, params=(search_clean,))
    
    if not df_private.empty:
        df_private.index = range(1, len(df_private) + 1)
        st.success(f"تم العثور على {len(df_private)} حجز خاص بك:")
        st.table(df_private)
    else:
        st.warning("لا توجد حجوزات مسجلة لهذا البريد.")
    st.divider()

st.markdown("##### 📅 حالة القاعة العامة (المواعيد المحجوزة)")

df_public = pd.read_sql_query("SELECT date as 'التاريخ', start_t as 'من', end_t as 'إلى' FROM bookings ORDER BY date, start_t", conn)
df_public['الحالة'] = "🔴 مشغول"

if not df_public.empty:
    df_public.index = range(1, len(df_public) + 1)
    st.table(df_public)
else:
    st.info("🟢 لا توجد حجوزات قادمة، القاعة متاحة بالكامل.")

# --- 5. لوحة الإدارة ---
st.divider()
with st.expander("🔒 لوحة الإدارة (قسم التدريب والتطوير)"):
    password_input = st.text_input("أدخل كلمة مرور الإدارة", type="password")
    current_admin_pass = get_admin_password()

    if password_input == current_admin_pass: 
        st.success("🔓 تم تسجيل الدخول بصلاحيات المسؤول")
        tab1, tab2 = st.tabs(["📋 سجل الحجوزات", "🔐 كلمة المرور"])
        
        with tab1:
            df_admin = pd.read_sql_query("SELECT id, department as 'القسم', name as 'الاسم', email, phone, date, start_t, end_t FROM bookings", conn)
            if not df_admin.empty:
                df_admin.index = range(1, len(df_admin) + 1)
                st.dataframe(df_admin, use_container_width=True)
                
                col_a, col_b = st.columns(2, gap="large")
                
                with col_b: 
                    st.write("##### 🗑️ حذف حجز")
                    bid = st.number_input("أدخل رقم الحجز (ID):", min_value=1, step=1)
                    if st.button("حذف الحجز نهائياً", use_container_width=True):
                        c.execute("DELETE FROM bookings WHERE id = ?", (bid,))
                        conn.commit()
                        st.rerun()
                
                with col_a:
                    st.write("##### 📥 تقارير")
                    st.info("قم بتحميل نسخة Excel كاملة من السجل.")
                    buffer = io.BytesIO()
                    with pd.ExcelWriter(buffer, engine='openpyxl') as writer:
                        df_admin.to_excel(writer, index=False)
                    st.download_button(
                        label="تحميل ملف Excel 📥",
                        data=buffer.getvalue(),
                        file_name="report.xlsx",
                        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                        use_container_width=True
                    )
            else:
                st.warning("لا توجد بيانات للعرض.")
        
        with tab2:
            st.subheader("تحديث بيانات الدخول")
            old_pass_input = st.text_input("كلمة المرور الحالية", type="password")
            new_pass = st.text_input("كلمة المرور الجديدة", type="password")
            confirm_pass = st.text_input("تأكيد كلمة المرور الجديدة", type="password")
            
            if st.button("حفظ التغييرات"):
                if old_pass_input == current_admin_pass:
                    if new_pass == confirm_pass:
                        if new_pass.strip():
                            update_admin_password(new_pass)
                            st.success("✅ تم تحديث كلمة المرور بنجاح!")
                        else:
                            st.warning("⚠️ كلمة المرور لا يمكن أن تكون فارغة.")
                    else:
                        st.error("⚠️ كلمة المرور الجديدة وتأكيدها غير متطابقين.")
                else:
                    st.error("⚠️ كلمة المرور الحالية غير صحيحة.")