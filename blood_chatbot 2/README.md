# 🩸 Blood Donation AI Chatbot — Python Service

**Graduation Project — October 6 University**
AI Component

---

## 📁 Project Structure

```
blood_chatbot/
│
├── main.py                        ← FastAPI app (entry point)
│
├── models/
│   ├── intent_classifier.py      ← ML model (TF-IDF + Logistic Regression)
│   ├── eligibility_engine.py     ← Rule-based AI for eligibility
│   ├── response_generator.py     ← Response templates (AR + EN)
│   └── intent_model.pkl          ← Saved ML model (auto-generated)
│
├── data/
│   └── training_data.py          ← Training sentences for intent classifier
│
├── utils/
│   └── conversation_store.py     ← Conversation history per user
│
├── DotNetIntegration.cs          ← .NET backend integration code
└── requirements.txt
```

---

## 🚀 How to Run

### 1. Install dependencies
```bash
pip install -r requirements.txt
```

### 2. Set environment variables
```bash
# Windows
set CHATBOT_API_KEY=blood-donation-secret-key-2025

# Linux / Mac
export CHATBOT_API_KEY=blood-donation-secret-key-2025
```

### 3. Start the server
```bash
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

### 4. Test it
Open http://localhost:8000/docs for Swagger UI

---

## 🧠 How the AI Works (Architecture)

```
User Message (from Mobile App)
         │
         ▼
  .NET Backend (C#)
         │  HTTP POST /api/chatbot/message
         │  Header: x-api-key: your-secret-key
         ▼
┌─────────────────────────────────────────────────────────┐
│              Python FastAPI Service                      │
│                                                          │
│  1. Intent Classifier (ML)                               │
│     TF-IDF vectorization + Logistic Regression           │
│     → Detects: eligibility_check, blood_types, etc.     │
│                                                          │
│  2. Eligibility Engine (Rule-Based AI)                   │
│     Evaluates 11 medical rules based on user profile     │
│     → Returns: eligible/not + reason + wait_days         │
│                                                          │
│  3. Response Generator                                   │
│     Picks the right response template (AR/EN)            │
│     Personalizes based on user profile                   │
│                                                          │
│  4. Conversation Memory                                  │
│     Stores last 10 messages per user                     │
└─────────────────────────────────────────────────────────┘
         │
         ▼
  .NET Backend → Mobile App
```

---

## 🩺 Eligibility Rules (11 Rules)

| Rule | Condition | Result |
|------|-----------|--------|
| 1 | Age < 18 or > 65 | ❌ Not eligible |
| 2 | Weight < 50 kg | ❌ Not eligible |
| 3 | Pregnant | ❌ Not eligible |
| 4 | Breastfeeding | ❌ Not eligible |
| 5 | Permanent condition (HIV, Cancer...) | ❌ Not eligible |
| 6 | Temporary condition (flu, malaria...) | ⏸️ Deferred |
| 7 | Recent surgery < 6 months | ⏸️ Deferred |
| 8 | Tattoo/piercing < 6 months | ⏸️ Deferred |
| 9 | Last donation < 90 days (men) / 120 (women) | ⏸️ Deferred |
| 10 | Disqualifying medications | ⏸️ Deferred |
| 11 | Hemoglobin below threshold | ⏸️ Deferred |
| ✅ | All rules pass | Eligible |

---

## 📡 API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/chatbot/message` | Send a message |
| DELETE | `/api/chatbot/history` | Clear user history |
| GET | `/api/chatbot/history/{user_id}` | Get chat history |
| GET | `/health` | Health check |

### Example Request
```json
POST /api/chatbot/message
Header: x-api-key: blood-donation-secret-key-2025

{
  "user_id": "user-123",
  "message": "هل أقدر أتبرع؟",
  "language": "ar",
  "user_profile": {
    "age": 25,
    "weight_kg": 70,
    "gender": "male",
    "has_tattoo": false,
    "last_donation_date": "2024-10-01",
    "medical_conditions": [],
    "current_medications": []
  }
}
```

### Example Response
```json
{
  "user_id": "user-123",
  "reply": "🎉 **أنت مؤهل للتبرع بالدم!**\n✅ العمر مناسب\n✅ الوزن مناسب...",
  "intent": "eligibility_check",
  "confidence": 0.94,
  "is_eligible": true,
  "wait_days": null,
  "recommendations": ["اشرب 500 مل ماء قبل التبرع 💧", "..."],
  "timestamp": "2026-05-13T10:30:00Z"
}
```

---

## 🔧 Adding New Intents

1. Add training sentences in `data/training_data.py`
2. Add response templates in `models/response_generator.py`
3. Retrain: `python models/intent_classifier.py`

---

## 🌟 Why This Approach is Better Than a Simple Backend

| Feature | Simple Backend | Our AI Chatbot |
|---------|---------------|----------------|
| Understands Arabic slang | ❌ | ✅ |
| Handles misspellings | ❌ | ✅ (char n-grams) |
| Bilingual AR + EN | ❌ | ✅ |
| Personalized answers | ❌ | ✅ (medical profile) |
| Understands question intent | ❌ | ✅ (ML classifier) |
| Works offline | ✅ | ✅ |
| Conversation memory | ❌ | ✅ |
| Expandable without code changes | ❌ | ✅ (add training data) |
