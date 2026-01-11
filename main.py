import os
import uuid
import pickle
import shutil
import numpy as np
import pandas as pd

from fastapi import FastAPI, UploadFile, File
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from typing import Dict, List

from tensorflow.keras.applications.resnet50 import ResNet50, preprocess_input
from tensorflow.keras.preprocessing import image
from sklearn.metrics.pairwise import cosine_similarity

from sentence_transformers import SentenceTransformer
import faiss

# ==============================
# إعدادات عامة
# ==============================
BASE_DIR = "."
SERVER_URL = "http://127.0.0.1:8000"
FEATURES_FILE = "all_image_features.npy"
METADATA_FILE = "images_metadata.pkl"
UPLOAD_DIR = "uploads"
DATA_FILE = "data.xlsx"
QUESTIONS_FILE = "travel_questions_20.csv"

os.makedirs(UPLOAD_DIR, exist_ok=True)

# ==============================
# تحميل النماذج والبيانات (Initialization)
# ==============================
print("🛠️ جاري تحميل النماذج والبيانات...")

# 1. نموذج الصور (ResNet50)
img_model = ResNet50(weights="imagenet", include_top=False, pooling="avg")
all_features = np.load(FEATURES_FILE)
with open(METADATA_FILE, "rb") as f:
    image_records = pickle.load(f)

# 2. نموذج النصوص (SentenceTransformer) - مشترك بين الأنظمة
text_model = SentenceTransformer("all-MiniLM-L6-v2")

# 3. تحميل البيانات الأساسية
df_places = pd.read_excel(DATA_FILE)
questions_df = pd.read_csv(QUESTIONS_FILE)

# 4. بناء فهرس FAISS لنظام التوصيات (النظام 2)
place_docs_rec = []
for _, row in df_places.iterrows():
    text = f"{row['النوع']} {row['الاسم']} {row['التصنيفات']} {row['معلومات موسعة']}"
    place_docs_rec.append(text)

place_embeddings_rec = text_model.encode(place_docs_rec).astype("float32")
index_faiss_rec = faiss.IndexFlatL2(place_embeddings_rec.shape[1])
index_faiss_rec.add(place_embeddings_rec)

# 5. بناء فهرس FAISS للـ ChatBot المطور (النظام 3)
CITIES_LIST = ["دمشق", "حلب", "حمص", "حماة", "اللاذقية", "طرطوس", "درعا", "إدلب", "السويداء", "ريف دمشق"]
bot_metadata = []
bot_documents = []

for _, row in df_places.iterrows():
    search_entry = f"محافظة {row['المحافظة']} {row['النوع']} اسم المكان {row['الاسم']} {row['معلومات بسيطة']}"
    bot_documents.append(search_entry)
    
    images = [str(row[f'رابط الصورة {i}']) for i in range(1, 5) if pd.notna(row.get(f'رابط الصورة {i}'))]
    bot_metadata.append({
        "name": str(row['الاسم']).strip(),
        "city": str(row['المحافظة']).strip(),
        "type": str(row['النوع']).strip(),
        "info": str(row['معلومات موسعة']).strip(),
        "images": images
    })

bot_embeddings = text_model.encode(bot_documents).astype("float32")
bot_index = faiss.IndexFlatL2(bot_embeddings.shape[1])
bot_index.add(bot_embeddings)

print("✅ النظام جاهز بالكامل")

# ==============================
# الدوال المساعدة (Helper Functions)
# ==============================

def extract_features(img_path):
    img = image.load_img(img_path, target_size=(224, 224))
    x = image.img_to_array(img)
    x = np.expand_dims(x, axis=0)
    x = preprocess_input(x)
    return img_model.predict(x, verbose=0).flatten()

def search_and_get_all_images(query_image_path, top_k=10):
    query_feat = extract_features(query_image_path).reshape(1, -1)
    similarities = cosine_similarity(query_feat, all_features)[0]
    best_indices = similarities.argsort()[-top_k:][::-1]
    grouped = {}

    for idx in best_indices:
        record = image_records[idx]
        data = record["place_info"]
        name = data["الاسم"]
        score = float(similarities[idx])

        if name not in grouped:
            images = []
            sub_folder = "فنادق" if "فندق" in str(data["النوع"]) else "مناطق اثرية"
            for i in range(1, 5):
                col = f"رابط الصورة {i}"
                if col in data and pd.notna(data[col]):
                    local_path = os.path.join(BASE_DIR, sub_folder, os.path.basename(str(data[col])))
                    if os.path.exists(local_path):
                        url_path = local_path.replace("\\", "/")
                        images.append(f"{SERVER_URL}/images/{url_path}")

            grouped[name] = {
                "name": name,
                "province": data["المحافظة"],
                "description": data["معلومات موسعة"],
                "score": score,
                "images": images
            }
    return list(grouped.values())

