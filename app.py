import streamlit as st
import pandas as pd
from streamlit_gsheets import GSheetsConnection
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
    .stDeployButton {display: none !important;}
    #MainMenu {display: none !important;}
    [data-testid="stHeaderActionElements"] {display: none !important;}
    header {display: none !important; visibility: hidden !important;}
    [data-testid="stSidebarCollapseButton"] {display: none !important;}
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
    .stApp { direction: rtl; text-align: right; }
    [data-testid="stSidebar"] { left: auto !important; right: 0 !important; }
    h1, h2, h3, h4, h5, h6, p, div, span, label { text-align: right !important; }
    th, td { text-align: right !important; direction: rtl !important; }
    input { text-align: right !important; direction: rtl; }
    .stSelectbox > div > div > div { direction: rtl; text-align: right; }
    .stButton > button { width: 100%; }
    div[data-testid="stDateInput"] { direction: ltr !important; }
    div[data-testid="stDateInput"] input { direction: rtl !important; text-align: right !important; }
    div[data-testid="stDateInput"] label { direction: rtl !important; text-align: right !important; width: 100%; }
    div[data-baseweb="popover"] { direction: ltr !important; margin-left: -40px !important; }
    div[data-baseweb="popover"]:has(div[data-baseweb="calendar"]) { margin-left: -80px !important; }
    div[data-baseweb="calendar"] { direction: ltr !important; width: max-content !important; }
    </style>
    """, unsafe_allow_html=True)

# --- 2. الاتصال بجوجل شيت ---
conn = st.connection("gsheets", type=GSheetsConnection)

def load_data():
    # قراءة البيانات مع ضمان عدم التخزين المؤقت لرؤية التحديثات فوراً
    return conn.read(ttl=0)

# --- 3. القائمة الجانبية ---
st.sidebar.markdown('<div style="font-size: 22px; font-weight: bold; text-align: center !important; margin-bottom: 10px;">🛠️ العمليات</div>', unsafe_allow_html=True)
action = st.sidebar.radio("اختر الإجراء:", ["حجز جديد", "إلغاء حجز سابق"])

if action == "حجز جديد":
    st.sidebar.markdown('<div style="font-size: 18px; text-align: center !important; margin-bottom: 10px;">📝 بيانات الحجز</div>', unsafe_allow_html=True)
    
    u_dept = st.sidebar.text_input("الإدارة / القسم")
    u_name = st.sidebar.text_input("الاسم الثلاثي")
    u_email = st.sidebar.text_input("البريد الإلكتروني الوزاري")
    u_phone = st.sidebar.text_input("رقم الجوال")
    u_date = st.sidebar.date_input("تاريخ الحجز")
    u_start = st.sidebar.time_input("وقت البدء", value=time(7, 30))
    u_end = st.sidebar.time_input("وقت الانتهاء", value=time(8, 30))

    if st.sidebar.button("تأكيد الحجز", use_container_width=True):
        existing_data = load_data()
        final_email = u_email.lower().strip()
        final_phone = str(u_phone).strip()
        d_str = str(u_date)
        s_str = str(u_start)
        e_str = str(u_end)

        # التحقق من التعارض في البيانات الحالية
        conflict = False
        if not existing_data.empty:
            check_df = existing_data[existing_data['date'] == d_str]
            for _, row in check_df.iterrows():
                if (s_str < row['end_t']) and (e_str > row['start_t']):
                    conflict = True
                    break

        if not u_dept or not u_name or not u_email or not u_phone:
            st.sidebar.error("⚠️ جميع الخانات مطلوبة.")
        elif len(final_phone) != 10 or not final_phone.isdigit():
            st.sidebar.error("⚠️ رقم الجوال يجب أن يتكون من 10 أرقام.")
        elif not final_email.endswith("@moh.gov.sa"):
            st.sidebar.error("⚠️ يجب استخدام البريد الوزاري رسمي.")
        elif conflict:
            st.sidebar.error("⚠️ عذراً، القاعة محجوزة في هذا التوقيت.")
        elif u_date.weekday() in [4, 5]: 
            st.sidebar.error("⚠️ الحجز متاح فقط من الأحد للخميس.")
        elif u_start < time(7, 30) or u_end > time(14,30):
            st.sidebar.error("⚠️ الأوقات المتاحة: 7:30 ص إلى 2:30 م.")
        elif u_start >= u_end:
            st.sidebar.error("⚠️ وقت البدء يجب أن يكون قبل الانتهاء.")
        else:
            # تجهيز السطر الجديد
            new_booking = pd.DataFrame([{
                "department": u_dept,
                "name": u_name,
                "email": final_email,
                "phone": final_phone,
                "date": d_str,
                "start_t": s_str,
                "end_t": e_str
            }])
            
            # تحديث الملف في جوجل شيت
            updated_df = pd.concat([existing_data, new_booking], ignore_index=True)
            conn.update(data=updated_df)
            st.sidebar.success("✅ تم تسجيل الحجز في السحابة بنجاح.")
            tm.sleep(2)
            st.rerun()

elif action == "إلغاء حجز سابق":
    st.sidebar.markdown('<div style="font-size: 18px; text-align: center !important; margin-bottom: 10px;">❌ إلغاء موعد</div>', unsafe_allow_html=True)
    del_email_input = st.sidebar.text_input("أدخل بريدك الوزاري")
    
    if st.sidebar.button("حذف الحجز", use_container_width=True):
        existing_data = load_data()
        del_email_clean = del_email_input.lower().strip()
        
        if not existing_data.empty and del_email_clean in existing_data['email'].values:
            updated_df = existing_data[existing_data['email'] != del_email_clean]
            conn.update(data=updated_df)
            st.sidebar.warning("🗑️ تم حذف الحجوزات المرتبطة بهذا البريد.")
            tm.sleep(2)
            st.rerun()
        else:
            st.sidebar.error("⚠️ لا توجد حجوزات لهذا البريد.")

# --- 4. الصفحة الرئيسية ---
col1, col2, col3 = st.columns([1, 2, 1])
with col2:
    st.markdown("""
        <div style="display: flex; flex-direction: column; align-items: center; justify-content: center; width: 100%;">
            <h3 style="margin: 0; padding-bottom: 5px; color: #2C3E50; text-align: center !important;">مكتب وزارة الصحة بمحافظة القنفذة</h3>
            <h4 style="margin: 0; padding-bottom: 5px; color: #34495E; text-align: center !important;">قسم التدريب والتطوير</h4>
            <h5 style="margin: 0; color: #7F8C8D; text-align: center !important;">نموذج حجز قاعة الاجتماعات</h5>
        </div>
    """, unsafe_allow_html=True)

with col3:
    if os.path.exists("logo.png"):
        st.image("logo.png", width=130)

st.markdown('<br><h1 style="text-align: center !important; width: 100%; margin-bottom: 20px;">🗓️ جدول حجوزات غرفة الاجتماعات</h1>', unsafe_allow_html=True)

# عرض البيانات العامة
data = load_data()

st.markdown("##### 🔍 استعلام عن حجوزاتي")
search_input = st.text_input("أدخل بريدك الإلكتروني لعرض حجوزاتك:", placeholder="مثال: name@moh.gov.sa")

if search_input and not data.empty:
    search_clean = search_input.lower().strip()
    user_df = data[data['email'] == search_clean][['date', 'start_t', 'end_t', 'department']]
    if not user_df.empty:
        user_df.columns = ['التاريخ', 'من', 'إلى', 'القسم']
        st.table(user_df)
    else:
        st.warning("لا توجد حجوزات مسجلة.")

st.divider()
st.markdown("##### 📅 حالة القاعة العامة")
if not data.empty:
    public_df = data[['date', 'start_t', 'end_t']].copy()
    public_df.columns = ['التاريخ', 'من', 'إلى']
    public_df['الحالة'] = "🔴 مشغول"
    st.table(public_df.sort_values(by='التاريخ'))
else:
    st.info("🟢 القاعة متاحة بالكامل.")

# --- 5. لوحة الإدارة ---
st.divider()
with st.expander("🔒 لوحة الإدارة"):
    password_input = st.text_input("كلمة مرور الإدارة", type="password")
    if password_input == "MOH2026": 
        st.success("🔓 دخول المسؤول")
        if not data.empty:
            st.dataframe(data, use_container_width=True)
            buffer = io.BytesIO()
            with pd.ExcelWriter(buffer, engine='openpyxl') as writer:
                data.to_excel(writer, index=False)
            st.download_button(label="تحميل سجل الحجوزات Excel 📥", data=buffer.getvalue(), file_name="MOH_Bookings_Report.xlsx")
