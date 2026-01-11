import streamlit as st
import requests

# --- 1. إعدادات الصفحة الأساسية ---
st.set_page_config(
    page_title="سياحة سوريا الذكية",
    page_icon="",
    layout="wide"
)

# الرابط الخاص بـ FastAPI
API_URL = "http://127.0.0.1:8000"

# --- 2. تنسيق الواجهة (CSS) لتحسين المظهر ---
st.markdown("""
    <style>
    .main { text-align: right; }
    .stButton>button { width: 100%; border-radius: 8px; height: 3.5em; background-color: #2e7d32; color: white; font-weight: bold; }
    .stProgress > div > div > div > div { background-color: #2e7d32; }
    [data-testid="stExpander"] { border: 1px solid #e6e6e6; border-radius: 10px; background-color: #fcfcfc; }
    h4 { color: #2e7d32; margin-bottom: 5px; }
    </style>
    """, unsafe_allow_html=True)

st.title("🇸🇾 المنصة السياحية الذكية المتكاملة")
st.markdown("---")

# --- 3. إنشاء التبويبات ---
tab_bot, tab_survey, tab_image = st.tabs([
    "💬 المساعد الذكي", 
    "📋 استبيان التوصيات", 
    "🔍 البحث بالصور"
])

# ==========================================
# 4. تبويب المساعد الذكي (عرض جانبي نظيف)
# ==========================================
with tab_bot:
    st.header("💬 اسأل المساعد الذكي")
    st.info("مثال: 'أريد فنادق في دمشق' أو 'أماكن أثرية في حمص'")
    
    user_query = st.text_input("اكتب استفسارك هنا:", key="bot_input_final")
    
    if st.button("إرسال الاستفسار"):
        if user_query:
            with st.spinner("جاري جلب أفضل النتائج..."):
                try:
                    response = requests.post(f"{API_URL}/ask-bot", json={"query": user_query})
                    if response.status_code == 200:
                        data = response.json()
                        
                        # الرد النصي من البوت
                        st.markdown("### 🤖 إجابة المساعد:")
                        st.write(data["answer"])
                        
                        # عرض المواقع المقترحة (صورة بجانب نص)
                        if "data" in data and data["data"]:
                            st.markdown("---")
                            st.subheader("📍 المواقع المكتشفة:")
                            for item in data["data"]:
                                with st.container():
                                    col_info, col_img = st.columns([2, 1])
                                    with col_info:
                                        st.markdown(f"#### {item['name']}")
                                        st.write(f"🏙️ **المدينة:** {item['city']}")
                                        st.write(f"ℹ️ **المعلومات:** {item['info']}")
                                        st.caption(f"النوع: {item['type']}")
                                    with col_img:
                                        if item['images'] and len(item['images']) > 0:
                                            st.image(item['images'][0], use_column_width=True)
                                    st.markdown("---")
                    else:
                        st.error("السيرفر لا يستجيب.")
                except:
                    st.error("فشل الاتصال بـ API.")

