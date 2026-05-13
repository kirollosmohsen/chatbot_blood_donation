"""
Blood Donation AI Chatbot — Main FastAPI Application
=====================================================
Graduation Project — October 6 University
AI Component

Run with:
    uvicorn main:app --host 0.0.0.0 --port 8000 --reload
"""

import sys
import os
sys.path.insert(0, os.path.dirname(__file__))

from fastapi import FastAPI, HTTPException, Depends, Header
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional
from datetime import datetime
import logging

from models.intent_classifier import IntentClassifier
from models.eligibility_engine import EligibilityEngine, DonorProfile
from models.response_generator import get_response
from utils.conversation_store import ConversationStore

# ─────────────────────────────────────────────
# Logging
# ─────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s"
)
logger = logging.getLogger(__name__)

# ─────────────────────────────────────────────
# App
# ─────────────────────────────────────────────
app = FastAPI(
    title="Blood Donation AI Chatbot",
    description=(
        "AI-powered chatbot for the Blood Donation Smart Platform. "
        "Handles eligibility checks, donation guidance, and health awareness."
    ),
    version="1.0.0",
    docs_url="/docs",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],   # In production → your .NET backend URL
    allow_methods=["POST", "GET", "DELETE"],
    allow_headers=["*"],
)

# ─────────────────────────────────────────────
# Load AI Components (once at startup)
# ─────────────────────────────────────────────
classifier        = IntentClassifier()
eligibility_engine = EligibilityEngine()
conversation_store = ConversationStore(max_history=10)
logger.info("✅ All AI components loaded successfully.")

# ─────────────────────────────────────────────
# Internal API Key Auth
# ─────────────────────────────────────────────
INTERNAL_API_KEY = os.environ.get("CHATBOT_API_KEY", "blood-donation-secret-key-2025")

def verify_key(x_api_key: str = Header(...)):
    if x_api_key != INTERNAL_API_KEY:
        raise HTTPException(status_code=403, detail="Invalid API key")
    return x_api_key


# ─────────────────────────────────────────────
# Pydantic Models (match your .NET DTOs)
# ─────────────────────────────────────────────

class UserMedicalProfile(BaseModel):
    """
    Optional: sent by .NET backend from the database.
    The chatbot uses this for personalized eligibility answers.
    """
    blood_type:            Optional[str]        = None
    age:                   Optional[int]        = None
    weight_kg:             Optional[float]      = None
    gender:                Optional[str]        = None   # "male" / "female"
    has_tattoo:            Optional[bool]       = None
    tattoo_date:           Optional[str]        = None   # "2024-06-01"
    last_donation_date:    Optional[str]        = None   # "2025-01-15"
    is_pregnant:           Optional[bool]       = False
    is_breastfeeding:      Optional[bool]       = False
    medical_conditions:    Optional[list[str]]  = []
    current_medications:   Optional[list[str]]  = []
    hemoglobin:            Optional[float]      = None
    recent_surgery:        Optional[bool]       = False
    recent_surgery_months: Optional[int]        = None


class ChatRequest(BaseModel):
    user_id:      str                            # From your DB
    message:      str                            # User's text
    language:     Optional[str]   = "ar"        # "ar" or "en"
    user_profile: Optional[UserMedicalProfile] = None


class ChatResponse(BaseModel):
    user_id:            str
    reply:              str
    intent:             str
    confidence:         float
    is_eligible:        Optional[bool]        = None
    wait_days:          Optional[int]         = None
    recommendations:    Optional[list[str]]   = []
    timestamp:          str


class ClearHistoryRequest(BaseModel):
    user_id: str


# ─────────────────────────────────────────────
# Helper: build personalized eligibility response
# ─────────────────────────────────────────────