def scoring_model(answers, questions_df):
    scores = {}
    for _, row in questions_df.iterrows():
        qid = int(row["question_id"])
        cat = row["category"]
        w = row["weight"]
        value = answers.get(f"q{qid}", 3)
        scores[cat] = scores.get(cat, 0) + value * w
    total = sum(scores.values())
    percentages = {k: round((v / total) * 100, 2) for k, v in scores.items()}
    return percentages

def get_place_images(place_row):
    images = []
    sub_folder = "فنادق" if "فندق" in str(place_row["النوع"]) else "مناطق اثرية"
    for i in range(1, 5):
        col = f"رابط الصورة {i}"
        if col in place_row and pd.notna(place_row[col]):
            local_path = os.path.join(BASE_DIR, sub_folder, os.path.basename(str(place_row[col])))
            if os.path.exists(local_path):
                url_path = local_path.replace("\\", "/")
                images.append(f"{SERVER_URL}/images/{url_path}")
    return images

# ==============================
# FastAPI App
# ==============================
app = FastAPI(title="Tourism AI Integrated API")

app.mount("/images", StaticFiles(directory="."), name="images")

# --- نماذج البيانات للطلبات ---
class AnswersRequest(BaseModel):
    answers: Dict[str, int]

class BotRequest(BaseModel):
    query: str

# --- Endpoint 1: البحث بالصورة ---
@app.post("/search-by-image")
async def search_by_image(file: UploadFile = File(...)):
    ext = file.filename.split(".")[-1]
    temp_path = os.path.join(UPLOAD_DIR, f"{uuid.uuid4()}.{ext}")
    with open(temp_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
    results = search_and_get_all_images(temp_path)
    os.remove(temp_path)
    return JSONResponse(content=results)

# --- Endpoint 2: التوصية حسب الأسئلة ---
@app.post("/recommend-by-answers")
def recommend_by_answers(data: AnswersRequest):
    answers = data.answers
    scoring_pct = scoring_model(answers, questions_df)
    top_3 = sorted(scoring_pct.items(), key=lambda x: x[1], reverse=True)[:3]
    top_3_categories = [cat for cat, _ in top_3]

    recommendations = {}
    for cat in top_3_categories:
        q_emb = text_model.encode([cat]).astype("float32")
        distances, ids = index_faiss_rec.search(q_emb, 3)
        recs = []
        for idx in ids[0]:
            if idx != -1:
                place = df_places.iloc[idx]
                recs.append({
                    "name": place["الاسم"],
                    "type": place["النوع"],
                    "province": place["المحافظة"],
                    "description": place["معلومات بسيطة"],
                    "images": get_place_images(place)
                })
        recommendations[cat] = recs

    return {
        "scoring_percentages": scoring_pct,
        "top_3_categories": top_3_categories,
        "recommendations": recommendations
    }

# --- Endpoint 3: البوت المطور (البحث الذكي المفلتر) ---
@app.post("/ask-bot")
def ask_bot_endpoint(data: BotRequest):
    query = data.query
    
    # أ. تحديد المحافظة والنوع (الفلترة الحرفية)
    requested_city = next((c for c in CITIES_LIST if c in query), None)
    requested_type = None
    if "فندق" in query or "أوتيل" in query: requested_type = "فندق"
    elif any(word in query for word in ["معلم", "أثر", "قلعة"]): requested_type = "معلم أثري"

    # ب. البحث الذكي باستخدام FAISS
    q_emb = text_model.encode([query]).astype("float32")
    distances, ids = bot_index.search(q_emb, 15)
    
    final_results = []
    for idx in ids[0]:
        if idx == -1: continue
        item = bot_metadata[idx]
        
        # تطبيق شروط الفلترة
        if requested_city and item['city'] != requested_city: continue
        if requested_type and item['type'] != requested_type: continue
            
        final_results.append(item)
        if len(final_results) >= 2: break

    # ج. بناء الرد
    if not final_results:
        return {"answer": "⚠️ لم أجد نتائج مطابقة تماماً للموقع أو النوع المطلوب. تأكد من كتابة اسم المحافظة بشكل صحيح (مثلاً: حماة)."}

    output = "✅ إليك أفضل النتائج المطابقة:\n\n"
    for res in final_results:
        output += f"📍 **{res['name']}**\n🏙️ {res['city']} | {res['type']}\n📝 {res['info']}\n"
        if res['images']:
            output += f"🖼️ صور: {', '.join(res['images'])}\n"
        output += "\n"
    
    return {"answer": output, "data": final_results}