# ==========================================
# 5. تبويب التوصيات (عرض شبكي منظم)
# ==========================================
with tab_survey:
    st.header("📋 اكتشف وجهتك السياحية")
    st.write("أجب على الأسئلة التالية (1: لا أوافق | 5: أوافق بشدة)")
    
    questions = [
        {"id": 1, "text": "أحب الرحلات التي تتضمن نشاطاً بدنياً"},
        {"id": 2, "text": "أستمتع بتجربة الأنشطة غير المعتادة"},
        {"id": 3, "text": "أفضل الرحلات الهادئة والاسترخاء"},
        {"id": 4, "text": "أحب قضاء الوقت على الشاطئ"},
        {"id": 5, "text": "أستمتع بزيارة المواقع الأثرية"},
        {"id": 6, "text": "أهتم بالتعرف على تاريخ المدن"},
        {"id": 7, "text": "أفضل الإقامة في فنادق فاخرة"},
        {"id": 8, "text": "أهتم بجودة المطاعم والخدمات"},
        {"id": 9, "text": "أحب السفر مع العائلة"},
        {"id": 10, "text": "أهتم بزيارة أماكن مناسبة للأطفال"},
        {"id": 11, "text": "أستمتع بزيارة الأماكن الطبيعية"},
        {"id": 12, "text": "أفضل الوجهات ذات المناظر الخلابة"},
        {"id": 13, "text": "أفضل الرحلات المخططة بدقة"},
        {"id": 14, "text": "أميل إلى السفر بعفوية"},
        {"id": 15, "text": "أفضل التفاعل مع السكان المحليين"},
        {"id": 16, "text": "أفضل تجربة المأكولات الشعبية"},
        {"id": 17, "text": "أفضل الرحلات التي تركز على السلامة"},
        {"id": 18, "text": "أشعر بالراحة خارج مناطق الازدحام"},
        {"id": 19, "text": "أحب استكشاف أماكن غير مشهورة"},
        {"id": 20, "text": "أعتبر الميزانية عاملاً حاسماً"}
    ]

    answers = {}
    for i in range(0, len(questions), 2):
        c1, c2 = st.columns(2)
        with c1:
            q = questions[i]
            answers[f"q{q['id']}"] = st.slider(f"س{q['id']}: {q['text']}", 1, 5, 3, key=f"ans_{q['id']}")
        if i+1 < len(questions):
            with c2:
                q = questions[i+1]
                answers[f"q{q['id']}"] = st.slider(f"س{q['id']}: {q['text']}", 1, 5, 3, key=f"ans_{q['id']}")

    if st.button("🚀 تحليل واقتراح الوجهات"):
        try:
            response = requests.post(f"{API_URL}/recommend-by-answers", json={"answers": answers})
            if response.status_code == 200:
                res_data = response.json()
                st.success("بناءً على إجاباتك، إليك أفضل الخيارات:")
                
                for cat in res_data["top_3_categories"]:
                    st.markdown(f"### 🏆 فئة: {cat}")
                    # عرض الأماكن في أعمدة أفقية كمعرض صور
                    places = res_data["recommendations"][cat]
                    cols = st.columns(len(places))
                    for idx, place in enumerate(places):
                        with cols[idx]:
                            if place["images"]:
                                st.image(place["images"][0], use_column_width=True)
                            st.info(f"**{place['name']}**")
                            st.caption(f"📍 {place['province']}")
            st.markdown("---")
        except:
            st.error("خطأ في جلب التوصيات.")

# ==========================================
# 6. تبويب البحث بالصور (البقاء على التنسيق المفضل)
# ==========================================
with tab_image:
    st.header("🔍 البحث البصري عن المعالم")
    uploaded_file = st.file_uploader("ارفع صورة معلم سياحي...", type=["jpg", "png", "jpeg"])
    
    if uploaded_file:
        st.image(uploaded_file, caption="الصورة المرفوعة", width=300)
        if st.button("تحليل الصورة المرفوعة"):
            with st.spinner("جاري البحث..."):
                try:
                    files = {"file": (uploaded_file.name, uploaded_file.getvalue(), uploaded_file.type)}
                    response = requests.post(f"{API_URL}/search-by-image", files=files)
                    if response.status_code == 200:
                        results = response.json()
                        for res in results:
                            c1, c2 = st.columns([1, 2])
                            with c1:
                                if res["images"]: st.image(res["images"][0], use_column_width=True)
                            with c2:
                                st.subheader(res["name"])
                                st.write(f"**المحافظة:** {res['province']}")
                                st.write(res["description"])
                                st.progress(res["score"])
                                st.caption(f"نسبة التطابق: {int(res['score']*100)}%")
                            st.markdown("---")
                except:
                    st.error("تعذر الاتصال.")

st.markdown("---")
st.caption("نظام السياحة الذكي - سوريا 2025")