def build_eligibility_response(
    profile: UserMedicalProfile,
    language: str
) -> tuple[str, bool, Optional[int], list[str]]:
    """
    Runs the eligibility engine and returns:
    (reply_text, is_eligible, wait_days, recommendations)
    """
    donor = DonorProfile(
        age=profile.age,
        weight_kg=profile.weight_kg,
        gender=profile.gender,
        has_tattoo=profile.has_tattoo,
        tattoo_date=profile.tattoo_date,
        last_donation_date=profile.last_donation_date,
        is_pregnant=profile.is_pregnant or False,
        is_breastfeeding=profile.is_breastfeeding or False,
        medical_conditions=profile.medical_conditions or [],
        current_medications=profile.current_medications or [],
        hemoglobin=profile.hemoglobin,
        recent_surgery=profile.recent_surgery or False,
        recent_surgery_months=profile.recent_surgery_months,
    )

    result = eligibility_engine.evaluate(donor)

    # Build a rich reply
    if result.is_eligible:
        if language.startswith("ar"):
            reply = (
                f"🎉 **أنت مؤهل للتبرع بالدم!**\n\n"
                + "\n".join(f"✅ {d}" for d in result.details)
                + "\n\n**توصيات قبل التبرع:**\n"
                + "\n".join(f"• {r}" for r in result.recommendations)
            )
        else:
            reply = (
                f"🎉 **You are eligible to donate blood!**\n\n"
                + "\n".join(f"✅ {d}" for d in result.details)
                + "\n\n**Before you donate:**\n"
                + "\n".join(f"• {r}" for r in result.recommendations)
            )
    else:
        if language.startswith("ar"):
            reply = (
                f"❌ **{result.reason}**\n\n"
                + (f"⏳ باقي **{result.wait_days} يوم** قبل ما تتبرع.\n\n"
                   if result.wait_days else "")
                + "\n".join(f"• {r}" for r in result.recommendations)
            )
        else:
            reply = (
                f"❌ **{result.reason_en}**\n\n"
                + (f"⏳ **{result.wait_days} days** remaining before you can donate.\n\n"
                   if result.wait_days else "")
                + "\n".join(f"• {r}" for r in result.recommendations)
            )

    return reply, result.is_eligible, result.wait_days, result.recommendations


# ─────────────────────────────────────────────
# Main Chat Endpoint
# ─────────────────────────────────────────────

@app.post("/api/chatbot/message", response_model=ChatResponse)
async def chat(
    request: ChatRequest,
    _: str = Depends(verify_key)
):
    """
    Main endpoint called by the .NET backend.

    Flow:
    ┌─────────────────────────────────────────────────────────┐
    │ 1. Classify user intent (ML model)                      │
    │ 2. If intent = eligibility_check AND profile provided:  │
    │       → Run rule-based eligibility engine               │
    │ 3. Else: generate response from template bank           │
    │ 4. Save to conversation history                         │
    │ 5. Return structured response to .NET                   │
    └─────────────────────────────────────────────────────────┘
    """

    user_id  = request.user_id.strip()
    message  = request.message.strip()
    language = request.language or "ar"

    if not message:
        raise HTTPException(status_code=400, detail="Message cannot be empty.")

    # ── Step 1: Classify intent ──────────────────
    classification = classifier.classify(message)
    intent     = classification["intent"]
    confidence = classification["confidence"]

    logger.info(
        f"User {user_id} | Intent: {intent} ({confidence:.0%}) | "
        f"Msg: '{message[:50]}...'"
    )

    # ── Step 2: Save user message ────────────────
    conversation_store.add_message(user_id, "user", message)

    # ── Step 3: Generate reply ───────────────────
    is_eligible:     Optional[bool]      = None
    wait_days:       Optional[int]       = None
    recommendations: list[str]           = []

    eligibility_intents = {
        "eligibility_check", "health_conditions",
        "tattoo_piercing", "pregnancy", "age_weight"
    }

    if intent in eligibility_intents and request.user_profile:
        # Personalized eligibility answer using the user's medical profile
        reply, is_eligible, wait_days, recommendations = build_eligibility_response(
            request.user_profile, language
        )
    else:
        # General knowledge response
        reply = get_response(intent, language)

    # ── Step 4: Save assistant message ──────────
    conversation_store.add_assistant_with_intent(user_id, reply, intent)

    # ── Step 5: Return response ──────────────────
    return ChatResponse(
        user_id=user_id,
        reply=reply,
        intent=intent,
        confidence=confidence,
        is_eligible=is_eligible,
        wait_days=wait_days,
        recommendations=recommendations,
        timestamp=datetime.utcnow().isoformat() + "Z",
    )


# ─────────────────────────────────────────────
# Additional Endpoints
# ─────────────────────────────────────────────

@app.delete("/api/chatbot/history")
async def clear_history(
    request: ClearHistoryRequest,
    _: str = Depends(verify_key)
):
    """Clears conversation history for a user (e.g., on logout)."""
    conversation_store.clear(request.user_id)
    return {"message": f"History cleared for user {request.user_id}"}


@app.get("/api/chatbot/history/{user_id}")
async def get_history(
    user_id: str,
    _: str = Depends(verify_key)
):
    """Returns conversation history (useful for displaying chat in the app)."""
    history = conversation_store.get_history(user_id)
    return {"user_id": user_id, "history": history, "count": len(history)}


@app.get("/health")
async def health_check():
    """Health check endpoint for .NET backend to verify the service is up."""
    return {
        "status": "healthy",
        "service": "Blood Donation AI Chatbot",
        "version": "1.0.0",
        "timestamp": datetime.utcnow().isoformat() + "Z"
    }


@app.get("/")
async def root():
    return {
        "message": "Blood Donation AI Chatbot is running 🩸",
        "docs": "/docs"
    }
